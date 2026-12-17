import json

import pytest

from socalert.triage import demo_prediction, format_alert, load_split, rejection_counts, sample


def alert(i, true="DoS Hulk", pred="DoS Hulk", score=0.98):
    return {
        "id": f"train-{i}", "reference": {"label": true},
        "ids_pred": pred, "ids_proba": {pred: score},
        "observations": {
            "Destination port": "80", "Flow duration (microseconds)": "800",
            "Forward packets": "2", "Backward packets": "0",
            "Forward bytes": "0", "Backward bytes": "0",
            "Initial TCP window forward (bytes)": "256", "Initial TCP window backward (bytes)": "-1",
        },
        "meta": {"group": "g1", "split": "train", "ids_source": "out_of_fold"},
    }


def test_model_input_independent_of_reference_and_metadata():
    row = alert(1)
    prompt = format_alert(row)
    row.update(id="other", card="BENIGN", meta={}, reference={"label": "BENIGN"})
    assert prompt == format_alert(row)
    assert "BENIGN" not in prompt
    assert "800" in prompt
    del row["reference"]
    assert format_alert(row) == prompt
    assert demo_prediction(row, "DoS Hulk")["llm_pred"] == "DoS Hulk"


@pytest.mark.parametrize("error", ["repeat", "split", "ids_source"])
def test_training_rejects_bad_provenance(tmp_path, error):
    row = alert(1)
    if error != "repeat":
        row["meta"][error] = "test" if error == "split" else "fit_on_train"
    (tmp_path / "alerts_train.jsonl").write_text((json.dumps(row) + "\n") * (2 if error == "repeat" else 1))
    with pytest.raises(ValueError):
        load_split("train", tmp_path)


def test_sample_retains_rare_and_difficult_alerts():
    rows = [alert(i) for i in range(10)]
    rows.extend([alert(10, "BENIGN"), alert(11, score=0.75), alert(12, "FTP-Patator", "FTP-Patator")])
    selected = sample(rows, 1)
    assert selected == sample(rows, 1)
    assert len(selected) == 4
    assert all(r in selected for r in rows[-3:])


def test_rejections_count_real_attacks_separately():
    rows = [alert(0, "BENIGN"), alert(1), alert(2, "FTP-Patator", "FTP-Patator")]
    counts = rejection_counts(rows, ["BENIGN", "FTP-Patator", "BENIGN"])
    assert counts["overall"] == {
        "false_alarms_rejected": 1, "false_alarms_total": 1,
        "attack_alerts_rejected": 1, "attack_alerts_total": 2,
    }
    assert counts["by_ids_pred"]["FTP-Patator"]["attack_alerts_rejected"] == 1
    assert counts["by_ids_pred"]["DoS Hulk"]["attack_alerts_rejected"] == 0
    with pytest.raises(ValueError):
        rejection_counts(rows, ["BENIGN"])
