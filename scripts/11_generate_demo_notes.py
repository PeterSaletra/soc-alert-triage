"""Generate validated administrative notes for the fixed team demo using LoRA.

No incident labels, traffic values, IDS scores, or reference answers are model
inputs. The exported notes supplement (never change) simulated decisions.
"""

import argparse
import json
import time
from pathlib import Path

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

from socalert.config import MODELS_DIR, REPORTS_DIR, ROOT
from socalert.demo_notes import prepare_demo_examples, validated_demo_note
from socalert.llm_format import SPECIAL, prompt_ids, verify_tokenizer
from socalert.review_notes import SYSTEM


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "demo" / "llm_review_notes.jsonl")
    parser.add_argument("--report", type=Path, default=REPORTS_DIR / "11_demo_notes_report.json")
    args = parser.parse_args()
    if args.output.exists() or args.report.exists() or args.output.resolve() == args.report.resolve():
        parser.error("Output/report must be distinct new files")
    fixture = ROOT / "demo" / "alerts_demo.jsonl"
    cases = prepare_demo_examples(fixture)
    checkpoint = ROOT / "llm" / "Llama-3.2-1B-Instruct-f16.gguf"
    adapter = MODELS_DIR / "lora_review_notes"
    if not torch.cuda.is_available() or not checkpoint.is_file() or not (adapter / "adapter_model.safetensors").is_file():
        raise SystemExit("Local checkpoint, review-note adapter and PyTorch GPU required.")
    names = [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())]
    i = next((i for i, name in enumerate(names) if "9070 XT" in name), 0)
    device = torch.device(f"cuda:{i}")
    eot = SPECIAL["<|eot_id|>"]
    start = time.perf_counter()
    tokenizer = AutoTokenizer.from_pretrained(str(adapter), local_files_only=True)
    verify_tokenizer(tokenizer)
    assert tokenizer.eos_token_id == tokenizer.pad_token_id == eot
    print(f"Loading local adapter and checkpoint on {names[i]}...", flush=True)
    base = AutoModelForCausalLM.from_pretrained(str(checkpoint.parent), gguf_file=checkpoint.name,
                                                dtype=torch.float16, local_files_only=True).to(device)
    base.config.pad_token_id = eot
    base.generation_config.eos_token_id = eot
    base.generation_config.pad_token_id = eot
    model = PeftModel.from_pretrained(base, adapter, is_trainable=False).eval()
    load_seconds = time.perf_counter() - start

    rows, timings = [], []
    for identifier, example in cases:
        ids = torch.tensor([prompt_ids(tokenizer, SYSTEM, example.prompt)], device=device)
        torch.cuda.synchronize(device)
        at = time.perf_counter()
        with torch.inference_mode():
            result = model.generate(input_ids=ids, attention_mask=torch.ones_like(ids),
                                    do_sample=False, max_new_tokens=60, use_cache=True,
                                    eos_token_id=eot, pad_token_id=eot)
        torch.cuda.synchronize(device)
        timings.append(time.perf_counter() - at)
        tokens = result[0, ids.shape[1]:].tolist()
        stopped = eot in tokens
        content = tokens[:tokens.index(eot)] if stopped else tokens
        generated = tokenizer.decode(content, skip_special_tokens=False).strip() if stopped else ""
        note = validated_demo_note(identifier, example, generated)
        rows.append(note)
        print(f"{identifier}: {note['generation_status']}", flush=True)

    report = {"scope": "administrative notes for the fixed synthetic team demo",
              "device": names[i], "records": len(rows), "unique_status_combinations": len(set(ex for _, ex in cases)),
              "accepted_lora": sum(r["generation_status"] == "lora" for r in rows),
              "template_fallback": sum(r["generation_status"] == "template_fallback" for r in rows),
              "load_seconds": load_seconds, "generation_seconds": sum(timings),
              "classification_performed": False, "human_review_required": True,
              "limitation": "Administrative fields only; not a prediction, security verdict or priority."}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        for note in rows:
            stream.write(json.dumps(note, ensure_ascii=False) + "\n")
    with args.report.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps(report, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
