import pandas as pd

from socalert.config import CLASSES, LABEL_COL
from socalert.ids import IDSModel, predict_frame
from socalert.oof import make_folds, oof_predict
from synth import make_flows

SMALL = dict(rf_params={"n_estimators": 20, "n_jobs": 1}, top_k=8)


def _train_frame(flows):
    df = flows.copy()
    df["uid"] = "Fake-Day:" + df["row_id"].astype(str)
    df["group"] = "Fake-Day:" + (df["row_id"] // 25).astype(str)
    return df


class SpyModel(IDSModel):
    fitted_on = []

    def fit(self, df, feats):
        SpyModel.fitted_on.append(set(df["uid"]))
        return super().fit(df, feats)


def test_make_folds_keeps_groups_whole_and_covers_all(flows):
    df = _train_frame(flows)
    fold = make_folds(df, 5, seed=3)
    assert set(fold) == set(range(5))
    assert pd.Series(fold).groupby(df["group"].to_numpy()).nunique().max() == 1


def test_each_row_scored_once_by_a_model_that_never_saw_it(flows, feats):
    df = _train_frame(flows)
    SpyModel.fitted_on = []
    pred, fold, info = oof_predict(df, feats, 5, seed=3, model_factory=lambda: SpyModel(**SMALL))
    assert len(pred) == len(df) and pred["uid"].is_unique and set(pred["uid"]) == set(df["uid"])
    assert len(SpyModel.fitted_on) == 5
    # the model that scored a row never had that row (nor any row of its group) in its fit set
    group_of = df.set_index("uid")["group"]
    for k, fit_uids in enumerate(SpyModel.fitted_on):
        held = [u for u in df["uid"] if fold[u] == k]
        assert not (set(held) & fit_uids)
        assert not ({group_of[u] for u in held} & {group_of[u] for u in fit_uids})
    assert sum(i["held_rows"] for i in info) == len(df)


def test_feature_selection_is_refitted_per_fold(flows, feats):
    df = _train_frame(flows)
    _, _, info = oof_predict(df, feats, 5, seed=3, model_factory=lambda: IDSModel(**SMALL))
    assert all(len(i["selected_features"]) <= SMALL["top_k"] for i in info)
    assert all(i["fit_rows"] + i["held_rows"] == len(df) for i in info)


def test_oof_is_honest_where_in_sample_is_not(feats):
    """Random labels: no model can know them. A model scoring its own training rows still 'knows' them."""
    df = _train_frame(make_flows(n_blocks=60, noise_labels=True, seed=5))
    in_sample = predict_frame(IDSModel(**SMALL).fit(df, feats), df)
    acc_in = (in_sample["pred"] == in_sample[LABEL_COL]).mean()
    pred, _, _ = oof_predict(df, feats, 5, seed=3, model_factory=lambda: IDSModel(**SMALL))
    acc_oof = (pred["pred"] == pred[LABEL_COL]).mean()
    assert acc_in > 0.9
    assert acc_oof < 0.75


def test_oof_pred_columns_match_pred_frame(flows, feats):
    df = _train_frame(flows)
    pred, _, _ = oof_predict(df, feats, 5, seed=3, model_factory=lambda: IDSModel(**SMALL))
    full = predict_frame(IDSModel(**SMALL).fit(df, feats), df)
    assert list(pred.columns) == list(full.columns)
    assert set(pred["pred"]) <= set(CLASSES)
