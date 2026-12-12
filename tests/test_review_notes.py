import pytest

from socalert.review_notes import CONCLUSION, ReviewExample, examples, score_grounding, score_note


def test_synthetic_splits_are_deterministic_and_disjoint():
    split = examples()
    assert split == examples()
    assert {name: len(rows) for name, rows in split.items()} == {"train": 36, "val": 6, "test": 6}
    combined = split["train"] + split["val"] + split["test"]
    assert len(set(combined)) == 48


def test_note_copies_all_fields_and_requires_human_confirmation():
    ex = ReviewExample("unverified", "pending", "queued")
    assert ex.prompt == "Source documentation: unverified\nSupporting material: pending\nAnalyst review: queued"
    assert ex.answer.endswith(f"Conclusion: {CONCLUSION}")
    assert all(score_note(ex.answer, ex).values())


def test_unfounded_or_extra_text_fails_strict_evaluation():
    ex = ReviewExample("missing", "not provided", "started")
    checks = score_note(ex.answer.replace("Source: missing", "Source: documented"), ex)
    assert not checks["exact"] and not checks["source"]
    assert checks["human_confirmation"]
    checks = score_note(ex.answer + "\nExtra conclusion.", ex)
    assert not checks["exact"] and not checks["human_confirmation"]
    assert not any(score_note("", ex).values())


def test_task_accepts_only_declared_administrative_statuses():
    with pytest.raises(ValueError, match="Invalid administrative status"):
        ReviewExample("arbitrary data", "attached", "queued")


def test_grounding_distinguishes_format_from_actual_field_values():
    ex = ReviewExample("documented", "attached", "started")
    variant = ex.answer.replace("Source:", "Source documentation:")
    assert not score_note(variant, ex)["exact"]
    assert score_grounding(variant, ex)["fully_grounded"]
    altered = ex.answer.replace("Source: documented", "Source: missing")
    assert not score_grounding(altered, ex)["source_value"]
    assert not score_grounding(altered, ex)["fully_grounded"]


def test_grounding_rejects_unexpected_duplicate_or_missing_fields():
    ex = ReviewExample("missing", "pending", "queued")
    assert not score_grounding(ex.answer + "\nExtra: something", ex)["fully_grounded"]
    assert not score_grounding(ex.answer + "\nSource: missing", ex)["fully_grounded"]
    assert not score_grounding(ex.answer.split("\nConclusion:")[0], ex)["fully_grounded"]
