"""Train LoRA offline for synthetic administrative SOC notes only.

The built-in corpus contains no attack labels or network observations. Training
cannot read IDS datasets, and outputs are notes for human review, not decisions.
"""

import argparse
import json
import time
from pathlib import Path
from random import Random

import torch
from peft import LoraConfig, PeftModel, get_peft_model
from transformers import AutoModelForCausalLM, AutoTokenizer

from socalert.config import MODELS_DIR, ROOT, SEED
from socalert.llm_format import SPECIAL, collate, completion, prompt_ids, verify_tokenizer
from socalert.review_notes import SYSTEM, examples, score_note


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=MODELS_DIR / "lora_review_notes")
    parser.add_argument("--epochs", type=int, default=2)
    args = parser.parse_args()
    if not 1 <= args.epochs <= 5:
        parser.error("--epochs must be between 1 and 5 for this bounded experiment")
    if args.output.exists():
        parser.error("Output already exists; use a new directory")
    checkpoint = ROOT / "llm" / "Llama-3.2-1B-Instruct-f16.gguf"
    if not checkpoint.is_file() or not torch.cuda.is_available():
        raise SystemExit("A local GGUF checkpoint and PyTorch GPU are required.")

    torch.manual_seed(SEED)
    devices = [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())]
    gpu = next((i for i, n in enumerate(devices) if "9070 XT" in n), 0)
    device = torch.device(f"cuda:{gpu}")
    eot = SPECIAL["<|eot_id|>"]
    start = time.perf_counter()
    kwargs = {"gguf_file": checkpoint.name, "local_files_only": True}
    print(f"Loading tokenizer and local checkpoint on {devices[gpu]}...", flush=True)
    tokenizer = AutoTokenizer.from_pretrained(str(checkpoint.parent), **kwargs)
    verify_tokenizer(tokenizer)
    tokenizer.eos_token = tokenizer.pad_token = "<|eot_id|>"
    assert tokenizer.eos_token_id == tokenizer.pad_token_id == eot
    splits = examples()
    rows = {name: [completion(tokenizer, SYSTEM, ex.prompt, ex.answer, 192) for ex in records]
            for name, records in splits.items()}
    for name, records in splits.items():
        for ex, row in zip(records, rows[name]):
            assert tokenizer.decode(row.input_ids[row.prompt_length:-1], skip_special_tokens=False) == ex.answer

    def load_base():
        base = AutoModelForCausalLM.from_pretrained(str(checkpoint.parent), dtype=torch.float16, **kwargs)
        base.config.use_cache = False
        base.config.pad_token_id = eot
        base.generation_config.eos_token_id = eot
        base.generation_config.pad_token_id = eot
        return base.to(device)

    def batch(items):
        return {k: torch.tensor(v, device=device) for k, v in collate(items, eot).items()}

    def mean_val_loss(model):
        model.eval()
        total = 0.0
        tokens = 0
        with torch.no_grad():
            for row in rows["val"]:
                out = model(**batch([row]), use_cache=False)
                n = len(row.input_ids) - row.prompt_length
                total += out.loss.item() * n
                tokens += n
        return total / tokens

    def evaluate_test(model, active_tokenizer):
        model.eval()
        counts = {"exact": 0, "source": 0, "material": 0, "review": 0, "human_confirmation": 0}
        outputs = []
        for example in splits["test"]:
            ids = torch.tensor([prompt_ids(active_tokenizer, SYSTEM, example.prompt)], device=device)
            with torch.no_grad():
                generated = model.generate(input_ids=ids, attention_mask=torch.ones_like(ids),
                                           do_sample=False, max_new_tokens=60, use_cache=True,
                                           eos_token_id=eot, pad_token_id=eot)
            new_ids = generated[0, ids.shape[1]:].tolist()
            if eot in new_ids:
                new_ids = new_ids[:new_ids.index(eot)]
            prediction = active_tokenizer.decode(new_ids, skip_special_tokens=False).strip()
            scores = score_note(prediction, example)
            for k, v in scores.items():
                counts[k] += int(v)
            outputs.append({"input": example.prompt, "expected": example.answer,
                            "generated": prediction, "checks": scores})
        return {"n": len(outputs), "counts": counts, "examples": outputs}

    base = load_base()
    model = get_peft_model(base, LoraConfig(task_type="CAUSAL_LM", r=8, lora_alpha=16,
                                          lora_dropout=0.0, target_modules=["q_proj", "v_proj"]))
    params = [p for p in model.parameters() if p.requires_grad]
    assert params and all("lora_" in name for name, p in model.named_parameters() if p.requires_grad)
    before = [p.detach().cpu().clone() for p in params]
    optimizer = torch.optim.AdamW(params, lr=1e-4)
    torch.cuda.reset_peak_memory_stats(device)
    baseline_val = mean_val_loss(model)
    print(f"Initial validation loss: {baseline_val:.4f}", flush=True)
    random = Random(SEED)
    best_loss = float("inf")
    epochs = []
    step = 0
    batch_size = 2
    args.output.mkdir(parents=True, exist_ok=False)
    for ep in range(args.epochs):
        model.train()
        order = list(rows["train"])
        random.shuffle(order)
        losses = []
        for i in range(0, len(order), batch_size):
            optimizer.zero_grad(set_to_none=True)
            loss = model(**batch(order[i:i + batch_size]), use_cache=False).loss
            if not torch.isfinite(loss).item():
                raise RuntimeError("Non-finite loss")
            loss.backward()
            torch.nn.utils.clip_grad_norm_(params, 1.0, error_if_nonfinite=True)
            optimizer.step()
            losses.append(loss.item())
            step += 1
            if step % 6 == 0:
                print(f"Epoch {ep + 1}/{args.epochs}, step {step}, loss {loss.item():.4f}", flush=True)
        val = mean_val_loss(model)
        if not torch.isfinite(torch.tensor(val)).item():
            raise RuntimeError("Non-finite validation loss")
        epochs.append({"epoch": ep + 1, "train_loss": sum(losses) / len(losses), "val_loss": val})
        print(f"Epoch {ep + 1}: validation loss {val:.4f}", flush=True)
        if val < best_loss:
            best_loss, best_epoch = val, ep + 1
            model.save_pretrained(args.output, safe_serialization=True, save_embedding_layers=False)
    tokenizer.save_pretrained(args.output, legacy_format=False)
    assert not (args.output / "tokenizer.model").exists(), "Unexpected checkpoint copy"
    assert all(p.grad is None for p in model.parameters() if not p.requires_grad)
    assert all(torch.isfinite(p).all().item() for p in params)
    changed = sum(not torch.equal(old, p.detach().cpu()) for old, p in zip(before, params))
    assert changed > 0
    peak_gib = torch.cuda.max_memory_allocated(device) / 1024 ** 3
    trained = sum(p.numel() for p in params)
    training_seconds = time.perf_counter() - start
    del model, base, optimizer, params, before, loss
    torch.cuda.empty_cache()

    restored_tokenizer = AutoTokenizer.from_pretrained(str(args.output), local_files_only=True)
    verify_tokenizer(restored_tokenizer)
    assert restored_tokenizer.eos_token_id == restored_tokenizer.pad_token_id == eot
    restored = PeftModel.from_pretrained(load_base(), args.output, is_trainable=False).eval()
    print(f"Evaluating selected epoch {best_epoch} on held-out synthetic examples...", flush=True)
    with restored.disable_adapter():
        baseline = evaluate_test(restored, restored_tokenizer)
    adapted = evaluate_test(restored, restored_tokenizer)
    report = {"scope": "synthetic administrative notes; no incident classification",
              "seed": SEED, "device": devices[gpu], "counts": {k: len(v) for k, v in splits.items()},
              "trainable_parameters": trained, "changed_adapter_tensors": changed, "steps": step,
              "initial_val_loss": baseline_val, "epochs": epochs, "selected_epoch": best_epoch,
              "peak_gpu_gib": peak_gib, "training_and_load_seconds": training_seconds,
              "total_seconds": time.perf_counter() - start, "fresh_base_reload": True,
              "baseline_test": baseline, "adapted_test": adapted,
              "limitation": "This tiny synthetic evaluation measures format adherence only, not real SOC accuracy."}
    (args.output / "review_notes_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if not k.endswith("_test")}, indent=2), flush=True)
    print("Baseline:", baseline["counts"], "Adapter:", adapted["counts"], flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
