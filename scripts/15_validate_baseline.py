"""Re-evaluate the original eight-field adapter on all validation alerts."""

import hashlib
import json

from socalert.config import MODELS_DIR, PROCESSED_DIR
from socalert.metrics import evaluate
from socalert.triage import load_split, rejection_counts
from socalert.triage_llm import ADAPTER, load_model, predict


def main():
    rows = load_split("val")
    model, tokenizer = load_model(ADAPTER)
    labels, seconds = predict(model, tokenizer, rows, progress=True)
    report = {
        "split": "val", "n_alerts": len(rows),
        "val_sha256": hashlib.sha256((PROCESSED_DIR / "alerts_val.jsonl").read_bytes()).hexdigest(),
        "adapter_sha256": hashlib.sha256((ADAPTER / "adapter_model.safetensors").read_bytes()).hexdigest(),
        "seconds": seconds,
        "classification": evaluate([r["reference"]["label"] for r in rows], labels),
        **rejection_counts(rows, labels),
    }
    with (MODELS_DIR / "triage_baseline_val.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, indent=2) + "\n")
    print(report["overall"])


if __name__ == "__main__":
    main()
