"""Benchmark a saved review-note adapter on fixed synthetic administrative cases.

No traffic data, real alerts, IDS scores or incident decisions are involved.
Repeated runs measure latency, not additional independent quality examples.
"""

import argparse
import json
import math
import statistics
import time
from pathlib import Path

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

from socalert.config import MODELS_DIR, REPORTS_DIR, ROOT
from socalert.llm_format import SPECIAL, prompt_ids, verify_tokenizer
from socalert.review_notes import SYSTEM, examples, score_grounding, score_note


def summarize_latency(seconds: list[float], tokens: list[int]) -> dict:
    ordered = sorted(seconds)
    return {"n_runs": len(seconds), "mean_ms": 1000 * statistics.mean(seconds),
            "median_ms": 1000 * statistics.median(seconds),
            "p95_ms": 1000 * ordered[math.ceil(0.95 * len(ordered)) - 1],
            "generated_tokens_per_second": sum(tokens) / sum(seconds)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adapter", type=Path, default=MODELS_DIR / "lora_review_notes")
    parser.add_argument("--output", type=Path, default=REPORTS_DIR / "09_review_notes_benchmark.json")
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    if not 1 <= args.repeats <= 10:
        parser.error("--repeats must be between 1 and 10")
    if args.output.exists():
        parser.error("Output already exists; choose a different file")
    checkpoint = ROOT / "llm" / "Llama-3.2-1B-Instruct-f16.gguf"
    if not checkpoint.is_file() or not (args.adapter / "adapter_model.safetensors").is_file():
        raise SystemExit("Missing local checkpoint or review-note adapter")
    if not torch.cuda.is_available():
        raise SystemExit("GPU required for a comparable latency benchmark")

    names = [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())]
    gpu = next((i for i, n in enumerate(names) if "9070 XT" in n), 0)
    device = torch.device(f"cuda:{gpu}")
    eot = SPECIAL["<|eot_id|>"]
    tokenizer = AutoTokenizer.from_pretrained(str(args.adapter), local_files_only=True)
    verify_tokenizer(tokenizer)
    assert tokenizer.eos_token_id == tokenizer.pad_token_id == eot
    cases = examples()["test"]
    inputs = [torch.tensor([prompt_ids(tokenizer, SYSTEM, case.prompt)], device=device) for case in cases]

    def generate(model, ids):
        torch.cuda.synchronize(device)
        start = time.perf_counter()
        with torch.inference_mode():
            output = model.generate(input_ids=ids, attention_mask=torch.ones_like(ids),
                                    do_sample=False, max_new_tokens=60, use_cache=True,
                                    eos_token_id=eot, pad_token_id=eot)
        torch.cuda.synchronize(device)
        elapsed = time.perf_counter() - start
        new_ids = output[0, ids.shape[1]:].tolist()
        terminated = eot in new_ids
        content = new_ids[:new_ids.index(eot)] if terminated else new_ids
        return tokenizer.decode(content, skip_special_tokens=False).strip(), len(new_ids), elapsed, terminated

    def measure(model, name):
        model.eval()
        # Warm up every shape, then time each fixed case equally for both variants.
        for ids in inputs:
            generate(model, ids)
        torch.cuda.synchronize(device)
        torch.cuda.empty_cache()
        before = torch.cuda.memory_allocated(device)
        torch.cuda.reset_peak_memory_stats(device)
        durations, token_counts, results = [], [], []
        for i, (case, ids) in enumerate(zip(cases, inputs)):
            outputs = []
            for _ in range(args.repeats):
                text, n_tokens, elapsed, stopped = generate(model, ids)
                durations.append(elapsed)
                token_counts.append(n_tokens)
                outputs.append((text, stopped))
            text, stopped = outputs[0]
            result = {"id": f"SYN-{i+1:03d}", "note": text,
                      "strict": score_note(text, case), "grounding": score_grounding(text, case),
                      "eot_reached": stopped, "deterministic_repeats": len(set(outputs)) == 1}
            results.append(result)
        counts = {k: sum(r["strict"][k] for r in results) for k in results[0]["strict"]}
        grounded = {k: sum(r["grounding"][k] for r in results) for k in results[0]["grounding"]}
        summary = {"cases": len(cases), "strict_counts": counts, "grounding_counts": grounded,
                   "eot_count": sum(r["eot_reached"] for r in results),
                   "deterministic_count": sum(r["deterministic_repeats"] for r in results),
                   "latency": summarize_latency(durations, token_counts),
                   "allocated_before_generation_gib": before / 1024**3,
                   "peak_allocated_generation_gib": torch.cuda.max_memory_allocated(device) / 1024**3,
                   "results": results}
        print(f"{name}: {counts['exact']}/{len(cases)} strict, {grounded['fully_grounded']}/{len(cases)} grounded, "
              f"{summary['latency']['median_ms']:.1f} ms median", flush=True)
        return summary

    print(f"Loading local model on {names[gpu]}...", flush=True)
    base = AutoModelForCausalLM.from_pretrained(str(checkpoint.parent), gguf_file=checkpoint.name,
                                                local_files_only=True, dtype=torch.float16).to(device)
    base.config.pad_token_id = eot
    base.generation_config.eos_token_id = eot
    base.generation_config.pad_token_id = eot
    baseline = measure(base, "Base")
    adapted = PeftModel.from_pretrained(base, args.adapter, is_trainable=False)
    adapter_result = measure(adapted, "LoRA")
    report = {"scope": "synthetic administrative note formatting and grounding only",
              "device": names[gpu], "dtype": "float16", "cases": len(cases), "repeats_per_case": args.repeats,
              "warmup_runs_per_variant": len(inputs), "max_new_tokens": 60,
              "input_token_min": min(x.shape[1] for x in inputs), "input_token_max": max(x.shape[1] for x in inputs),
              "baseline": baseline, "adapter": adapter_result,
              "synthetic_inputs": [{"id": f"SYN-{i+1:03d}", "source": case.source,
                                    "material": case.material, "review": case.review, "expected_note": case.answer}
                                   for i, case in enumerate(cases)],
              "limitations": ["Only six distinct held-out synthetic cases, not real SOC accuracy.",
                              "Repeated timing runs do not increase the quality sample size.",
                              "Strict formatting and correct field values are separate outcomes.",
                              "No incident verdicts are predicted; human confirmation is required."]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
        handle.write("\n")
    print(f"Report: {args.output}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
