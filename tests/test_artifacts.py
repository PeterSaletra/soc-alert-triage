"""Audit of the real pipeline outputs. Skipped when data/ has not been generated."""
import pytest

from socalert.config import MODELS_DIR, PROCESSED_DIR, REPORTS_DIR

NEEDED = [
    PROCESSED_DIR / "train.parquet",
    PROCESSED_DIR / "alerts_train.jsonl",
    PROCESSED_DIR / "alerts_train_full.jsonl",
    PROCESSED_DIR / "alerts_test.jsonl",
    MODELS_DIR / "ids_rf.joblib",
    REPORTS_DIR / "05_oof_report.json",
]


@pytest.mark.skipif(not all(p.exists() for p in NEEDED), reason="run scripts/01..05 first")
def test_all_artifact_checks_pass():
    from socalert.verify import run_checks

    checks, _ = run_checks(PROCESSED_DIR, REPORTS_DIR, MODELS_DIR)
    failed = [c for c in checks if not c["ok"]]
    assert not failed, "\n".join(f"{c['name']}: {c['detail']}" for c in failed)
