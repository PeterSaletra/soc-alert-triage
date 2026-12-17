"""Audit both test exports and summarize the frozen LoRA search without GPU."""

import argparse
import hashlib
import json
from pathlib import Path

from socalert.config import CLASSES, MODELS_DIR, PROCESSED_DIR, REPORTS_DIR
from socalert.metrics import evaluate
from socalert.triage import load_split, rejection_counts, sample
from socalert.triage_search import full_alert


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_export(stem, rows, alerts_hash):
    report = read(PROCESSED_DIR / f"{stem}.json")
    path = PROCESSED_DIR / f"{stem}.jsonl"
    if report["alerts_sha256"] != alerts_hash or report["predictions_sha256"] != digest(path):
        raise ValueError(f"{stem}: changed test files")
    labels = []
    with path.open(encoding="utf-8") as stream:
        for row, line in zip(rows, stream, strict=True):
            prediction = json.loads(line)
            if prediction["id"] != row["id"] or prediction["llm_pred"] not in CLASSES:
                raise ValueError(f"{stem}: misaligned prediction or unknown class")
            labels.append(prediction["llm_pred"])
    metrics = evaluate([r["reference"]["label"] for r in rows], labels)
    if metrics != report["classification"] or any(
        report[key] != value for key, value in rejection_counts(rows, labels).items()
    ):
        raise ValueError(f"{stem}: results differ from the exported predictions")
    return report, labels


def summary(metrics):
    return dict(metrics["overall"], **metrics["classification"]["per_class"]["BENIGN"],
                macro_f1=metrics["classification"]["macro_f1"])


def overlap_audit(rows, old, new):
    train = sample(load_split("train"), 1536)
    seen = set(map(full_alert, train))
    val = load_split("val")
    groups = {r["meta"]["group"] for r in train + val}
    if groups.intersection(r["meta"]["group"] for r in rows):
        raise ValueError("Overlapping train/val and test groups")
    unseen = [i for i, row in enumerate(rows) if full_alert(row) not in seen]
    return {
        "distinct_train_inputs": len(seen),
        "validation_inputs_seen_in_training": sum(full_alert(r) in seen for r in val),
        "test_inputs_seen_in_training": len(rows) - len(unseen),
        "test_unseen_count": len(unseen),
        "unseen_only": {
            key: rejection_counts([rows[i] for i in unseen], [labels[i] for i in unseen])["overall"]
            for key, labels in (("baseline", old), ("selected", new))
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports", type=Path, default=REPORTS_DIR)
    args = parser.parse_args()
    selection = read(MODELS_DIR / "triage_search" / "selection.json")
    baseline = read(MODELS_DIR / "triage_baseline_val.json")
    if selection["val_sha256"] != baseline["val_sha256"] or baseline["val_sha256"] != digest(
        PROCESSED_DIR / "alerts_val.jsonl"
    ):
        raise ValueError("Validation splits differ")
    winner = next(run for run in selection["runs"] if run["rank"] == selection["selected_rank"])
    rows = load_split("test")
    alerts_hash = digest(PROCESSED_DIR / "alerts_test.jsonl")
    first, old = verify_export("llm_test", rows, alerts_hash)
    current, new = verify_export("llm_optimized_test", rows, alerts_hash)
    if (first["adapter_sha256"] != baseline["adapter_sha256"]
            or current["adapter_sha256"] != winner["adapter_sha256"]
            or current["benign_threshold"] != selection["selected"]["threshold"]):
        raise ValueError("Test adapter or threshold differs from validation")
    changes = {"corrected": 0, "introduced": 0, "unchanged": 0, "changed_wrong_class": 0}
    for row, a, b in zip(rows, old, new, strict=True):
        label = row["reference"]["label"]
        if a == b:
            changes["unchanged"] += 1
        elif b == label:
            changes["corrected"] += 1
        elif a == label:
            changes["introduced"] += 1
        else:
            changes["changed_wrong_class"] += 1
    result = {
        "validation": {
            "baseline": summary(baseline),
            "runs": [dict(rank=r["rank"], **r["epochs"][r["selected_epoch"] - 1]) for r in selection["runs"]],
            "selected_rank": winner["rank"],
        },
        "test": {
            "n_alerts": len(rows),
            "baseline": summary(first), "base_llama": summary(current["base_llama"]),
            "argmax": summary(current["unthresholded_lora"]), "selected": summary(current),
            "paired_changes": changes,
            "prompt_overlap": overlap_audit(rows, old, new),
        },
    }
    files = {"15_triage_baseline_val.json": baseline, "16_triage_selection.json": selection,
             "17_triage_test.json": current, "17_triage_comparison.json": result}
    args.reports.mkdir(exist_ok=True, parents=True)
    for name, value in files.items():
        path = args.reports / name
        if path.exists() and read(path) != value:
            raise FileExistsError(f"Different report already exists: {path}")
    for name, value in files.items():
        path = args.reports / name
        if not path.exists():
            path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
