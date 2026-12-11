"""Synthetic CIC-like frames: same column names as the real data, tiny and fast."""
import numpy as np
import pandas as pd

from socalert.cards import CARD_COLUMNS
from socalert.config import CLASSES, LABEL_COL

EXTRA_FEATS = ["Flow IAT Mean", "Fwd IAT Min", "Bwd IAT Max", "Idle Min"]
FEATS = CARD_COLUMNS + EXTRA_FEATS


def make_flows(n_blocks=40, rows_per_block=25, seed=0, noise_labels=False) -> pd.DataFrame:
    """n_blocks groups of consecutive rows in one fake day file.

    Whole blocks are one class (like attacks in capture order) so grouped folds can
    be class-stratified. Feature values are separable by class unless noise_labels.
    """
    rng = np.random.RandomState(seed)
    block_class = rng.choice(CLASSES, size=n_blocks, p=[0.6, 0.3, 0.1])
    block_class[:3] = CLASSES  # every class present
    labels = np.repeat(block_class, rows_per_block)
    n = len(labels)
    cls_idx = np.array([CLASSES.index(c) for c in labels])
    X = rng.normal(size=(n, len(FEATS))) + cls_idx[:, None] * 3.0
    df = pd.DataFrame(X, columns=FEATS)
    for c in CARD_COLUMNS:
        df[c] = df[c].abs().round(3) * 10
    df[LABEL_COL] = rng.permutation(labels) if noise_labels else labels
    df["src_file"] = "Fake-Day"
    df["row_id"] = np.arange(n)
    return df


