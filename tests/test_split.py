import numpy as np
import pandas as pd
import pytest

from socalert.config import CLASSES, LABEL_COL, N_FOLDS
from socalert.split import add_groups_and_folds, check_integrity, clean, partition


def _prepared(flows, feats):
    df, steps, n_inf = clean(flows, feats)
    return add_groups_and_folds(df, block_rows=25, n_folds=N_FOLDS, seed=1), steps, n_inf


def test_clean_replaces_inf_and_counts(flows, feats):
    f = flows.copy()
    f.loc[0, feats[0]] = np.inf
    f.loc[1, feats[1]] = -np.inf
    out, steps, n_inf = clean(f, feats)
    assert n_inf == 2
    assert not np.isinf(out[feats].to_numpy()).any()
    assert out[feats].isna().sum().sum() == 2  # rows kept, not dropped


def test_exact_duplicates_dropped_once(flows, feats):
    dup = flows.iloc[[5]].copy()
    dup["row_id"] = 10_000
    out, steps, _ = clean(pd.concat([flows, dup], ignore_index=True), feats)
    assert sum(steps["after_exact_dedup"].values()) == len(flows)
    assert len(out) == len(flows)


def test_conflicting_labels_dropped_both(flows, feats):
    i = flows.index[flows[LABEL_COL] == "BENIGN"][0]
    twin = flows.iloc[[i]].copy()
    twin[LABEL_COL] = "DoS Hulk"
    twin["row_id"] = 10_000
    out, _, _ = clean(pd.concat([flows, twin], ignore_index=True), feats)
    assert len(out) == len(flows) - 1  # original row + its conflicting twin removed
    assert not (out["row_id"] == i).any()


def test_folds_never_split_a_group_and_cover_all_rows(flows, feats):
    df, _, _ = _prepared(flows, feats)
    assert df.groupby("group")["fold"].nunique().max() == 1
    assert set(df["fold"].unique()) == set(range(N_FOLDS))
    assert df["uid"].is_unique


def test_parts_are_disjoint_and_complete(flows, feats):
    df, _, _ = _prepared(flows, feats)
    parts = partition(df)
    assert sum(len(p) for p in parts.values()) == len(df)
    uid = [set(p["uid"]) for p in parts.values()]
    assert not (uid[0] & uid[1] or uid[0] & uid[2] or uid[1] & uid[2])
    overlap = check_integrity(parts, feats)
    assert overlap == {"train&val": 0, "train&test": 0, "val&test": 0}


def test_split_is_reproducible(flows, feats):
    a, _, _ = _prepared(flows, feats)
    b, _, _ = _prepared(flows, feats)
    assert (a["fold"].to_numpy() == b["fold"].to_numpy()).all()


def test_integrity_check_catches_shared_group(flows, feats):
    df, _, _ = _prepared(flows, feats)
    parts = partition(df)
    parts["val"] = pd.concat([parts["val"], parts["train"].iloc[:1]])
    with pytest.raises(AssertionError):
        check_integrity(parts, feats)


def test_integrity_check_catches_shared_feature_vector(flows, feats):
    df, _, _ = _prepared(flows, feats)
    parts = partition(df)
    leak = parts["train"].iloc[[0]].copy()
    leak["group"] = "other:0"
    parts["test"] = pd.concat([parts["test"], leak])
    with pytest.raises(AssertionError):
        check_integrity(parts, feats)


def test_every_class_in_every_part(flows, feats):
    df, _, _ = _prepared(flows, feats)
    for p in partition(df).values():
        assert set(p[LABEL_COL]) == set(CLASSES)
