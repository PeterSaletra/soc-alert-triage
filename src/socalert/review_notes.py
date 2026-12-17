"""Synthetic administrative review-note task, separate from IDS classification.

No real traffic, signatures, attack labels, detector scores or alert disposition
are used. The task is to faithfully restate supplied documentation status for
human review. It is intentionally not an incident verdict.
"""

from dataclasses import dataclass
from itertools import product
from random import Random

from .config import SEED


SYSTEM = (
    "Write a short SOC review note using only the supplied administrative fields. "
    "Copy each value exactly in the format Source, Material, Review, Conclusion, "
    "one field per line. The conclusion must be: Human confirmation required. "
    "Do not infer an incident verdict or recommend closing the alert."
)
SOURCES = ("documented", "unverified", "missing", "pending")
MATERIALS = ("attached", "pending", "not provided")
REVIEWS = ("queued", "started", "awaiting clarification", "handover pending")
# Additional administrative inputs for the fixed team-demo fixture. They were
# not part of the 48-combination training experiment.
DEMO_REVIEW_STATUSES = ("review requested", "completed")
CONCLUSION = "Human confirmation required."


@dataclass(frozen=True)
class ReviewExample:
    source: str
    material: str
    review: str

    def __post_init__(self):
        if (self.source not in SOURCES or self.material not in MATERIALS
                or self.review not in REVIEWS + DEMO_REVIEW_STATUSES):
            raise ValueError("Invalid administrative status")

    @property
    def prompt(self) -> str:
        return f"Source documentation: {self.source}\nSupporting material: {self.material}\nAnalyst review: {self.review}"

    @property
    def answer(self) -> str:
        return f"Source: {self.source}\nMaterial: {self.material}\nReview: {self.review}\nConclusion: {CONCLUSION}"


def examples(seed: int = SEED) -> dict[str, list[ReviewExample]]:
    """Reproducible disjoint combinations; none are taken from SOC datasets."""
    rows = [ReviewExample(*values) for values in product(SOURCES, MATERIALS, REVIEWS)]
    Random(seed).shuffle(rows)
    return {"train": rows[:36], "val": rows[36:42], "test": rows[42:]}


def score_note(text: str, reference: ReviewExample) -> dict[str, bool]:
    """Strict line comparison: extra explanations, omissions and guesses fail."""
    expected = reference.answer.splitlines()
    actual = text.strip().splitlines()
    return {"exact": actual == expected,
            "source": len(actual) > 0 and actual[0] == expected[0],
            "material": len(actual) > 1 and actual[1] == expected[1],
            "review": len(actual) > 2 and actual[2] == expected[2],
            "human_confirmation": len(actual) == 4 and actual[3] == expected[3]}


def score_grounding(text: str, reference: ReviewExample) -> dict[str, bool]:
    """Separate factual copying from strict formatting; recognize known aliases.

    Duplicate, missing and unexpected fields do not earn complete-grounding
    credit. A formatting variant such as 'Source documentation' can still
    contain the correct value.
    """
    aliases = {"Source": "source", "Source documentation": "source",
               "Material": "material", "Supporting material": "material",
               "Review": "review", "Analyst review": "review",
               "Conclusion": "conclusion"}
    parsed = {}
    valid = True
    for line in text.strip().splitlines():
        key, sep, value = line.partition(":")
        canonical = aliases.get(key.strip())
        if not sep or canonical is None or canonical in parsed:
            valid = False
            continue
        parsed[canonical] = value.strip()
    checks = {"source_value": parsed.get("source") == reference.source,
              "material_value": parsed.get("material") == reference.material,
              "review_value": parsed.get("review") == reference.review,
              "confirmation_value": parsed.get("conclusion") == CONCLUSION}
    checks["fully_grounded"] = valid and len(parsed) == 4 and all(checks.values())
    return checks
