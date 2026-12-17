"""Evaluate the frozen LoRA on every test alert and export Streamlit predictions."""

import argparse
import hashlib
import json
from pathlib import Path

import torch

from socalert.config import PROCESSED_DIR
from socalert.metrics import evaluate
from socalert.triage import demo_prediction, load_split, rejection_counts
from socalert.triage_llm import ADAPTER, load_model, predict
from socalert.triage_search import FULL_VERSION, index_prompts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--adapter", type=Path, default=ADAPTER)
    source.add_argument("--selection", type=Path, help="Verified selection.json from script 16")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--batch-size", type=int)
    args = parser.parse_args()
    if args.selection:
        selection = json.loads(args.selection.read_text(encoding="utf-8"))
        args.adapter = args.selection.parent / f"r{int(selection['selected_rank'])}"
    training = json.loads((args.adapter / "triage_report.json").read_text(encoding="utf-8"))
    if args.selection and (training not in selection["runs"] or training["rank"] != selection["selected_rank"]
                           or training["threshold"] != selection["selected"]["threshold"]
                           or "reload_max_abs_diff" not in selection):
        raise ValueError("Selected weights or threshold do not match validation")
    full = training.get("prompt_version") == FULL_VERSION
    if args.batch_size is None:
        args.batch_size = 32 if full else 64
    stem = "llm_optimized_test" if full else "llm_test"
    args.output = args.output or PROCESSED_DIR / f"{stem}.jsonl"
    args.report = args.report or PROCESSED_DIR / f"{stem}.json"
    if args.batch_size < 1 or args.output.exists() or args.report.exists() or args.output.resolve() == args.report.resolve():
        parser.error("Choose a positive batch size and two distinct new output paths")
    digest = training["adapter_sha256"]
    alerts_hash = hashlib.sha256((PROCESSED_DIR / "alerts_test.jsonl").read_bytes()).hexdigest()
    rows = load_split("test")
    model, tokenizer = load_model(args.adapter)
    torch.cuda.reset_peak_memory_stats()
    predictions, seconds = predict(model, tokenizer, rows, args.batch_size, progress=True)
    reference = [r["reference"]["label"] for r in rows]
    report = {
        "split": "test", "n_alerts": len(rows), "adapter_sha256": digest,
        "alerts_sha256": alerts_hash, "prompt_version": training["prompt_version"],
        "rank": training.get("rank", 8), "benign_threshold": training.get("threshold"),
        "evaluated_prompts": len(index_prompts(rows)[0]) if full else len(rows),
        "selected_epoch": training["selected_epoch"], "batch_size": args.batch_size,
        "inference_seconds_excluding_load_and_encoding": seconds,
        "peak_gpu_gib": torch.cuda.max_memory_allocated() / 1024**3,
        **rejection_counts(rows, predictions),
        "classification": evaluate(reference, predictions),
        "ids_on_same_alerts": evaluate(reference, [r["ids_pred"] for r in rows]),
        "ids_thresholds": {
            str(t): rejection_counts(rows, [
                "BENIGN" if r["ids_proba"][r["ids_pred"]] < t else r["ids_pred"] for r in rows
            ])["overall"] for t in (0.6, 0.7, 0.8, 0.9)
        },
    }
    if full:
        # Identical feature encoding and LM head, using plain argmax as a control.
        with model.disable_adapter():
            base, base_time = predict(model, tokenizer, rows, args.batch_size, use_threshold=False)
        argmax, _ = predict(model, tokenizer, rows, args.batch_size, use_threshold=False)
        report["base_llama"] = {
            "classification": evaluate(reference, base), **rejection_counts(rows, base),
            "inference_seconds_excluding_load_and_encoding": base_time,
        }
        report["unthresholded_lora"] = {
            "classification": evaluate(reference, argmax), **rejection_counts(rows, argmax),
        }
    for path in (args.output, args.report):
        path.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        for row, label in zip(rows, predictions, strict=True):
            stream.write(json.dumps(demo_prediction(row, label), ensure_ascii=False) + "\n")
    report["predictions_sha256"] = hashlib.sha256(args.output.read_bytes()).hexdigest()
    with args.report.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, indent=2) + "\n")
    print(report["overall"])


if __name__ == "__main__":
    main()
