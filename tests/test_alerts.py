import numpy as np
import pandas as pd

from socalert.alerts import (
    META_KEYS,
    RECORD_KEYS,
    SOURCE_FIT_ON_TRAIN,
    SOURCE_OOF,
    build_alerts,
    confidence,
    outcome,
    sample_alerts,
    summarize,
)
from socalert.config import CLASSES, LABEL_COL


def _pred_frame(flows, preds, probas=None):
    df = flows.copy()
    df["uid"] = "Fake-Day:" + df["row_id"].astype(str)
    df["group"] = "Fake-Day:" + (df["row_id"] // 25).astype(str)
    out = df[["uid", "src_file", "row_id", "group", LABEL_COL]].copy()
    out["pred"] = preds
    for i, c in enumerate(CLASSES):
        out[f"p_{c}"] = [0.0 if p != c else 0.9 for p in preds] if probas is None else probas[:, i]
    return df, out


def test_outcome_mapping():
    assert outcome("DoS Hulk", "DoS Hulk") == "true_alert"
    assert outcome("BENIGN", "DoS Hulk") == "false_alarm"
    assert outcome("FTP-Patator", "DoS Hulk") == "wrong_attack_type"


def test_only_attack_predictions_become_alerts(flows):
    preds = flows[LABEL_COL].to_numpy().copy()
    preds[0] = "BENIGN"  # make sure at least one miss exists among attacks
    df, pf = _pred_frame(flows, preds)
    recs = build_alerts("test", pf, df, SOURCE_FIT_ON_TRAIN)
    assert len(recs) == int((pf["pred"] != "BENIGN").sum())
    assert all(a["ids_pred"] != "BENIGN" for a in recs)


def test_schema_identical_for_oof_and_fit_on_train(flows):
    df, pf = _pred_frame(flows, flows[LABEL_COL].to_numpy())
    fold = pd.Series(np.arange(len(df)) % 5, index=df["uid"])
    a = build_alerts("train", pf, df, SOURCE_OOF, fold=fold)
    b = build_alerts("val", pf, df, SOURCE_FIT_ON_TRAIN)
    for r in a + b:
        assert list(r) == RECORD_KEYS and list(r["meta"]) == META_KEYS
    assert a[0]["meta"]["oof_fold"] is not None and b[0]["meta"]["oof_fold"] is None
    assert a[0]["card"] == b[0]["card"]  # same builder, same text


def test_reference_label_lives_only_in_reference(flows):
    df, pf = _pred_frame(flows, flows[LABEL_COL].to_numpy())
    r = build_alerts("test", pf, df, SOURCE_FIT_ON_TRAIN)[0]
    assert set(r["reference"]) == {"label", "outcome"}
    assert "reference" not in r["card"] and "outcome" not in r["card"]
    assert "reference" not in r["observations"]


def test_card_identical_whatever_the_label(flows):
    preds = np.where(flows[LABEL_COL] == "BENIGN", "DoS Hulk", flows[LABEL_COL])  # BENIGN -> false alarms
    df, pf = _pred_frame(flows, preds)
    a = build_alerts("test", pf, df, SOURCE_FIT_ON_TRAIN)
    df2 = df.copy()
    df2[LABEL_COL] = "FTP-Patator"
    pf2 = pf.copy()
    pf2[LABEL_COL] = "FTP-Patator"
    b = build_alerts("test", pf2, df2, SOURCE_FIT_ON_TRAIN)
    assert [x["card"] for x in a] == [x["card"] for x in b]


def _synthetic_alerts(n_easy=1000, n_hard=30, n_fa=12, n_ftp=40, seed=0):
    rng = np.random.RandomState(seed)
    recs = []

    def rec(i, pred, label, conf):
        proba = {c: 0.0 for c in CLASSES}
        proba[pred] = conf
        return {
            "id": f"train-{i:06d}",
            "card": f"c{i}",
            "ids_pred": pred,
            "ids_proba": proba,
            "observations": {},
            "reference": {"label": label, "outcome": outcome(label, pred)},
            "meta": {"split": "train", "uid": str(i), "group": "g", "ids_source": SOURCE_OOF, "oof_fold": 0, "sample_weight": 1.0},
        }

    i = 0
    for _ in range(n_easy):
        recs.append(rec(i, "DoS Hulk", "DoS Hulk", rng.uniform(0.9, 1.0))); i += 1
    for _ in range(n_hard):
        recs.append(rec(i, "DoS Hulk", "DoS Hulk", rng.uniform(0.5, 0.89))); i += 1
    for _ in range(n_fa):
        recs.append(rec(i, "DoS Hulk", "BENIGN", rng.uniform(0.5, 0.95))); i += 1
    for _ in range(n_ftp):
        recs.append(rec(i, "FTP-Patator", "FTP-Patator", rng.uniform(0.9, 1.0))); i += 1
    return recs


def test_sampling_keeps_all_hard_cases_and_hits_budget():
    recs = _synthetic_alerts()
    out = sample_alerts(recs, budget=300, seed=1)
    assert len(out) == 300
    kept = {a["id"] for a in out}
    for a in recs:
        if a["reference"]["outcome"] != "true_alert" or a["ids_pred"] == "FTP-Patator" or confidence(a) < 0.9:
            assert a["id"] in kept
    assert {a["id"] for a in out} <= {a["id"] for a in recs}


def test_sampling_weights_restore_full_counts():
    recs = _synthetic_alerts()
    out = sample_alerts(recs, budget=300, seed=1)
    full = summarize(recs)["outcomes"]
    weighted = summarize(out)["weighted_outcomes"]
    for k, v in full.items():
        assert abs(weighted[k] - v) <= 1
    assert all(a["meta"]["sample_weight"] == 1.0 for a in out if a["reference"]["outcome"] != "true_alert")


def test_sampling_is_deterministic_and_does_not_mutate_input():
    recs = _synthetic_alerts()
    before = [a["meta"]["sample_weight"] for a in recs]
    a = sample_alerts(recs, budget=300, seed=7)
    b = sample_alerts(recs, budget=300, seed=7)
    c = sample_alerts(recs, budget=300, seed=8)
    assert [x["id"] for x in a] == [x["id"] for x in b]
    assert [x["id"] for x in a] != [x["id"] for x in c]
    assert before == [x["meta"]["sample_weight"] for x in recs]


def test_sampling_never_drops_the_always_kept_set():
    recs = _synthetic_alerts()
    out = sample_alerts(recs, budget=10, seed=1)  # budget below the always-kept set
    n_keep = sum(1 for a in recs if a["reference"]["outcome"] != "true_alert" or a["ids_pred"] != "DoS Hulk" or confidence(a) < 0.9)
    assert len(out) == n_keep
