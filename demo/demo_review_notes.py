"""Load validated LoRA review notes for the synthetic team demo only.

This module is independent of torch and the training package so the team can
display the saved notes on the existing CPU-only Streamlit setup.
"""

import json


STATUS_MAP = {"Nowy": "queued", "Do weryfikacji": "review requested", "Sprawdzony": "completed"}


def load_demo_review_notes(path, alerts):
    expected = {alert.id: (STATUS_MAP[alert.status], "attached" if alert.observations else "not provided")
                for alert in alerts}
    notes = {}
    with path.open(encoding="utf-8-sig") as stream:
        for line in stream:
            if not line.strip():
                continue
            row = json.loads(line)
            if not isinstance(row, dict):
                raise ValueError("Oczekiwano obiektu notatki")
            identifier = row.get("id")
            if not isinstance(identifier, str) or identifier not in expected or identifier in notes:
                raise ValueError("Nieznany lub powtórzony identyfikator notatki")
            review, material = expected[identifier]
            expected_note = f"Source: unverified\nMaterial: {material}\nReview: {review}\nConclusion: Human confirmation required."
            if (row.get("origin") != "synthetic" or row.get("human_review_required") is not True
                    or row.get("source") != "unverified" or row.get("material") != material
                    or row.get("review") != review or row.get("note") != expected_note
                    or row.get("generation_status") not in ("lora", "template_fallback")):
                raise ValueError(f"Niezgodna notatka administracyjna dla {identifier}")
            notes[identifier] = row
    if notes.keys() != expected.keys():
        raise ValueError("Eksport notatek nie odpowiada wszystkim przypadkom syntetycznym")
    return notes
