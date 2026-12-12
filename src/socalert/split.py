"""Cleaning and grouped, class-stratified train/val/test split (logic of scripts/02_split.py).

Nothing here is learned from data, so doing it before the split leaks nothing:
  1. +-Inf -> NaN
  2. drop exact duplicates (same features + label), keep the first
  3. drop conflicting rows (same features, different label)
  4. group = contiguous block of BLOCK_ROWS rows of one day file
  5. StratifiedGroupKFold: folds -> train / val / test, whole groups never split
"""
import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

from .config import (
    BLOCK_ROWS,
    CLASSES,
    LABEL_COL,
    N_FOLDS,
    SEED,
    TEST_FOLDS,
    TRAIN_FOLDS,
    VAL_FOLDS,
)


def class_counts(df: pd.DataFrame) -> dict:
    return {c: int((df[LABEL_COL] == c).sum()) for c in CLASSES}


def clean(df: pd.DataFrame, feats: list):
    """Steps 1-3. Returns (clean df with reset index, per-step class counts, n Inf cells)."""
    steps = {"raw": class_counts(df)}
    df = df.copy()
    n_inf = int(np.isinf(df[feats].to_numpy()).sum())
    df[feats] = df[feats].replace([np.inf, -np.inf], np.nan)

    df = df[~df.duplicated(subset=feats + [LABEL_COL], keep="first")]
    steps["after_exact_dedup"] = class_counts(df)

    conflict = df.duplicated(subset=feats, keep=False)
    df = df[~conflict].reset_index(drop=True)
    steps["after_conflict_drop"] = class_counts(df)
    return df, steps, n_inf


def add_groups_and_folds(
    df: pd.DataFrame, block_rows: int = BLOCK_ROWS, n_folds: int = N_FOLDS, seed: int = SEED
) -> pd.DataFrame:
    """Steps 4-5: add `group`, `uid`, `fold` columns."""
    df = df.copy()
    df["group"] = df["src_file"] + ":" + (df["row_id"] // block_rows).astype(str)
    df["uid"] = df["src_file"] + ":" + df["row_id"].astype(str)
    sgkf = StratifiedGroupKFold(n_splits=n_folds, shuffle=True, random_state=seed)
    fold = np.full(len(df), -1, dtype=np.int8)
    for k, (_, idx) in enumerate(sgkf.split(df, df[LABEL_COL], df["group"])):
        fold[idx] = k
    if (fold < 0).any():
        raise AssertionError("some rows were not assigned to a fold")
    df["fold"] = fold
    return df


def partition(df: pd.DataFrame) -> dict:
    return {
        "train": df[df["fold"].isin(TRAIN_FOLDS)],
        "val": df[df["fold"].isin(VAL_FOLDS)],
        "test": df[df["fold"].isin(TEST_FOLDS)],
    }


def check_integrity(parts: dict, feats: list) -> dict:
    """Raise if parts share a group or an identical feature vector. Returns the overlap counts."""
    g = {k: set(v["group"]) for k, v in parts.items()}
    if g["train"] & g["val"] or g["train"] & g["test"] or g["val"] & g["test"]:
        raise AssertionError("a group appears in more than one part")
    h = {k: set(pd.util.hash_pandas_object(v[feats], index=False)) for k, v in parts.items()}
    overlap = {
        "train&val": len(h["train"] & h["val"]),
        "train&test": len(h["train"] & h["test"]),
        "val&test": len(h["val"] & h["test"]),
    }
    if sum(overlap.values()):
        raise AssertionError(f"identical feature vectors across parts: {overlap}")
    return overlap
