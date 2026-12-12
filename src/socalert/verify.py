"""Consistency and leakage audit of the produced artifacts.

Each check returns {"name", "ok", "detail"}. `run_checks` reads only files that
the pipeline wrote (parquet splits, predictions, JSONL alerts, JSON reports, the
saved IDS model), so it can be run after any rerun: `scripts/06_verify.py`.
"""
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from .alerts import META_KEYS, RECORD_KEYS, SOURCE_FIT_ON_TRAIN, SOURCE_OOF, outcome
from .cards import CARD_FIELDS, build_card
from .config import (
    CLASSES,
    LABEL_COL,
    META_COLS,
    TEST_FOLDS,
    TRAIN_FOLDS,
    VAL_FOLDS,
)
from .data import feature_columns
from .ids import IDSModel, _clean
from .metrics import alert_outcomes, evaluate

CARD_LINE_RE = [
    re.compile(r"IDS prediction \(model output, not confirmed\): (BENIGN|DoS Hulk|FTP-Patator)"),
    re.compile(r"IDS class scores: BENIGN \d\.\d\d, DoS Hulk \d\.\d\d, FTP-Patator \d\.\d\d"),
    re.compile(r"Flow observations:"),
] + [re.compile(rf"- {re.escape(label)}: (n/a|-?\d+(\.\d\d)?)") for _, label, _ in CARD_FIELDS]


def _chk(name: str, ok: bool, detail="") -> dict:
    return {"name": name, "ok": bool(ok), "detail": detail}


def _read_jsonl(path: Path) -> list:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def _hashes(df: pd.DataFrame, feats: list) -> pd.Series:
    return pd.util.hash_pandas_object(df[feats], index=False)


def run_checks(processed: Path, reports: Path, models: Path) -> tuple:
    """Return (checks, info). `info` holds non-pass/fail numbers (e.g. duplicate cards)."""
    checks, info = [], {}
    add = lambda *a: checks.append(_chk(*a))  # noqa: E731

    j = lambda name: json.loads((reports / name).read_text(encoding="utf-8"))  # noqa: E731
    r01, r02, r03, r04 = j("01_data_report.json"), j("02_split_report.json"), j("03_rf_report.json"), j("04_alert_cards_summary.json")
    r05 = j("05_oof_report.json")

    split = {n: pd.read_parquet(processed / f"{n}.parquet") for n in ("train", "val", "test")}
    feats = feature_columns(split["train"])
    parts = list(split)

    # ---- split integrity ----------------------------------------------------
    for n in parts:
        s = r02["splits"][n]
        counts = {c: int((split[n][LABEL_COL] == c).sum()) for c in CLASSES}
        add(f"split/{n}: rows and class counts equal 02_split_report", len(split[n]) == s["rows"] and counts == s["class_counts"], f"{len(split[n])} {counts}")
    total = {c: sum(int((split[n][LABEL_COL] == c).sum()) for n in parts) for c in CLASSES}
    add("split: three parts sum to rows after cleaning", total == r02["pipeline_counts"]["after_conflict_drop"], str(total))
    add("split: raw counts in 01 and 02 reports agree", r01["class_counts"] == r02["pipeline_counts"]["raw"])
    uids = pd.concat([split[n]["uid"] for n in parts])
    add("split: uid unique across all parts", uids.is_unique)
    g = {n: set(split[n]["group"]) for n in parts}
    add("split: no group shared between parts", not (g["train"] & g["val"] or g["train"] & g["test"] or g["val"] & g["test"]))
    h = {n: _hashes(split[n], feats) for n in parts}
    ov = {
        "train&val": len(set(h["train"]) & set(h["val"])),
        "train&test": len(set(h["train"]) & set(h["test"])),
        "val&test": len(set(h["val"]) & set(h["test"])),
    }
    add("split: no identical 77-feature vector shared between parts", sum(ov.values()) == 0, str(ov))
    add("split: no repeated feature vector inside a part", all(h[n].is_unique for n in parts))
    folds = {"train": set(TRAIN_FOLDS), "val": set(VAL_FOLDS), "test": set(TEST_FOLDS)}
    add("split: fold column matches config", all(set(split[n]["fold"].unique()) <= folds[n] for n in parts))
    add("split: no +-Inf left in features", all(not np.isinf(split[n][feats].to_numpy()).any() for n in parts))

    # ---- features -----------------------------------------------------------
    sel = r03["selected_features"]
    model = IDSModel.load(models / "ids_rf.joblib")
    add(
        "features: same count in 01 report, 03 report and parquet",
        r01["n_features"] == r03["feature_selection"]["start"] == len(feats),
        f"{r01['n_features']} / {r03['feature_selection']['start']} / {len(feats)}",
    )
    add("features: no bookkeeping column or label among features", not (set(feats) & (set(META_COLS) | {LABEL_COL})))
    add("features: selected list in report equals saved model", sel == list(model.selected_) and set(sel) <= set(feats))
    add("features: model uses exactly the parquet features", list(model.all_feats_) == feats)
    train_med = _clean(split["train"][feats]).median().to_numpy()
    add("leakage: imputer medians equal train-only medians", np.allclose(model.imputer_.statistics_, train_med, equal_nan=True))

    # ---- RF report vs predictions -------------------------------------------
    sweep = {k: v["macro_f1"] for k, v in r03["sweep_val"].items()}
    add("rf report: chosen config has best validation macro-F1", sweep[r03["chosen"]] == max(sweep.values()), str(sweep))
    pred = {}
    for n in ("val", "test"):
        p = pd.read_parquet(processed / f"{n}_pred.parquet")
        pred[n] = p
        merged = p.merge(split[n][["uid", LABEL_COL]], on="uid", suffixes=("", "_s"), validate="one_to_one")
        add(f"preds/{n}: one prediction per row of the split, labels agree", len(merged) == len(split[n]) == len(p) and (merged[LABEL_COL] == merged[f"{LABEL_COL}_s"]).all())
        ev = evaluate(p[LABEL_COL], p["pred"])
        al = alert_outcomes(p[LABEL_COL], p["pred"])
        add(f"rf report/{n}: confusion matrix recomputed from predictions", ev["confusion_matrix"] == r03[n]["confusion_matrix"])
        add(f"rf report/{n}: alert counts recomputed from predictions", {k: al[k] for k in ("n_alerts", "true_alert", "false_alarm", "missed_attack")} == {k: r03[n]["alerts"][k] for k in ("n_alerts", "true_alert", "false_alarm", "missed_attack")}, str(al))

    # ---- alerts: schema, cards, separation ----------------------------------
    files = {"train": "alerts_train_full.jsonl", "train_sampled": "alerts_train.jsonl", "val": "alerts_val.jsonl", "test": "alerts_test.jsonl"}
    alerts = {k: _read_jsonl(processed / f) for k, f in files.items()}
    oof = pd.read_parquet(processed / "train_oof_pred.parquet")

    # OOF predictions
    add("oof: exactly one prediction per train row", len(oof) == len(split["train"]) and set(oof["uid"]) == set(split["train"]["uid"]) and oof["uid"].is_unique)
    gf = oof.groupby("group")["oof_fold"].nunique()
    add("oof: every group sits in one fold", (gf == 1).all())
    add("oof: fold sizes equal 05 report", sorted(oof["oof_fold"].value_counts().to_dict().items()) == sorted((int(k), v) for k, v in r05["fold_rows"].items()))
    lab = oof.merge(split["train"][["uid", LABEL_COL]], on="uid", suffixes=("", "_s"))
    add("oof: labels agree with train split", (lab[LABEL_COL] == lab[f"{LABEL_COL}_s"]).all())

    flows = {"train": split["train"], "train_sampled": split["train"], "val": split["val"], "test": split["test"]}
    preds = {"train": oof, "train_sampled": oof, "val": pred["val"], "test": pred["test"]}
    ref_split = {"train": "train", "train_sampled": "train", "val": "val", "test": "test"}
    key_sets, shapes = set(), set()
    for k, recs in alerts.items():
        sp = ref_split[k]
        add(f"alerts/{k}: record keys and meta keys as in schema", all(list(a) == RECORD_KEYS and list(a["meta"]) == META_KEYS for a in recs))
        key_sets.add(tuple(RECORD_KEYS))
        add(f"alerts/{k}: id unique, prefixed with split, meta.split correct", len({a["id"] for a in recs}) == len(recs) and all(a["id"] == f"{sp}-{a['meta']['uid']}" and a["meta"]["split"] == sp for a in recs))
        want_src = SOURCE_OOF if sp == "train" else SOURCE_FIT_ON_TRAIN
        add(f"alerts/{k}: ids_source is {want_src}", all(a["meta"]["ids_source"] == want_src for a in recs))
        add(f"alerts/{k}: every card has the fixed line format", all(len(a["card"].split("\n")) == len(CARD_LINE_RE) and all(r.fullmatch(l) for r, l in zip(CARD_LINE_RE, a["card"].split("\n"))) for a in recs))
        add(f"alerts/{k}: uid belongs to the {sp} split only", set(a["meta"]["uid"] for a in recs) <= set(split[sp]["uid"]))

        # rebuild every card from parquet values only (no label in the inputs)
        fl = flows[k].set_index("uid")
        bad = 0
        for a in recs:
            row = fl.loc[a["meta"]["uid"]]
            if build_card(row, a["ids_proba"]) != a["card"]:
                bad += 1
            if a["reference"]["outcome"] != outcome(a["reference"]["label"], a["ids_pred"]):
                bad += 1
            if a["reference"]["label"] != row[LABEL_COL]:
                bad += 1
        add(f"alerts/{k}: card and reference rebuilt from parquet match ({len(recs):,} alerts)", bad == 0, f"{bad} mismatches")

        p = preds[k]
        n_expected = int((p["pred"] != "BENIGN").sum()) if k != "train_sampled" else None
        if n_expected is not None:
            add(f"alerts/{k}: one alert per row the IDS flagged", len(recs) == n_expected, f"{len(recs)} vs {n_expected}")

    # reports 04 / 05 vs files
    for n in ("val", "test"):
        oc = pd.Series([a["reference"]["outcome"] for a in alerts[n]]).value_counts().to_dict()
        add(f"alerts report/{n}: summary equals jsonl", r04[n]["n_alerts"] == len(alerts[n]) and r04[n]["outcomes"] == oc)
    oc_full = pd.Series([a["reference"]["outcome"] for a in alerts["train"]]).value_counts().to_dict()
    add("oof report: full-train alert counts equal jsonl", r05["train_full"]["n_alerts"] == len(alerts["train"]) and r05["train_full"]["outcomes"] == oc_full)
    add("oof report: sampled alert count equals jsonl", r05["train_sampled"]["n_alerts"] == len(alerts["train_sampled"]))

    # sampling
    full_ids = {a["id"] for a in alerts["train"]}
    smp = alerts["train_sampled"]
    add("sampling: sampled alerts are a subset of the full OOF alerts", {a["id"] for a in smp} <= full_ids)
    bad_keep = [a for a in alerts["train"] if a["reference"]["outcome"] != "true_alert"]
    sid = {a["id"] for a in smp}
    add("sampling: every false alarm / wrong-type alert kept", all(a["id"] in sid for a in bad_keep), f"{len(bad_keep)} of them")
    w_out = pd.Series([a["meta"]["sample_weight"] for a in smp]).groupby([a["reference"]["outcome"] for a in smp]).sum().round(0).to_dict()
    add("sampling: weighted counts reproduce the full outcome counts", all(abs(w_out.get(k, 0) - v) <= 1 for k, v in oc_full.items()), f"{w_out} vs {oc_full}")

    # separation of parts at alert level
    ids_by = {k: {a["meta"]["uid"] for a in alerts[k]} for k in ("train", "val", "test")}
    grp_by = {k: {a["meta"]["group"] for a in alerts[k]} for k in ("train", "val", "test")}
    add("separation: no uid shared between train, val, test alerts", not (ids_by["train"] & ids_by["val"] or ids_by["train"] & ids_by["test"] or ids_by["val"] & ids_by["test"]))
    add("separation: no group shared between train, val, test alerts", not (grp_by["train"] & grp_by["val"] or grp_by["train"] & grp_by["test"] or grp_by["val"] & grp_by["test"]))

    # ---- info: identical card text across parts (limitation, not a failure) -----
    cards = {k: {a["card"] for a in alerts[k]} for k in ("train", "val", "test")}
    info["identical_card_text_shared"] = {
        "train&val": len(cards["train"] & cards["val"]),
        "train&test": len(cards["train"] & cards["test"]),
        "val&test": len(cards["val"] & cards["test"]),
    }
    shared = cards["train"] & cards["test"]
    lab_by_card = {}
    for k in ("train", "test"):
        for a in alerts[k]:
            if a["card"] in shared:
                lab_by_card.setdefault(a["card"], {}).setdefault(k, set()).add(a["reference"]["outcome"])
    info["shared_card_text_train_test_with_different_outcome"] = sum(
        1 for v in lab_by_card.values() if v.get("train") != v.get("test") or len(v.get("test", ())) > 1
    )
    cc = pd.Series([a["card"] for k in ("train", "val", "test") for a in alerts[k]])
    info["alerts_total_all_parts"] = int(len(cc))
    info["distinct_card_texts_all_parts"] = int(cc.nunique())
    return checks, info
