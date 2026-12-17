"""Full-card LoRA experiment. Validation labels are used only for scoring."""

import math
from bisect import bisect_right

import numpy as np

from .cards import CARD_FIELDS
from .config import CLASSES, HARD_CONFIDENCE

FULL_VERSION = "flow17-log2-v1"
THRESHOLDS = (*[i / 20 for i in range(1, 20)], 0.99, 0.999)
PAD_WIDTH = 144


def _bin(text):
    if text == "n/a" or float(text) <= 0:
        return text
    return f"2^{math.floor(math.log2(float(text)))}"


def full_alert(row):
    """Use all 17 measurements. Keep exact values for low-confidence alerts."""
    pred = row["ids_pred"]
    score = row["ids_proba"][pred]
    band = bisect_right((0.6, 0.7, 0.8, HARD_CONFIDENCE), score)
    values = [row["observations"][field] for _, field, _ in CARD_FIELDS]
    # Quantize continuous fields for high-confidence traffic. Counts, flags,
    # ports and initial window sizes remain exact, including the sentinel -1.
    if score >= HARD_CONFIDENCE:
        for i in (1, 4, 5, 6, 7, 8, 9):
            values[i] = _bin(values[i])
    port, duration, pf, pb, bf, bb, bps, pps, mf, mb, syn, ack, psh, rst, fin, wf, wb = values
    return (
        f"IDS {pred} {score:.2f} band {band}\n"
        f"Port {port} us {duration} packets {pf}/{pb} bytes {bf}/{bb}\n"
        f"B/s {bps} pkt/s {pps} mean bytes {mf}/{mb}\n"
        f"SYN ACK PSH RST FIN {syn} {ack} {psh} {rst} {fin}\n"
        f"TCP window reverse {wb} forward {wf}"
    )


def index_prompts(rows, formatter=full_alert):
    """Evaluate equal prompts once, retaining the original multiplicities and order."""
    unique = {}
    indices = []
    for row in rows:
        prompt = formatter(row)
        indices.append(unique.setdefault(prompt, len(unique)))
    return list(unique), indices


def choose_threshold(probabilities, targets, thresholds=THRESHOLDS):
    """Maximize BENIGN F1. Break ties in favor of fewer discarded attacks."""
    truth = np.asarray(targets)
    scores = np.asarray(probabilities)
    if scores.shape != (len(truth), len(CLASSES)) or not np.isfinite(scores).all():
        raise ValueError("Invalid class scores")
    benign = truth == CLASSES.index("BENIGN")
    if not benign.any() or benign.all():
        raise ValueError("Need both false alarms and real attacks for calibration")
    candidates = []
    for threshold in thresholds:
        rejected = scores[:, 0] >= threshold
        tp = int((benign & rejected).sum())
        fp = int((~benign & rejected).sum())
        candidates.append({
            "threshold": threshold, "benign_f1": 2 * tp / (int(benign.sum()) + tp + fp),
            "false_alarms_rejected": tp, "attack_alerts_rejected": fp,
        })
    return max(candidates, key=lambda x: (x["benign_f1"], -x["attack_alerts_rejected"], x["threshold"]))
