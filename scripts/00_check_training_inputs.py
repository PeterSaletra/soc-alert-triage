"""Read-only check of local artifacts needed for the next project stage.

Reports missing artifacts and malformed card records. It does not prepare
training examples, run a model, change any files or certify dataset quality.
"""

import json
from pathlib import Path

from socalert.config import PROCESSED_DIR, ROOT


MODEL_PATH = ROOT / "llm" / "Llama-3.2-1B-Instruct-f16.gguf"
MODEL_SIZE = 2479595360


def inspect_cards(path: Path) -> tuple[int, int]:
    rows, malformed = 0, 0
    ids = set()
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            if not line.strip():
                continue
            rows += 1
            try:
                record = json.loads(line)
                if not isinstance(record, dict):
                    raise ValueError("Expected JSON object")
                identifier = record.get("id")
                card = record.get("card")
                reference = record.get("reference")
                if not isinstance(identifier, str) or not identifier or identifier in ids:
                    raise ValueError("Missing or duplicate identifier")
                if not isinstance(card, str) or not card.strip():
                    raise ValueError("Missing card text")
                if not isinstance(reference, dict) or not isinstance(reference.get("label"), str) or not reference["label"].strip():
                    raise ValueError("Missing separate reference label")
                ids.add(identifier)
            except (ValueError, TypeError):
                malformed += 1
    return rows, malformed


def main() -> int:
    model_ok = MODEL_PATH.is_file() and MODEL_PATH.stat().st_size == MODEL_SIZE
    print(f"Base model (expected size): {'OK' if model_ok else 'MISSING/WRONG SIZE'}")
    all_ok = model_ok
    for split in ("train", "val", "test"):
        path = PROCESSED_DIR / f"alerts_{split}.jsonl"
        if not path.is_file():
            print(f"{path.name}: MISSING")
            all_ok = False
            continue
        rows, malformed = inspect_cards(path)
        print(f"{path.name}: {rows:,} records; {malformed:,} malformed or duplicate records")
        all_ok &= rows > 0 and malformed == 0

    print("Artifacts structurally valid." if all_ok else "Artifacts not ready.")
    print("This is a structural check only; it does not validate isolation, labels, or model training.")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
