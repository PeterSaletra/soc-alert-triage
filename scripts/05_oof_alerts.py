"""Step 5: out-of-fold IDS alerts for the training split (LLM training data).

Why: the Llama head must learn from IDS output produced by a model that never saw
that flow. Here the train split is cut into 5 class-stratified folds grouped by
`group`; for each fold a fresh IDS (median imputation + feature selection + RF,
same config as the baseline) is fitted on the other 4 folds and scores the held-out
one. Validation and test are not read, not used for any choice, and keep their
alerts from scripts/04 (IDS fitted on the whole train split).

Writes
  data/processed/train_oof_pred.parquet   one OOF prediction per train row
  data/processed/alerts_train_full.jsonl  every OOF alert (same schema as val/test)
  data/processed/alerts_train.jsonl       sampled to ~TRAIN_ALERT_BUDGET, with meta.sample_weight
  reports/05_oof_report.json + .md

Run:  .venv/bin/python -I scripts/05_oof_alerts.py   (needs 01-04 first; a few minutes)
"""
import json
import time

import numpy as np
import pandas as pd

from socalert.alerts import SOURCE_OOF, build_alerts, confidence, sample_alerts, summarize
from socalert.cards import CARD_COLUMNS
from socalert.config import (
    CLASSES,
    HARD_CONFIDENCE,
    LABEL_COL,
    MODELS_DIR,
    N_OOF_FOLDS,
    PROCESSED_DIR,
    REPORTS_DIR,
    RF_CONFIGS,
    SEED,
    TRAIN_ALERT_BUDGET,
)
from socalert.data import feature_columns
from socalert.ids import IDSModel, predict_frame
from socalert.metrics import alert_outcomes, cm_markdown, evaluate
from socalert.oof import oof_predict


def write_jsonl(path, records) -> None:
    with open(path, "w", encoding="utf-8") as f:
        for a in records:
            f.write(json.dumps(a) + "\n")


def conf_stats(alerts: list) -> dict:
    out = {}
    for o in ("true_alert", "false_alarm", "wrong_attack_type"):
        c = np.array([confidence(a) for a in alerts if a["reference"]["outcome"] == o])
        out[o] = (
            {"n": int(len(c)), "median": round(float(np.median(c)), 4), "p10": round(float(np.quantile(c, 0.1)), 4), "p90": round(float(np.quantile(c, 0.9)), 4)}
            if len(c)
            else {"n": 0}
        )
    return out


def conf_baseline(alerts: list) -> dict:
    is_fa = np.array([a["reference"]["outcome"] == "false_alarm" for a in alerts], dtype=bool)
    conf = np.array([confidence(a) for a in alerts])
    return {
        f"reject_if_ids_conf_below_{t}": {
            "false_alarms_rejected": int((is_fa & (conf < t)).sum()),
            "false_alarms_total": int(is_fa.sum()),
            "other_alerts_rejected": int((~is_fa & (conf < t)).sum()),
            "other_alerts_total": int((~is_fa).sum()),
        }
        for t in (0.6, 0.7, 0.8, 0.9)
    }


def main() -> None:
    t0 = time.time()
    r03 = json.loads((REPORTS_DIR / "03_rf_report.json").read_text(encoding="utf-8"))
    r02 = json.loads((REPORTS_DIR / "02_split_report.json").read_text(encoding="utf-8"))
    chosen = r03["chosen"]
    params = RF_CONFIGS[chosen]

    train = pd.read_parquet(PROCESSED_DIR / "train.parquet")
    feats = feature_columns(train)
    print(f"train rows {len(train):,}, features {len(feats)}, IDS config {chosen} {params}", flush=True)

    pred, fold, info = oof_predict(
        train, feats, N_OOF_FOLDS, SEED, lambda: IDSModel(rf_params=params),
        log=lambda s: print(s, flush=True),
    )
    pred["oof_fold"] = pred["uid"].map(fold).astype("int8")
    pred.to_parquet(PROCESSED_DIR / "train_oof_pred.parquet", index=False)

    alerts = build_alerts("train", pred, train[["uid"] + CARD_COLUMNS], SOURCE_OOF, fold)
    alerts.sort(key=lambda a: a["id"])
    sampled = sample_alerts(alerts, TRAIN_ALERT_BUDGET, SEED, HARD_CONFIDENCE)
    write_jsonl(PROCESSED_DIR / "alerts_train_full.jsonl", alerts)
    write_jsonl(PROCESSED_DIR / "alerts_train.jsonl", sampled)

    # ---- numbers for the report ------------------------------------------------
    final_sel = set(r03["selected_features"])
    folds = []
    for i in info:
        held = pred[pred["oof_fold"] == i["fold"]]
        al = alert_outcomes(held[LABEL_COL], held["pred"])
        s = set(i["selected_features"])
        folds.append(
            {
                "fold": i["fold"],
                "fit_rows": i["fit_rows"],
                "held_rows": i["held_rows"],
                "fit_groups": i["fit_groups"],
                "held_groups": i["held_groups"],
                "n_selected": len(s),
                "selected_overlap_with_final_ids": len(s & final_sel),
                "alerts": al["n_alerts"],
                "false_alarms": al["false_alarm"],
                "missed_attacks": al["missed_attack"],
            }
        )
    ev = evaluate(pred[LABEL_COL], pred["pred"])
    al = alert_outcomes(pred[LABEL_COL], pred["pred"])

    # in-sample scoring by the IDS that val/test alerts come from: why OOF is needed
    final = IDSModel.load(MODELS_DIR / "ids_rf.joblib")
    ins = predict_frame(final, train)
    in_sample = {**evaluate(ins[LABEL_COL], ins["pred"]), "alerts": alert_outcomes(ins[LABEL_COL], ins["pred"])}

    other = {}
    for n in ("val", "test"):
        p = pd.read_parquet(PROCESSED_DIR / f"{n}_pred.parquet")
        other[n] = {"rows": int(len(p)), "alerts": alert_outcomes(p[LABEL_COL], p["pred"])}

    rep = {
        "ids_config": chosen,
        "ids_params": params,
        "n_folds": N_OOF_FOLDS,
        "seed": SEED,
        "train_rows": int(len(train)),
        "train_row_class_counts": {c: int((train[LABEL_COL] == c).sum()) for c in CLASSES},
        "fold_rows": {str(k): int(v) for k, v in pred["oof_fold"].value_counts().sort_index().items()},
        "folds": folds,
        "oof": {**ev, "alerts": al},
        "train_in_sample_for_comparison": in_sample,
        "val_test_alerts_for_comparison": other,
        "train_full": {**summarize(alerts), "ids_confidence": conf_stats(alerts), "confidence_threshold_baseline": conf_baseline(alerts)},
        "train_sampled": {**summarize(sampled), "budget": TRAIN_ALERT_BUDGET, "hard_confidence": HARD_CONFIDENCE},
        "split_rows": {k: v["class_counts"] for k, v in r02["splits"].items()},
        "seconds": round(time.time() - t0),
    }
    (REPORTS_DIR / "05_oof_report.json").write_text(json.dumps(rep, indent=2), encoding="utf-8")
    md = render(rep)
    (REPORTS_DIR / "05_oof_report.md").write_text(md, encoding="utf-8")
    print(md)


def render(rep: dict) -> str:
    o = rep["oof"]
    a = o["alerts"]
    L = [
        "# Out-of-fold IDS alerts for training (step 5)",
        "",
        f"IDS config `{rep['ids_config']}` {rep['ids_params']}. {rep['n_folds']} folds, class-stratified, grouped by `group` "
        f"(seed {rep['seed']}). For each fold a fresh IDS (imputer medians, feature selection, RF) is fitted on the other folds of "
        "the train split only. Validation and test were not read to build this.",
        "",
        "## Folds",
        "",
        "| fold | fit rows | scored rows | scored groups | selected feats (shared with final IDS) | alerts | false alarms | missed attacks |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for f in rep["folds"]:
        L.append(
            f"| {f['fold']} | {f['fit_rows']:,} | {f['held_rows']:,} | {f['held_groups']} | "
            f"{f['n_selected']} ({f['selected_overlap_with_final_ids']}) | {f['alerts']:,} | {f['false_alarms']} | {f['missed_attacks']} |"
        )
    L += ["", "## OOF predictions over the whole train split", "", cm_markdown(o), ""]
    L += ["| class | precision | recall | F1 | support |", "|---|---:|---:|---:|---:|"]
    for c, v in o["per_class"].items():
        L.append(f"| {c} | {v['precision']:.4f} | {v['recall']:.4f} | {v['f1']:.4f} | {v['support']:,} |")
    L += [
        "",
        f"macro-F1 {o['macro_f1']:.4f} · accuracy {o['accuracy']:.4f}",
        "",
        f"Alerts: **{a['n_alerts']:,}** → true {a['true_alert']:,}, wrong attack type {a['wrong_attack_type']}, "
        f"**false alarms {a['false_alarm']}**; missed attacks {a['missed_attack']}.",
        "",
        "## Why out-of-fold: the same IDS scoring its own training rows",
        "",
    ]
    ins = rep["train_in_sample_for_comparison"]["alerts"]
    L += [
        f"IDS fitted on all of train, scoring train: alerts {ins['n_alerts']:,}, false alarms **{ins['false_alarm']}**, "
        f"missed attacks {ins['missed_attack']}. Out-of-fold: false alarms **{a['false_alarm']}**, missed {a['missed_attack']}. "
        "In-sample alerts would show the head almost no false alarms.",
        "",
        "## Comparison of alert sources",
        "",
        "| part | IDS | rows | alerts | true | false alarms | missed attacks |",
        "|---|---|---:|---:|---:|---:|---:|",
        f"| train | out-of-fold | {rep['train_rows']:,} | {a['n_alerts']:,} | {a['true_alert']:,} | {a['false_alarm']} | {a['missed_attack']} |",
    ]
    for n, v in rep["val_test_alerts_for_comparison"].items():
        x = v["alerts"]
        L.append(f"| {n} | fit on train | {v['rows']:,} | {x['n_alerts']:,} | {x['true_alert']:,} | {x['false_alarm']} | {x['missed_attack']} |")
    L += ["", "IDS confidence (max class score) of train OOF alerts:", "", "| outcome | n | median | p10 | p90 |", "|---|---:|---:|---:|---:|"]
    for k, v in rep["train_full"]["ids_confidence"].items():
        if v["n"]:
            L.append(f"| {k} | {v['n']:,} | {v['median']} | {v['p10']} | {v['p90']} |")
    L += ["", "## Alerts handed to the LLM trainer", ""]
    full, smp = rep["train_full"], rep["train_sampled"]
    L += [
        "| file | alerts | outcomes (rows) | outcomes (weighted) |",
        "|---|---:|---|---|",
        f"| `alerts_train_full.jsonl` | {full['n_alerts']:,} | {full['outcomes']} | {full['weighted_outcomes']} |",
        f"| `alerts_train.jsonl` | {smp['n_alerts']:,} | {smp['outcomes']} | {smp['weighted_outcomes']} |",
        "",
        f"Sampling (seed {rep['seed']}, budget {smp['budget']:,}): every false alarm, wrong-type alert, non-dominant-class alert and "
        f"true alert with IDS confidence < {smp['hard_confidence']} is kept; the rest (easy true alerts of the dominant class) is "
        "sampled uniformly and carries `meta.sample_weight` = n_easy / n_kept. All other alerts have weight 1.0.",
        "",
        "By IDS prediction × outcome (sampled file, rows): " + json.dumps(smp["by_ids_pred"]),
        "",
        "Reject-if-IDS-confidence-below-t on full OOF train alerts (reference baseline):",
        "",
        "| t | false alarms rejected | other alerts rejected |",
        "|---:|---:|---:|",
    ]
    for k, v in full["confidence_threshold_baseline"].items():
        L.append(f"| {k.rsplit('_', 1)[1]} | {v['false_alarms_rejected']}/{v['false_alarms_total']} | {v['other_alerts_rejected']:,}/{v['other_alerts_total']:,} |")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
