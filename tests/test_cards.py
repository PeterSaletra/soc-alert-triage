import math
import re

import pytest

from socalert.cards import CARD_FIELDS, build_card, flow_observations
from socalert.config import CLASSES, LABEL_COL

PROBA = {"BENIGN": 0.1, "DoS Hulk": 0.85, "FTP-Patator": 0.05}


def test_card_has_fixed_layout(flows):
    card = build_card(flows.iloc[0], PROBA)
    lines = card.split("\n")
    assert len(lines) == 3 + len(CARD_FIELDS)
    assert lines[0] == "IDS prediction (model output, not confirmed): DoS Hulk"
    assert lines[1] == "IDS class scores: BENIGN 0.10, DoS Hulk 0.85, FTP-Patator 0.05"
    assert lines[2] == "Flow observations:"
    assert [re.match(r"- (.+?): ", l).group(1) for l in lines[3:]] == [lab for _, lab, _ in CARD_FIELDS]


def test_card_does_not_depend_on_reference_label(flows):
    row = flows.iloc[0].copy()
    cards = set()
    for lab in CLASSES:
        row[LABEL_COL] = lab
        cards.add(build_card(row, PROBA))
    assert len(cards) == 1


def test_card_text_has_no_reference_wording(flows):
    card = build_card(flows.iloc[0], PROBA)
    for word in ("Label", "label", "reference", "true_alert", "false_alarm", "src_file", "group", "uid"):
        assert word not in card


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -float("inf"), None])
def test_non_finite_values_print_na(flows, bad):
    row = flows.iloc[0].copy()
    row["Flow Bytes/s"] = bad
    obs = flow_observations(row)
    assert obs["Flow bytes per second"] == "n/a"
    assert "n/a" in build_card(row, PROBA)


def test_number_formats(flows):
    row = flows.iloc[0].copy()
    row["Destination Port"] = 80.0
    row["Flow Packets/s"] = 1234.5678
    obs = flow_observations(row)
    assert obs["Destination port"] == "80"
    assert obs["Flow packets per second"] == "1234.57"
    assert not any(math.isnan(float(v)) for v in obs.values() if v != "n/a")
