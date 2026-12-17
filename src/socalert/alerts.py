"""Alert records: one JSONL schema for train (out-of-fold), val and test.

alert = IDS predicted an attack class. Record layout (identical in every split):

  id         "<split>-<uid>"
  card       full text (see cards.py). LoRA uses a compact view of the same fields.
  ids_pred   IDS predicted class (also printed on the card)
  ids_proba  IDS class scores (also printed on the card, rounded to 2 decimals)
  observations  flow fields shown on the card, as readable name -> value
  reference  {label, outcome}  <- training target / evaluation ONLY, never model input
  meta       bookkeeping, never model input:
               split, uid, group, ids_source ("fit_on_train" | "out_of_fold"),
               oof_fold (int for train, else null), sample_weight (1.0 unless sampled)
"""
import numpy as np
import pandas as pd

from .cards import CARD_COLUMNS, build_card, flow_observations
from .config import ATTACK_CLASSES, CLASSES, LABEL_COL

SOURCE_FIT_ON_TRAIN = "fit_on_train"
SOURCE_OOF = "out_of_fold"

RECORD_KEYS = ["id", "card", "ids_pred", "ids_proba", "observations", "reference", "meta"]
META_KEYS = ["split", "uid", "group", "ids_source", "oof_fold", "sample_weight"]


def outcome(label: str, pred: str) -> str:
    if label == pred:
        return "true_alert"
    return "false_alarm" if label == "BENIGN" else "wrong_attack_type"


def build_alerts(
    split: str, pred: pd.DataFrame, flows: pd.DataFrame, source: str, fold: pd.Series | None = None
) -> list:
    """Alerts for one split.

    pred : frame from `ids.predict_frame` (uid, group, Label, pred, p_<class>).
    flows: frame with `uid` + CARD_COLUMNS (other columns ignored).
    fold : optional Series indexed by uid with the OOF fold of every row.
    """
    pred = pred[pred["pred"] != "BENIGN"]
    flows = flows[["uid"] + CARD_COLUMNS].set_index("uid").loc[pred["uid"]]
    flow_rows = flows.to_dict("records")
    records = []
    for r, row in zip(pred.to_dict("records"), flow_rows):
        proba = {c: float(r[f"p_{c}"]) for c in CLASSES}
        label = r[LABEL_COL]
        records.append(
            {
                "id": f"{split}-{r['uid']}",
                "card": build_card(row, proba),
                "ids_pred": r["pred"],
                "ids_proba": proba,
                "observations": flow_observations(row),
                "reference": {"label": label, "outcome": outcome(label, r["pred"])},
                "meta": {
                    "split": split,
                    "uid": r["uid"],
                    "group": r["group"],
                    "ids_source": source,
                    "oof_fold": None if fold is None else int(fold[r["uid"]]),
                    "sample_weight": 1.0,
                },
            }
        )
    return records


def confidence(a: dict) -> float:
    return max(a["ids_proba"].values())


def sample_alerts(alerts: list, budget: int, seed: int, hard_conf: float = 0.9) -> list:
    """Shrink an alert list to about `budget` records without losing the hard cases.

    Always kept: every alert that is not a true alert (false alarms, wrong attack
    type), every alert of a non-dominant attack class, every true alert whose IDS
    confidence is below `hard_conf`. The remaining "easy" true alerts (the bulk of
    the dominant attack) are sampled uniformly without replacement to fill the
    budget; each kept easy alert gets sample_weight = n_easy / n_kept so that
    weighted counts reproduce the full list. Kept alerts keep sample_weight 1.0.
    If the always-kept set alone exceeds the budget, nothing is dropped from it.
    """
    n_by_attack = pd.Series([a["ids_pred"] for a in alerts]).value_counts()
    dominant = n_by_attack.idxmax() if len(n_by_attack) else None

    def always(a):
        return (
            a["reference"]["outcome"] != "true_alert"
            or a["ids_pred"] != dominant
            or confidence(a) < hard_conf
        )

    keep = [a for a in alerts if always(a)]
    easy = [a for a in alerts if not always(a)]
    n_take = max(0, min(len(easy), budget - len(keep)))
    rng = np.random.RandomState(seed)
    chosen = set(rng.choice(len(easy), size=n_take, replace=False).tolist()) if n_take else set()
    weight = len(easy) / n_take if n_take else 0.0

    out = []
    for i, a in enumerate(easy):
        if i in chosen:
            b = {**a, "meta": {**a["meta"], "sample_weight": weight}}
            out.append(b)
    out += keep
    out.sort(key=lambda a: a["id"])  # stable, order-independent output
    return out


def summarize(alerts: list) -> dict:
    """Counts used in the reports. Weighted counts use meta.sample_weight."""
    df = pd.DataFrame(
        {
            "pred": [a["ids_pred"] for a in alerts],
            "outcome": [a["reference"]["outcome"] for a in alerts],
            "label": [a["reference"]["label"] for a in alerts],
            "w": [a["meta"]["sample_weight"] for a in alerts],
        }
    )
    by_pred = {
        p: {o: int(n) for o, n in g["outcome"].value_counts().items()}
        for p, g in df.groupby("pred")
    }
    return {
        "n_alerts": int(len(df)),
        "outcomes": {k: int(v) for k, v in df["outcome"].value_counts().items()},
        "by_ids_pred": by_pred,
        "by_reference_label": {k: int(v) for k, v in df["label"].value_counts().items()},
        "weighted_outcomes": {k: round(float(v), 1) for k, v in df.groupby("outcome")["w"].sum().items()},
    }


__all__ = [
    "ATTACK_CLASSES",
    "build_alerts",
    "sample_alerts",
    "summarize",
    "outcome",
    "confidence",
    "RECORD_KEYS",
    "META_KEYS",
]
