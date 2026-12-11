"""Step 6: audit the artifacts of steps 1-5 (report vs data consistency, leakage, card format).

Fails (exit 1) if any check fails. Writes reports/06_verification.json + .md.

Run:  .venv/bin/python -I scripts/06_verify.py
"""
import json
import sys

from socalert.config import MODELS_DIR, PROCESSED_DIR, REPORTS_DIR
from socalert.verify import run_checks


def main() -> int:
    checks, info = run_checks(PROCESSED_DIR, REPORTS_DIR, MODELS_DIR)
    n_ok = sum(c["ok"] for c in checks)
    (REPORTS_DIR / "06_verification.json").write_text(
        json.dumps({"passed": n_ok, "total": len(checks), "checks": checks, "info": info}, indent=2),
        encoding="utf-8",
    )
    lines = [
        "# Verification of data, reports and alert cards (step 6)",
        "",
        f"**{n_ok}/{len(checks)} checks passed.** Produced by `scripts/06_verify.py` from the files of steps 1-5.",
        "",
        "| | check | detail |",
        "|---|---|---|",
    ]
    for c in checks:
        detail = str(c["detail"]).replace("|", "/")[:120]
        lines.append(f"| {'ok' if c['ok'] else '**FAIL**'} | {c['name']} | {detail} |")
    ic = info["identical_card_text_shared"]
    lines += [
        "",
        "## Information (not pass/fail)",
        "",
        f"- Identical card text appearing in two parts (distinct texts shared): {ic}. "
        f"Of those shared between train and test, {info['shared_card_text_train_test_with_different_outcome']} have differing outcomes.",
        f"- {info['alerts_total_all_parts']:,} alerts in train(full)+val+test carry {info['distinct_card_texts_all_parts']:,} distinct card texts.",
    ]
    text = "\n".join(lines) + "\n"
    (REPORTS_DIR / "06_verification.md").write_text(text, encoding="utf-8")
    print(text)
    return 0 if n_ok == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
