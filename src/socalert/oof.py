"""Out-of-fold IDS predictions for the training split.

Why: the Llama head is trained on alerts whose IDS output must come from a model
that never saw that flow. An IDS fitted on all of `train` is near-perfect on its
own training rows, so its train alerts would contain almost no false alarms and
would look nothing like val/test alerts.

Folds are class-stratified and grouped by `group` (same blocks as the main split),
so near-identical neighbouring flows are never on both sides. Every fold fits a
fresh `IDSModel` (imputer medians, feature selection and trees) on the other folds only.
"""
from typing import Callable

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

from .config import LABEL_COL
from .ids import IDSModel, predict_frame


def make_folds(df: pd.DataFrame, n_folds: int, seed: int) -> np.ndarray:
    """Fold id per row (same order as df). Whole groups stay in one fold."""
    sgkf = StratifiedGroupKFold(n_splits=n_folds, shuffle=True, random_state=seed)
    fold = np.full(len(df), -1, dtype=np.int8)
    for k, (_, idx) in enumerate(sgkf.split(df, df[LABEL_COL], df["group"])):
        fold[idx] = k
    if (fold < 0).any():
        raise AssertionError("some rows were not assigned to a fold")
    return fold


def oof_predict(
    df: pd.DataFrame,
    feats: list,
    n_folds: int,
    seed: int,
    model_factory: Callable[[], IDSModel],
    log: Callable[[str], None] = lambda s: None,
):
    """Return (pred frame for every row of df, fold Series indexed by uid, per-fold info).

    The model for fold k is fitted on rows of the other folds only, then scores fold k.
    """
    fold = make_folds(df, n_folds, seed)
    parts, info = [], []
    for k in range(n_folds):
        held = fold == k
        fit_df, held_df = df[~held], df[held]
        if set(fit_df["group"]) & set(held_df["group"]):
            raise AssertionError(f"fold {k}: group appears on both sides")
        model = model_factory().fit(fit_df, feats)
        parts.append(predict_frame(model, held_df))
        info.append(
            {
                "fold": k,
                "fit_rows": int(len(fit_df)),
                "held_rows": int(len(held_df)),
                "fit_groups": int(fit_df["group"].nunique()),
                "held_groups": int(held_df["group"].nunique()),
                "selected_features": list(model.selected_),
            }
        )
        log(f"fold {k}: fit {len(fit_df):,} rows, scored {len(held_df):,}")
    pred = pd.concat(parts, ignore_index=True)
    if pred["uid"].duplicated().any() or len(pred) != len(df):
        raise AssertionError("OOF predictions are not exactly one per row")
    return pred, pd.Series(fold, index=df["uid"].to_numpy(), name="oof_fold"), info
