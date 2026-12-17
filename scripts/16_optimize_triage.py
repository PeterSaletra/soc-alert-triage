"""Compare three LoRA ranks with identical OOF samples and full validation."""

import argparse
import gc
import hashlib
import json
import time
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from random import Random

import torch
from peft import LoraConfig, get_peft_model
from torch.nn.functional import cross_entropy

from socalert.config import CLASSES, MODELS_DIR, PROCESSED_DIR, SEED
from socalert.llm_format import prompt_ids
from socalert.metrics import evaluate
from socalert.triage import CODES, SYSTEM, load_split, sample
from socalert.triage_llm import CHECKPOINT, code_ids, decisions, load_model, logits, padded_inputs
from socalert.triage_search import FULL_VERSION, PAD_WIDTH, THRESHOLDS, choose_threshold, index_prompts

RANKS = (8, 16, 32)
LAYERS = [12, 13, 14, 15]
BATCH = 32
REPETITIONS = 8
LR = 2e-4


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n", encoding="utf-8")


@contextmanager
def partial_decoder(base, prefix):
    """Temporarily use the frozen prefix or trainable suffix, restoring PEFT layer indices on exit."""
    decoder = base.model
    layers, norm = decoder.layers, decoder.norm
    if len(layers) != LAYERS[-1] + 1:
        raise ValueError("Unexpected Llama depth")
    try:
        if prefix:
            decoder.layers = layers[:LAYERS[0]]
            decoder.norm = torch.nn.Identity()
        else:
            decoder.layers = layers[LAYERS[0]:]
        yield
    finally:
        decoder.layers, decoder.norm = layers, norm


@torch.no_grad()
def cache_prefix(base, prompts):
    # Prefix activations are independent of labels, rank and optimizer state.
    inputs = padded_inputs(prompts, base.device, PAD_WIDTH)
    hidden = torch.empty((len(prompts), PAD_WIDTH, base.config.hidden_size),
                         dtype=base.dtype, device=base.device)
    with partial_decoder(base, prefix=True):
        for i in range(0, len(prompts), BATCH):
            batch = {key: value[i:i+BATCH] for key, value in inputs.items()}
            hidden[i:i+BATCH] = base.model(**batch, use_cache=False).last_hidden_state
    inputs.pop("input_ids")
    return dict(inputs, inputs_embeds=hidden)


def cached_logits(model, cache, indices, codes):
    batch = {key: value[indices] for key, value in cache.items()}
    return model(**batch, logits_to_keep=1, use_cache=False).logits[:, -1, codes].float()


@torch.no_grad()
def validation(model, cache, start, codes, mapping, targets):
    model.eval()
    scores = torch.cat([
        cached_logits(model, cache, slice(i, i+BATCH), codes)
        for i in range(start, len(cache["attention_mask"]), BATCH)
    ]).cpu()
    expanded = scores[mapping]
    best = choose_threshold(expanded.softmax(1).numpy(), targets)
    best["loss"] = cross_entropy(expanded, torch.tensor(targets)).item()
    return best, scores


def quality(entry):
    return (entry["benign_f1"], -entry["attack_alerts_rejected"], -entry["loss"])


def train_rank(base, tokenizer, cache, train_idx, train_y, val_idx, val_y, val_start, rank, epochs, path):
    torch.manual_seed(SEED)
    rng = Random(SEED)
    codes = code_ids(tokenizer)
    model = get_peft_model(base, LoraConfig(
        task_type="CAUSAL_LM", r=rank, lora_alpha=2 * rank, lora_dropout=0.0,
        target_modules=["q_proj", "v_proj"], layers_to_transform=LAYERS,
    ))
    params = {name: p for name, p in model.named_parameters() if p.requires_grad}
    if len(params) != len(LAYERS) * 4 or any("lora_" not in name for name in params):
        raise RuntimeError("Unexpected trainable parameters")
    optimizer = torch.optim.AdamW(params.values(), lr=LR)
    targets = torch.tensor(train_y, device=base.device)
    indices = torch.tensor(train_idx, device=base.device)
    order = list(range(len(train_y))) + [i for i, y in enumerate(train_y) if y == 0] * (REPETITIONS - 1)
    history = []
    best = None
    start = time.perf_counter()
    torch.cuda.reset_peak_memory_stats()
    for epoch in range(1, epochs + 1):
        model.train()
        rng.shuffle(order)
        total = 0.0
        with partial_decoder(base, prefix=False):
            for i in range(0, len(order), BATCH):
                ix = order[i:i+BATCH]
                optimizer.zero_grad(set_to_none=True)
                out = cached_logits(model, cache, indices[ix], codes)
                loss = cross_entropy(out, targets[ix])
                if not torch.isfinite(loss):
                    raise RuntimeError("Non-finite training loss")
                loss.backward()
                torch.nn.utils.clip_grad_norm_(params.values(), 1.0, error_if_nonfinite=True)
                optimizer.step()
                total += loss.item() * len(ix)
            metrics, scores = validation(model, cache, val_start, codes, val_idx, val_y)
        entry = dict(metrics, epoch=epoch, train_loss=total / len(order))
        history.append(entry)
        print(f"Rank {rank}, {time.perf_counter()-start:.1f}s: {entry}", flush=True)
        if best is None or quality(entry) > quality(best):
            best, best_scores = entry, scores
            model.save_pretrained(path, safe_serialization=True, save_embedding_layers=False)
    tokenizer.save_pretrained(path, legacy_format=False)
    result = {
        "rank": rank, "alpha": 2 * rank, "layers": LAYERS, "epochs": history,
        "selected_epoch": best["epoch"], "threshold": best["threshold"],
        "trainable_parameters": sum(p.numel() for p in params.values()),
        "peak_gpu_gib": torch.cuda.max_memory_allocated() / 1024**3,
        "training_seconds": time.perf_counter() - start,
        "adapter_sha256": digest(path / "adapter_model.safetensors"),
        "checkpoint": CHECKPOINT.name, "prompt_version": FULL_VERSION,
        "system": SYSTEM, "codes": CODES, "token_ids": codes,
    }
    write(path / "triage_report.json", result)
    model.unload()
    if any("lora_" in n for n, _ in base.named_parameters()):
        raise RuntimeError("Adapter was not fully unloaded")
    # PEFT 0.17 removes the layers but leaves their configuration on the base.
    if hasattr(base, "peft_config"):
        del base.peft_config
    return result, best, best_scores


def search(output, epochs, verify_existing=False):
    rows = load_split("train")
    val = load_split("val")
    if {r["meta"]["group"] for r in rows}.intersection(r["meta"]["group"] for r in val):
        raise ValueError("Train and validation groups overlap")
    train = sample(rows, 1536)
    train_text, train_idx = index_prompts(train)
    val_text, val_idx = index_prompts(val)
    train_y, val_y = [[CLASSES.index(r["reference"]["label"]) for r in part] for part in (train, val)]
    if verify_existing:
        base, tokenizer = load_model(output / "r8")
        base = base.unload()
    else:
        base, tokenizer = load_model()
    # Keep validation on its own batch boundary, including the final short
    # batch. FP16 SDPA can change rounding when a row moves to another slot.
    padding = (-len(train_text)) % BATCH if not verify_existing else 0
    val_start = len(train_text) + padding
    prompts = [prompt_ids(tokenizer, SYSTEM, text) for text in train_text + train_text[:padding] + val_text]
    cache = cache_prefix(base, prompts)
    codes = code_ids(tokenizer)
    with torch.no_grad():
        expected = logits(base, prompts[:BATCH], codes, PAD_WIDTH)
        with partial_decoder(base, prefix=False):
            actual = cached_logits(base, cache, slice(0, BATCH), codes)
        torch.testing.assert_close(actual, expected)
    print(f"Frozen prefix verified, {len(prompts)-padding} distinct inputs across splits", flush=True)
    report = {
        "seed": SEED, "device": torch.cuda.get_device_name(), "batch_size": BATCH,
        "learning_rate": LR, "benign_repetitions": REPETITIONS, "threshold_grid": THRESHOLDS,
        "train_counts": Counter(CLASSES[i] for i in train_y),
        "val_counts": Counter(CLASSES[i] for i in val_y),
        "unique_train_prompts": len(train_text), "unique_val_prompts": len(val_text),
        "validation_batch_offset": val_start % BATCH,
        "val_sha256": digest(PROCESSED_DIR / "alerts_val.jsonl"),
        "selection": "max BENIGN F1, fewer rejected attacks, lower validation loss, smaller rank",
        "runs": [],
    }
    winner = None
    for rank in RANKS:
        if verify_existing:
            path = output / f"r{rank}"
            result = json.loads((path / "triage_report.json").read_text(encoding="utf-8"))
            if result["rank"] != rank or result["adapter_sha256"] != digest(path / "adapter_model.safetensors"):
                raise ValueError("Wrong saved adapter")
            best = result["epochs"][result["selected_epoch"] - 1]
            scores = None
        else:
            result, best, scores = train_rank(
                base, tokenizer, cache, train_idx, train_y, val_idx, val_y, val_start,
                rank, epochs, output / f"r{rank}",
            )
        report["runs"].append(result)
        if winner is None or quality(best) > quality(winner):
            winner, winner_scores = best, scores
            report["selected_rank"] = rank
    report["selected"] = winner
    if verify_existing:
        from peft import PeftModel
        if hasattr(base, "peft_config"):
            del base.peft_config
        restored = PeftModel.from_pretrained(base, output / f"r{report['selected_rank']}", local_files_only=True)
        with partial_decoder(base, prefix=False):
            recovered, original = validation(restored, cache, val_start, codes, val_idx, val_y)
            if any(winner[k] != value for k, value in recovered.items()):
                raise RuntimeError(f"Could not reproduce saved validation result: {recovered}")
        aligned = cache_prefix(base, prompts[val_start:])
        with partial_decoder(base, prefix=False):
            aligned_metrics, winner_scores = validation(restored, aligned, 0, codes, val_idx, val_y)
        report["batch_offset_max_abs_diff"] = (winner_scores - original).abs().max().item()
        report["batch_offset_changed_decisions"] = int((
            decisions(original[val_idx], winner["threshold"]) != decisions(winner_scores[val_idx], winner["threshold"])
        ).sum())
        if report["batch_offset_changed_decisions"] or aligned_metrics["threshold"] != winner["threshold"]:
            raise RuntimeError("Batch alignment changes validation decisions or threshold")
        print("Reproduced original loss and all decisions. Checking aligned batches on fresh base.", flush=True)
    return report, val_text, val_idx, val_y, winner_scores


@torch.no_grad()
def verify(output, report, val_text, mapping, targets, expected):
    path = output / f"r{report['selected_rank']}"
    model, tokenizer = load_model(path)
    codes = code_ids(tokenizer)
    prompts = [prompt_ids(tokenizer, SYSTEM, text) for text in val_text]
    scores = torch.cat([logits(model, prompts[i:i+BATCH], codes, PAD_WIDTH).cpu()
                        for i in range(0, len(prompts), BATCH)])
    torch.testing.assert_close(scores, expected, rtol=1e-4, atol=1e-4)
    report["reload_max_abs_diff"] = (scores - expected).abs().max().item()
    for name, threshold in (("argmax", None), ("calibrated", model.triage_threshold)):
        predicted = decisions(scores[mapping], threshold).tolist()
        report[name] = evaluate([CLASSES[i] for i in targets], [CLASSES[i] for i in predicted])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=MODELS_DIR / "triage_search")
    parser.add_argument("--epochs", type=int, default=5)
    parser.add_argument("--verify-existing", action="store_true", help="Verify an interrupted unaligned run")
    args = parser.parse_args()
    if args.output.exists() != args.verify_existing or args.epochs < 1 or (args.output / "selection.json").exists():
        parser.error("Choose a new directory and a positive epoch count")
    start = time.perf_counter()
    args.output.mkdir(parents=True, exist_ok=args.verify_existing)
    report, *verification = search(args.output, args.epochs, args.verify_existing)
    gc.collect()
    torch.cuda.empty_cache()
    verify(args.output, report, *verification)
    report["verification_seconds" if args.verify_existing else "total_seconds"] = time.perf_counter() - start
    write(args.output / "selection.json", report)
    print("Verified winner", report["selected_rank"], report["selected"])


if __name__ == "__main__":
    main()
