"""Fit the SOC classifier on OOF alerts, select on validation and verify a fresh reload."""

import argparse
import hashlib
import json
import time
from collections import Counter
from pathlib import Path
from random import Random

import torch
from peft import LoraConfig, get_peft_model
from torch.nn.functional import cross_entropy

from socalert.config import CLASSES, SEED
from socalert.metrics import evaluate
from socalert.triage import CODES, PROMPT_VERSION, SYSTEM, load_split, sample
from socalert.triage_llm import ADAPTER, CHECKPOINT, code_ids, encode, load_model, logits


@torch.no_grad()
def validate(model, prompts, targets, codes, batch_size):
    model.eval()
    scores = torch.cat([logits(model, prompts[i:i + batch_size], codes)
                        for i in range(0, len(prompts), batch_size)]).cpu()
    if not torch.isfinite(scores).all():
        raise RuntimeError("Non-finite validation logits")
    metrics = evaluate([CLASSES[i] for i in targets], [CLASSES[i] for i in scores.argmax(1)])
    metrics["loss"] = cross_entropy(scores, torch.tensor(targets)).item()
    return metrics, scores


def train(args, train_rows, val_rows):
    base, tokenizer = load_model()
    codes = code_ids(tokenizer)
    train_ids = [encode(tokenizer, r) for r in train_rows]
    val_ids = [encode(tokenizer, r) for r in val_rows]
    train_y = [CLASSES.index(r["reference"]["label"]) for r in train_rows]
    val_y = [CLASSES.index(r["reference"]["label"]) for r in val_rows]
    model = get_peft_model(base, LoraConfig(
        task_type="CAUSAL_LM", r=8, lora_alpha=16, lora_dropout=0.0, target_modules=["q_proj", "v_proj"]
    ))
    params = {name: p for name, p in model.named_parameters() if p.requires_grad}
    if not params or any("lora_" not in name for name in params):
        raise RuntimeError("Only LoRA parameters may be trained")
    optimizer = torch.optim.AdamW(params.values(), lr=1e-4)
    rng = Random(SEED)
    batch = args.batch_size
    torch.cuda.reset_peak_memory_stats()
    baseline, _ = validate(model, val_ids, val_y, codes, batch)
    report = {
        "checkpoint": CHECKPOINT.name, "system": SYSTEM, "codes": CODES, "token_ids": codes,
        "prompt_version": PROMPT_VERSION, "benign_repetitions": 8,
        "seed": SEED, "device": torch.cuda.get_device_name(), "batch_size": batch,
        "trainable_parameters": sum(p.numel() for p in params.values()),
        "learning_rate": 1e-4, "train_counts": Counter(CLASSES[i] for i in train_y),
        "validation_counts": Counter(CLASSES[i] for i in val_y),
        "validation_base": baseline, "epochs": [],
    }
    print("Base validation macro-F1:", baseline["macro_f1"], flush=True)
    # Oversample only in the training split.
    order = list(range(len(train_y))) + [i for i, y in enumerate(train_y) if y == 0] * (report["benign_repetitions"] - 1)
    report["presentations_per_epoch"] = len(order)
    best = None
    step = 0
    for epoch in range(1, args.epochs + 1):
        model.train()
        rng.shuffle(order)
        total = 0.0
        for start in range(0, len(order), batch):
            indices = order[start:start + batch]
            optimizer.zero_grad(set_to_none=True)
            scores = logits(model, [train_ids[i] for i in indices], codes)
            loss = cross_entropy(scores, torch.tensor([train_y[i] for i in indices], device=model.device))
            if not torch.isfinite(loss):
                raise RuntimeError("Non-finite training loss")
            loss.backward()
            torch.nn.utils.clip_grad_norm_(params.values(), 1.0, error_if_nonfinite=True)
            optimizer.step()
            total += loss.item() * len(indices)
            step += 1
            if step % 10 == 0 or step == 1:
                print(f"Epoch {epoch}, step {step}, loss {loss.item():.5f}", flush=True)
        metrics, scores = validate(model, val_ids, val_y, codes, batch)
        report["epochs"].append({"epoch": epoch, "train_loss": total / len(order), "validation": metrics})
        print(f"Epoch {epoch}: macro-F1={metrics['macro_f1']:.5f}, CM={metrics['confusion_matrix']}", flush=True)
        key = (metrics["macro_f1"], -metrics["loss"])
        if best is None or key > best:
            best, best_scores = key, scores
            report["selected_epoch"] = epoch
            model.save_pretrained(args.output, safe_serialization=True, save_embedding_layers=False)
    tokenizer.save_pretrained(args.output, legacy_format=False)
    report["steps"] = step
    report["peak_gpu_gib"] = torch.cuda.max_memory_allocated() / 1024**3
    return report, best_scores, val_ids


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ADAPTER)
    parser.add_argument("--epochs", type=int, default=6)
    parser.add_argument("--batch-size", type=int, default=32)
    args = parser.parse_args()
    if args.output.exists() or min(args.epochs, args.batch_size) < 1:
        parser.error("Use a new output directory and positive epoch and batch counts")
    start = time.perf_counter()
    torch.manual_seed(SEED)
    train_rows, val_rows = load_split("train"), load_split("val")
    if {r["meta"]["group"] for r in train_rows}.intersection(r["meta"]["group"] for r in val_rows):
        raise ValueError("Overlapping train/validation groups")
    train_rows, val_rows = sample(train_rows, 512), sample(val_rows, 256)
    print(f"Train: {len(train_rows)}, validation: {len(val_rows)}", flush=True)
    args.output.mkdir(parents=True)
    report, expected, val_ids = train(args, train_rows, val_rows)
    torch.cuda.empty_cache()
    restored, tokenizer = load_model(args.output)
    if [encode(tokenizer, r) for r in val_rows] != val_ids or code_ids(tokenizer) != report["token_ids"]:
        raise RuntimeError("Saved tokenizer differs from the original")
    val_y = [CLASSES.index(r["reference"]["label"]) for r in val_rows]
    _, actual = validate(restored, val_ids, val_y, report["token_ids"], args.batch_size)
    torch.testing.assert_close(actual, expected, rtol=1e-4, atol=1e-4)
    report["reload_max_abs_diff"] = (actual - expected).abs().max().item()
    report["adapter_sha256"] = hashlib.sha256((args.output / "adapter_model.safetensors").read_bytes()).hexdigest()
    report["total_seconds"] = time.perf_counter() - start
    (args.output / "triage_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Verified epoch {report['selected_epoch']} in {args.output}", flush=True)


if __name__ == "__main__":
    main()
