"""Map only administrative metadata from the team's fixed synthetic demo.

No observation values, predicted labels, probabilities, reference labels or
existing model descriptions are copied into model prompts.
"""

import json
import re
from pathlib import Path

from .review_notes import ReviewExample, score_note


STATUS_MAP = {"Nowy": "queued", "Do weryfikacji": "review requested", "Sprawdzony": "completed"}


def prepare_demo_examples(path: Path) -> list[tuple[str, ReviewExample]]:
    rows = []
    seen = set()
    with path.open(encoding="utf-8-sig") as stream:
        for line in stream:
            if not line.strip():
                continue
            record = json.loads(line)
            identifier = record.get("id")
            if not isinstance(identifier, str) or not re.fullmatch(r"DEMO-\d{3}", identifier) or identifier in seen:
                raise ValueError("Expected a unique synthetic DEMO identifier")
            status = record.get("status")
            if status not in STATUS_MAP:
                raise ValueError("Unknown synthetic review status")
            # Presence only. Contents are intentionally not copied to the prompt.
            observations = record.get("observations")
            material = "attached" if isinstance(observations, dict) and observations else "not provided"
            seen.add(identifier)
            rows.append((identifier, ReviewExample("unverified", material, STATUS_MAP[status])))
    if not rows:
        raise ValueError("Empty synthetic demo")
    return rows


def validated_demo_note(identifier: str, example: ReviewExample, generated: str) -> dict:
    """Display only grounded, exactly formatted content; explicitly mark fallback."""
    accepted = score_note(generated, example)["exact"]
    return {"id": identifier, "origin": "synthetic", "human_review_required": True,
            "source": example.source, "material": example.material, "review": example.review,
            "note": "\n".join(generated.strip().splitlines()) if accepted else example.answer,
            "generation_status": "lora" if accepted else "template_fallback"}
