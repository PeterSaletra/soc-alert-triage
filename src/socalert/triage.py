"""CIC-IDS2017 alert triage. Only format_alert constructs model input."""

import json
from bisect import bisect_right
from collections import defaultdict
from random import Random

from .config import ATTACK_CLASSES, CLASSES, HARD_CONFIDENCE, PROCESSED_DIR, SEED

SYSTEM = "Classify the IDS alert. Reply A for BENIGN, B for DoS Hulk, C for FTP-Patator."
CODES = {"A": "BENIGN", "B": "DoS Hulk", "C": "FTP-Patator"}
PROMPT_VERSION = "flow8-ids-bands-v1"


def format_alert(row: dict) -> str:
    obs = row["observations"]
    pred = row["ids_pred"]
    score = row["ids_proba"][pred]
    band = ("very low", "low", "medium", "high", "very high")[bisect_right((0.6, 0.7, 0.8, 0.9), score)]
    return (
        f"IDS {pred} {score:.2f} ({band})\n"
        f"Port {obs['Destination port']} duration_us {obs['Flow duration (microseconds)']}\n"
        f"Packets {obs['Forward packets']}/{obs['Backward packets']} "
        f"bytes {obs['Forward bytes']}/{obs['Backward bytes']} "
        f"TCP window in reverse {obs['Initial TCP window backward (bytes)']} "
        f"forward {obs['Initial TCP window forward (bytes)']}"
    )


def load_split(split, directory=PROCESSED_DIR):
    source = {"train": "out_of_fold", "val": "fit_on_train", "test": "fit_on_train"}[split]
    rows = []
    seen = set()
    with (directory / f"alerts_{split}.jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            meta = row["meta"]
            if meta["split"] != split or meta["ids_source"] != source or not meta["group"]:
                raise ValueError(f"Unexpected split or IDS source: {row['id']}")
            if row["id"] in seen or row["ids_pred"] not in ATTACK_CLASSES:
                raise ValueError(f"Duplicate or invalid alert: {row['id']}")
            if row["reference"]["label"] not in CLASSES:
                raise ValueError(f"Unknown reference: {row['id']}")
            seen.add(row["id"])
            rows.append(row)
    if not rows:
        raise ValueError(f"Empty {split} split")
    return rows


def sample(rows, easy_per_class):
    """Keep difficult cases and all false alarms. Only subsample easy attacks."""
    rng = Random(SEED)
    easy = defaultdict(list)
    selected = []
    for row in rows:
        label = row["reference"]["label"]
        pred = row["ids_pred"]
        if label != pred or row["ids_proba"][pred] < HARD_CONFIDENCE:
            selected.append(row)
        else:
            easy[label].append(row)
    for label in ATTACK_CLASSES:
        selected.extend(rng.sample(easy[label], min(easy_per_class, len(easy[label]))))
    rng.shuffle(selected)
    return selected


def rejection_counts(rows, predictions):
    """Return Streamlit counters, grouping by the original IDS prediction."""
    def counts(pairs):
        benign = [pred for row, pred in pairs if row["reference"]["label"] == "BENIGN"]
        attacks = [pred for row, pred in pairs if row["reference"]["label"] != "BENIGN"]
        return {
            "false_alarms_rejected": benign.count("BENIGN"), "false_alarms_total": len(benign),
            "attack_alerts_rejected": attacks.count("BENIGN"), "attack_alerts_total": len(attacks),
        }

    pairs = list(zip(rows, predictions, strict=True))
    return {
        "overall": counts(pairs),
        "by_ids_pred": {c: counts([(r, p) for r, p in pairs if r["ids_pred"] == c]) for c in ATTACK_CLASSES},
    }


def demo_prediction(row, label):
    obs = row["observations"]
    return {
        "id": row["id"], "llm_pred": label,
        "description": (
            f"Opis szablonowy · port docelowy {obs['Destination port']}, "
            f"pakiety w przód/wstecz {obs['Forward packets']}/{obs['Backward packets']}. "
            f"IDS wskazuje {row['ids_pred']}, Llama + LoRA wskazuje {label}. "
            "Wynik wymaga weryfikacji analityka."
        ),
    }
