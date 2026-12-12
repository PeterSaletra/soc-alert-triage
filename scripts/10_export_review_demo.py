"""Export a single-file offline demo from the synthetic note benchmark."""

import argparse
import json
from pathlib import Path

from socalert.config import REPORTS_DIR, ROOT
from socalert.demo_export import make_demo_payload


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=REPORTS_DIR / "09_review_notes_benchmark.json")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "demo" / "review_notes")
    args = parser.parse_args()
    export = make_demo_payload(json.loads(args.report.read_text(encoding="utf-8")))
    template = (ROOT / "demo" / "review_notes_template.html").read_text(encoding="utf-8")
    if template.count("__REVIEW_PAYLOAD__") != 1:
        raise ValueError("Missing or repeated HTML payload marker")
    payload = json.dumps(export, ensure_ascii=False, indent=2)
    html = template.replace("__REVIEW_PAYLOAD__", payload.replace("<", "\\u003c"))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    targets = (args.output_dir / "review_notes.json", args.output_dir / "index.html")
    if any(p.exists() for p in targets):
        parser.error("Export already exists; choose a fresh --output-dir")
    targets[0].write_text(payload + "\n", encoding="utf-8")
    targets[1].write_text(html, encoding="utf-8")
    print(f"Open {targets[1]} in a browser (no server or GPU needed).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
