"""Read-only integration contract for the synthetic review-note demonstration."""

from .review_notes import ReviewExample, score_grounding, score_note


SCOPE = "synthetic administrative note formatting and grounding only"


def make_demo_payload(report: dict) -> dict:
    if report.get("scope") != SCOPE:
        raise ValueError("Only the synthetic review-note benchmark is supported")
    records = report["synthetic_inputs"]
    base_results = {r["id"]: r for r in report["baseline"]["results"]}
    adapter_results = {r["id"]: r for r in report["adapter"]["results"]}
    ids = {r["id"] for r in records}
    if not ids or len(ids) != len(records) or ids != base_results.keys() or ids != adapter_results.keys():
        raise ValueError("Inconsistent synthetic case IDs")
    if report["cases"] != len(records):
        raise ValueError("Inconsistent synthetic case count")

    cases = []
    for i, raw in enumerate(records, start=1):
        if raw["id"] != f"SYN-{i:03d}":
            raise ValueError("Unexpected synthetic ID")
        example = ReviewExample(raw["source"], raw["material"], raw["review"])
        if raw["expected_note"] != example.answer:
            raise ValueError("Expected note does not match administrative fields")
        variants = {}
        for name, collection in (("baseline", base_results), ("adapter", adapter_results)):
            note = collection[raw["id"]]["note"]
            if not isinstance(note, str):
                raise ValueError("Invalid generated note")
            variants[name] = {"note": note, "strict": score_note(note, example),
                              "grounding": score_grounding(note, example)}
        cases.append({"id": raw["id"], "origin": "synthetic", "human_review_required": True,
                      "source": example.source, "material": example.material, "review": example.review,
                      "expected_note": example.answer, "variants": variants})

    summaries = {}
    for name in ("baseline", "adapter"):
        summaries[name] = {
            "exact": sum(case["variants"][name]["strict"]["exact"] for case in cases),
            "grounded": sum(case["variants"][name]["grounding"]["fully_grounded"] for case in cases),
            "median_ms": report[name]["latency"]["median_ms"],
            "p95_ms": report[name]["latency"]["p95_ms"],
            "generation_peak_gib": report[name]["peak_allocated_generation_gib"],
        }
    return {"schema_version": 1, "scope": SCOPE, "device": report["device"],
            "case_count": len(cases), "repeats_per_case": report["repeats_per_case"],
            "metrics": summaries, "cases": cases, "limitations": report["limitations"]}
