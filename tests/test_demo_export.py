import pytest

from socalert.demo_export import SCOPE, make_demo_payload
from socalert.review_notes import ReviewExample


def sample_report():
    ex = ReviewExample("missing", "pending", "queued")
    result = {"id": "SYN-001", "note": ex.answer}
    return {"scope": SCOPE, "device": "test GPU", "cases": 1, "repeats_per_case": 3,
            "synthetic_inputs": [{"id": "SYN-001", "source": ex.source, "material": ex.material,
                                  "review": ex.review, "expected_note": ex.answer}],
            "baseline": {"results": [dict(result)], "latency": {"median_ms": 400, "p95_ms": 450},
                         "peak_allocated_generation_gib": 2.4},
            "adapter": {"results": [dict(result)], "latency": {"median_ms": 500, "p95_ms": 550},
                        "peak_allocated_generation_gib": 2.5}, "limitations": []}


def test_export_has_synthetic_provenance_and_human_review():
    payload = make_demo_payload(sample_report())
    item = payload["cases"][0]
    assert item["origin"] == "synthetic"
    assert item["human_review_required"] is True
    assert payload["schema_version"] == 1
    assert payload["metrics"]["adapter"]["exact"] == 1
    assert payload["metrics"]["adapter"]["grounded"] == 1
    assert "incident_verdict" not in item


def test_export_rejects_non_synthetic_scope_and_bad_identifiers():
    report = sample_report()
    report["scope"] = "something else"
    with pytest.raises(ValueError, match="Only the synthetic"):
        make_demo_payload(report)
    report = sample_report()
    report["baseline"]["results"][0]["id"] = "OTHER"
    with pytest.raises(ValueError, match="IDs"):
        make_demo_payload(report)


def test_export_recomputes_quality_from_text_and_checks_reference():
    report = sample_report()
    report["baseline"]["results"][0]["note"] = "Invalid note"
    payload = make_demo_payload(report)
    assert payload["metrics"]["baseline"]["exact"] == 0
    assert payload["metrics"]["baseline"]["grounded"] == 0
    report["synthetic_inputs"][0]["expected_note"] = "Wrong reference"
    with pytest.raises(ValueError, match="Expected note"):
        make_demo_payload(report)
