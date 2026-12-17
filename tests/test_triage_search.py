from copy import deepcopy

import numpy as np
import pytest

from socalert.cards import CARD_FIELDS
from socalert.triage_search import choose_threshold, full_alert, index_prompts


def example(score=0.65):
    return {
        "ids_pred": "DoS Hulk", "ids_proba": {"DoS Hulk": score},
        "observations": {name: str(i + 1) for i, (_, name, _) in enumerate(CARD_FIELDS)},
    }


def test_full_prompt_uses_all_observations_and_no_metadata():
    original = example()
    text = full_alert(original)
    for _, name, _ in CARD_FIELDS:
        changed = deepcopy(original)
        changed["observations"][name] = "999"
        assert full_alert(changed) != text
    assert full_alert(dict(original, reference={"label": "BENIGN"}, id="private", meta={})) == text


def test_quantization_uses_unrounded_confidence_and_preserves_order():
    rows = [example(0.9), example(0.8999), example(0.9), example(0.8999)]
    for r, us in zip(rows, ["128", "128", "255", "255"]):
        r["observations"]["Flow duration (microseconds)"] = us
        r["observations"]["Flow bytes per second"] = "n/a"
        r["observations"]["Initial TCP window backward (bytes)"] = "-1"
    texts, mapping = index_prompts(rows)
    assert mapping == [0, 1, 0, 2]
    assert all("n/a" in t and "reverse -1" in t for t in texts)
    assert [texts[i] for i in mapping] == list(map(full_alert, rows))


def test_threshold_counts_each_alert_and_prefers_fewer_missed_attacks():
    # F1 = 2/3 both for 1 correct out of 1 and for 2 correct out of 4.
    scores = np.array([[.9, .1, 0], [.5, .5, 0], [.5, .5, 0], [.5, .5, 0]])
    result = choose_threshold(scores, [0, 0, 1, 2], thresholds=(.5, .9))
    assert result["threshold"] == .9
    assert result["false_alarms_rejected"] == 1
    assert result["attack_alerts_rejected"] == 0
    assert result["benign_f1"] == pytest.approx(2 / 3)
    with pytest.raises(ValueError):
        choose_threshold(scores, [1] * 4)
    scores[0, 1] = np.nan
    with pytest.raises(ValueError):
        choose_threshold(scores, [0, 0, 1, 2])
