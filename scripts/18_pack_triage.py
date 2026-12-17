"""Package the verified LoRA winner and its preprocessing contract, without base weights or datasets."""

import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from socalert.config import MODELS_DIR
from socalert.triage_search import FULL_VERSION


FILES = (
    "adapter_model.safetensors", "adapter_config.json", "triage_report.json", "tokenizer.json",
    "tokenizer_config.json", "special_tokens_map.json", "chat_template.jinja",
)


def pack(selection_path, output):
    selection = json.loads(selection_path.read_text(encoding="utf-8"))
    rank = selection["selected_rank"]
    source = selection_path.parent / f"r{rank}"
    data = {name: (source / name).read_bytes() for name in FILES}
    report = json.loads(data["triage_report.json"])
    config = json.loads(data["adapter_config.json"])
    digest = hashlib.sha256(data["adapter_model.safetensors"]).hexdigest()
    if (report not in selection["runs"] or report["rank"] != rank or config["r"] != rank
            or report["adapter_sha256"] != digest or report["prompt_version"] != FULL_VERSION
            or "reload_max_abs_diff" not in selection or report["threshold"] != selection["selected"]["threshold"]):
        raise ValueError("Selected adapter does not match the verified validation run")
    # PEFT records the absolute path of the training machine.
    config["base_model_name_or_path"] = "llm"
    data["adapter_config.json"] = (json.dumps(config, indent=2) + "\n").encode()
    data["README.md"] = f"""# Llama 3.2 1B Instruct + LoRA • SOC

Built with Llama. Adapter klasyfikacji alertów CIC-IDS2017 dla projektu soc-alert-triage.
Ranga {rank}, epoka {report['selected_epoch']}, próg BENIGN {report['threshold']}.
Wersja wejścia `{FULL_VERSION}`. Wymagany osobny plik `llm/{report['checkpoint']}`.
Wagi adaptera mają SHA-256 `{digest}`.

Rozpakuj archiwum w katalogu głównym projektu. Użyj funkcji
`load_model(MODELS_DIR / "lora_triage_selected")` oraz `predict` z
`socalert.triage_llm`. Funkcja stosuje właściwy format i próg z raportu.
Szczegóły instalacji i wersje zależności opisuje README projektu.
Wyniki są przeznaczone do weryfikacji przez analityka.
""".encode("utf-8")
    with ZipFile(output, "x", compression=ZIP_DEFLATED) as archive:
        for name, payload in data.items():
            archive.writestr(f"models/lora_triage_selected/{name}", payload)
    with ZipFile(output) as archive:
        if archive.testzip() is not None:
            raise RuntimeError("Archive verification failed")
    print(output, hashlib.sha256(output.read_bytes()).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selection", type=Path, default=MODELS_DIR / "triage_search" / "selection.json")
    parser.add_argument("--output", type=Path, default=MODELS_DIR / "lora_triage_selected.zip")
    args = parser.parse_args()
    pack(args.selection, args.output)


if __name__ == "__main__":
    main()
