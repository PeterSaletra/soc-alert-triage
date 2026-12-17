"""Merge each selected LoRA into an independent F16 GGUF and verify the exports."""

import argparse
import gc
import json
import time
from pathlib import Path

import torch

from socalert.config import CLASSES, MODELS_DIR, REPORTS_DIR
from socalert.llm_format import prompt_ids
from socalert.merge_gguf import export_copy, gguf_name, sha256, to_gguf_layout
from socalert.metrics import evaluate
from socalert.triage import SYSTEM, format_alert, load_split, rejection_counts, sample
from socalert.triage_llm import (
    ADAPTER, CHECKPOINT, EOT, MERGED_DIR, code_ids, decisions, load_gguf, load_model, logits,
)
from socalert.triage_search import FULL_VERSION, PAD_WIDTH, full_alert


@torch.inference_mode()
def scores(model, prompts, token_ids, width):
    results = torch.cat([
        logits(model, prompts[i:i + 32], token_ids, width).cpu()
        for i in range(0, len(prompts), 32)
    ])
    if not torch.isfinite(results).all():
        raise ValueError("Non-finite model scores")
    return results


def metrics(rows, result, threshold):
    labels = [CLASSES[i] for i in decisions(result, threshold)]
    return {
        "classification": evaluate([r["reference"]["label"] for r in rows], labels),
        **rejection_counts(rows, labels),
    }


@torch.inference_mode()
def chat_smoke(model, tokenizer):
    prompt = prompt_ids(tokenizer, "You are a helpful assistant.", "What is 2 + 2? Answer briefly.")
    ids = torch.tensor([prompt], device=model.device)
    out = model.generate(
        input_ids=ids, attention_mask=torch.ones_like(ids), max_new_tokens=24,
        do_sample=False, use_cache=True, eos_token_id=[EOT, 128001], pad_token_id=EOT,
    )
    return tokenizer.decode(out[0, ids.shape[1]:].tolist(), skip_special_tokens=True).strip()


def merge(adapter, target, rows, base_hash):
    start = time.perf_counter()
    spec = json.loads((adapter / "triage_report.json").read_text(encoding="utf-8"))
    cfg = json.loads((adapter / "adapter_config.json").read_text(encoding="utf-8"))
    full = spec["prompt_version"] == FULL_VERSION
    formatter = full_alert if full else format_alert
    threshold = spec.get("threshold")
    print(f"Merging {adapter.name} -> {target.name}", flush=True)
    model, tokenizer = load_model(adapter)
    prompts = [prompt_ids(tokenizer, SYSTEM, formatter(row)) for row in rows]
    codes = code_ids(tokenizer)
    width = PAD_WIDTH if full else None
    before = scores(model, prompts, codes, width)

    # PEFT performs the actual LoRA merge in the original floating-point model.
    # Only the targeted Q/V weights can change in these vanilla LoRA adapters.
    raw = model.get_base_model()
    keys = [name + ".weight" for name, layer in raw.named_modules()
            if hasattr(layer, "lora_A") and "default" in layer.lora_A]
    expected_layers = cfg["layers_to_transform"] or list(range(raw.config.num_hidden_layers))
    expected_keys = {f"model.layers.{i}.self_attn.{p}_proj.weight"
                     for i in expected_layers for p in ("q", "v")}
    if set(keys) != expected_keys or cfg["modules_to_save"] or cfg["bias"] != "none":
        raise ValueError("Unsupported adapter structure")
    merged = model.merge_and_unload(safe_merge=True).eval()
    if any("lora_" in name for name, _ in merged.named_parameters()):
        raise ValueError("LoRA layers remain after merge")
    after = scores(merged, prompts, codes, width)
    replacements = {
        gguf_name(key): to_gguf_layout(
            merged.get_parameter(key).detach().cpu().numpy(), gguf_name(key), merged.config.num_attention_heads
        )
        for key in keys
    }
    count = export_copy(CHECKPOINT, target, replacements)
    del raw, model, merged, replacements
    gc.collect()
    torch.cuda.empty_cache()

    # Independently reload the single GGUF (no adapter directory/tokenizer).
    restored, restored_tokenizer = load_gguf(target)
    if code_ids(restored_tokenizer) != codes or [
        prompt_ids(restored_tokenizer, SYSTEM, formatter(row)) for row in rows
    ] != prompts:
        raise ValueError("Embedded GGUF tokenizer differs from the training tokenizer")
    reloaded = scores(restored, prompts, codes, width)
    torch.testing.assert_close(after, reloaded, atol=1e-4, rtol=1e-4)
    changed = int((decisions(before, threshold) != decisions(reloaded, threshold)).sum())
    report = {
        "file": target.name, "bytes": target.stat().st_size, "gguf_sha256": sha256(target),
        "source_checkpoint": CHECKPOINT.name, "base_sha256": base_hash,
        "adapter_sha256": spec["adapter_sha256"], "rank": cfg["r"],
        "alpha": cfg["lora_alpha"], "adapted_layers": expected_layers,
        "trainable_parameters_before_merge": spec["trainable_parameters"],
        "merged_tensors": count, "precision": "F16 (original F32 tensors preserved)",
        "prompt_version": spec["prompt_version"], "system": spec["system"],
        "codes": spec["codes"], "token_ids": codes, "threshold": threshold,
        "selected_epoch": spec["selected_epoch"],
        "verification": {
            "split": "val", "n_alerts": len(rows),
            "changed_decisions": changed,
            "adapter_vs_merged_max_abs_logit_diff": (before - reloaded).abs().max().item(),
            "in_memory_vs_gguf_max_abs_logit_diff": (after - reloaded).abs().max().item(),
            "before": metrics(rows, before, threshold),
            "after": metrics(rows, reloaded, threshold),
            "neutral_chat_smoke": chat_smoke(restored, restored_tokenizer),
        },
        "seconds": time.perf_counter() - start,
    }
    with target.with_suffix(".json").open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(f"Verified {target.name}: {count} merged tensors, {changed}/{len(rows)} changed decisions", flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=MERGED_DIR)
    parser.add_argument("--report", type=Path, default=REPORTS_DIR / "19_merge_report.json")
    args = parser.parse_args()
    selected_dir = MODELS_DIR / "triage_search"
    selected = json.loads((selected_dir / "selection.json").read_text(encoding="utf-8"))
    rank = selected["selected_rank"]
    variants = [
        (ADAPTER, args.output_dir / "Llama-3.2-1B-Instruct-SOC-r8-f16.gguf"),
        (selected_dir / f"r{rank}", args.output_dir / f"Llama-3.2-1B-Instruct-SOC-r{rank}-f16.gguf"),
    ]
    if args.report.exists() or any(p.exists() or p.with_suffix(".json").exists() for _, p in variants):
        parser.error("Choose a new output directory and report")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    rows = sample(load_split("val"), 256)
    base_hash = sha256(CHECKPOINT)
    reports = []
    for adapter, target in variants:
        reports.append(merge(adapter, target, rows, base_hash))
        gc.collect()
        torch.cuda.empty_cache()
    if sha256(CHECKPOINT) != base_hash:
        raise ValueError("The original checkpoint changed")
    with args.report.open("x", encoding="utf-8") as stream:
        json.dump({"original_checkpoint_unchanged": True, "models": reports}, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
