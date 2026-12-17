import json
from types import SimpleNamespace

import pytest

from demo.demo_review_notes import load_demo_review_notes
from socalert.demo_notes import prepare_demo_examples, validated_demo_note
from socalert.review_notes import examples


def write_rows(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def test_demo_prompt_uses_only_administrative_status(tmp_path):
    path = tmp_path / "demo.jsonl"
    record = {"id": "DEMO-001", "status": "Sprawdzony", "observations": {"any": "excluded-value"},
              "reference": {"label": "excluded-label"}, "description": "excluded-description"}
    write_rows(path, [record])
    identifier, ex = prepare_demo_examples(path)[0]
    assert identifier == "DEMO-001"
    assert ex.review == "completed"
    assert ex.source == "unverified"
    assert ex.material == "attached"
    assert "excluded" not in ex.prompt and identifier not in ex.prompt
    # Inference vocabulary extensions must not alter the previous experiment.
    assert [len(v) for v in examples().values()] == [36, 6, 6]


def test_reject_non_demo_id_and_duplicate(tmp_path):
    path = tmp_path / "demo.jsonl"
    write_rows(path, [{"id": "other-1", "status": "Nowy"}])
    with pytest.raises(ValueError, match="synthetic DEMO"):
        prepare_demo_examples(path)
    record = {"id": "DEMO-001", "status": "Nowy"}
    write_rows(path, [record, record])
    with pytest.raises(ValueError, match="unique"):
        prepare_demo_examples(path)


def test_fallback_is_explicit_and_loader_rejects_mismatched_note(tmp_path):
    fixture = tmp_path / "demo.jsonl"
    write_rows(fixture, [{"id": "DEMO-001", "status": "Nowy", "observations": {"field": "value"}}])
    identifier, ex = prepare_demo_examples(fixture)[0]
    accepted = validated_demo_note(identifier, ex, ex.answer)
    fallback = validated_demo_note(identifier, ex, "Unvalidated output")
    assert accepted["generation_status"] == "lora"
    assert fallback["generation_status"] == "template_fallback"
    assert fallback["note"] == ex.answer
    assert fallback["human_review_required"] is True
    assert "llm_pred" not in accepted
    notes = tmp_path / "notes.jsonl"
    alert = SimpleNamespace(id=identifier, status="Nowy", observations={"field": "value"})
    write_rows(notes, [fallback])
    assert load_demo_review_notes(notes, [alert])[identifier] == fallback
    write_rows(notes, [{**accepted, "note": "Incorrect note"}])
    with pytest.raises(ValueError, match="Niezgodna notatka"):
        load_demo_review_notes(notes, [alert])
