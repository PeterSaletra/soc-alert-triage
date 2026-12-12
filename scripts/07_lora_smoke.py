"""Offline, full-checkpoint LoRA smoke test on neutral examples only.

Verifies chat masking, actual GPU optimizer steps, and adapter round-trip.
This is a runtime test, not a trained SOC model or a quality experiment.
"""

import argparse
import json
import math
import time
from pathlib import Path

import torch
from peft import LoraConfig, PeftModel, get_peft_model
from transformers import AutoModelForCausalLM, AutoTokenizer

from socalert.config import MODELS_DIR, ROOT, SEED
from socalert.llm_format import SPECIAL, collate, completion, prompt_ids, verify_tokenizer


SYSTEM = "Classify the item as a fruit or a vegetable. Reply with exactly one word."
EXAMPLES = [("Apple", "fruit"), ("Carrot", "vegetable"), ("Pear", "fruit"),
            ("Broccoli", "vegetable")]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, default=ROOT / "llm" / "Llama-3.2-1B-Instruct-f16.gguf")
    parser.add_argument("--output", type=Path, default=MODELS_DIR / "lora_smoke")
    parser.add_argument("--steps", type=int, default=4)
    args = parser.parse_args()
    if not 1 <= args.steps <= 20:
        parser.error("--steps must be between 1 and 20 for this smoke test")
    if args.output.exists():
        parser.error("Output already exists; choose another --output path")
    if not args.model.is_file():
        parser.error(f"Missing local GGUF: {args.model}")
    if not torch.cuda.is_available():
        raise SystemExit("This smoke test requires a PyTorch GPU.")

    torch.manual_seed(SEED)
    names = [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())]
    index = next((i for i, name in enumerate(names) if "9070 XT" in name), 0)
    device = torch.device(f"cuda:{index}")
    eot = SPECIAL["<|eot_id|>"]
    kwargs = {"gguf_file": args.model.name, "local_files_only": True}
    start = time.perf_counter()
    print(f"Loading tokenizer from local GGUF ({names[index]})...", flush=True)
    tokenizer = AutoTokenizer.from_pretrained(str(args.model.parent), **kwargs)
    verify_tokenizer(tokenizer)
    # The GGUF converter can report BOS as EOS; EOT must be explicit.
    tokenizer.eos_token = "<|eot_id|>"
    tokenizer.pad_token = "<|eot_id|>"
    assert tokenizer.eos_token_id == tokenizer.pad_token_id == eot
    rows = [completion(tokenizer, SYSTEM, user, target, 128) for user, target in EXAMPLES]
    for row, (user, answer) in zip(rows, EXAMPLES):
        assert row.input_ids[:row.prompt_length] == prompt_ids(tokenizer, SYSTEM, user)
        decoded = tokenizer.decode(row.input_ids[row.prompt_length:-1], skip_special_tokens=False)
        assert decoded == answer, (decoded, answer)
        assert row.labels[:row.prompt_length] == [-100] * row.prompt_length
        assert row.labels[-1] == eot
    print("Verified all completion masks and decoded targets.", flush=True)

    def load_base():
        base = AutoModelForCausalLM.from_pretrained(str(args.model.parent), dtype=torch.float16, **kwargs)
        base.config.use_cache = False
        base.config.pad_token_id = eot
        base.generation_config.eos_token_id = eot
        base.generation_config.pad_token_id = eot
        return base.to(device)

    print("Loading frozen base model...", flush=True)
    base = load_base()
    model = get_peft_model(base, LoraConfig(task_type="CAUSAL_LM", r=8, lora_alpha=16,
                                          lora_dropout=0.0, target_modules=["q_proj", "v_proj"]))
    adapter_params = [p for p in model.parameters() if p.requires_grad]
    assert adapter_params and all("lora_" in n for n, p in model.named_parameters() if p.requires_grad)
    before = [p.detach().cpu().clone() for p in adapter_params]
    optimizer = torch.optim.AdamW(adapter_params, lr=1e-4)
    model.train()
    torch.cuda.reset_peak_memory_stats(device)
    losses = []
    dtype = str(next(base.parameters()).dtype)
    train_start = time.perf_counter()
    for step in range(args.steps):
        batch = {k: torch.tensor(v, device=device) for k, v in collate([rows[step % len(rows)]], eot).items()}
        optimizer.zero_grad(set_to_none=True)
        loss = model(**batch, use_cache=False).loss
        if not torch.isfinite(loss).item():
            raise RuntimeError("Non-finite loss")
        loss.backward()
        norm = torch.nn.utils.clip_grad_norm_(adapter_params, 1.0, error_if_nonfinite=True)
        optimizer.step()
        if not all(torch.isfinite(p).all().item() for p in adapter_params):
            raise RuntimeError("Non-finite adapter weights")
        losses.append(loss.item())
        print(f"step {step + 1}/{args.steps}: loss={loss.item():.6f}, grad_norm={norm.item():.6f}", flush=True)
        del loss, batch
    torch.cuda.synchronize(device)
    train_seconds = time.perf_counter() - train_start
    changed = sum(not torch.equal(old, p.detach().cpu()) for old, p in zip(before, adapter_params))
    assert changed > 0, "No adapter weights changed"
    assert all(p.grad is None for p in model.parameters() if not p.requires_grad)

    model.eval()
    probe = torch.tensor([prompt_ids(tokenizer, SYSTEM, "Apple")], device=device)
    with torch.no_grad():
        expected = model(input_ids=probe, use_cache=False).logits[:, -1, :].float().cpu()
    model.save_pretrained(args.output, safe_serialization=True, save_embedding_layers=False)
    # A GGUF-backed fast tokenizer's legacy vocab_file may point at the 2.48 GB
    # checkpoint itself. Store only the standalone fast-tokenizer format.
    tokenizer.save_pretrained(args.output, legacy_format=False)
    peak_gib = torch.cuda.max_memory_allocated(device) / 1024 ** 3
    trained = sum(p.numel() for p in adapter_params)
    del optimizer, adapter_params, before
    # Reconstruct the base separately: do not rely on unloading the same model
    # instance, which may retain stale PEFT metadata.
    del model, base
    torch.cuda.empty_cache()
    reloaded_tokenizer = AutoTokenizer.from_pretrained(str(args.output), local_files_only=True)
    verify_tokenizer(reloaded_tokenizer)
    assert reloaded_tokenizer.eos_token_id == reloaded_tokenizer.pad_token_id == eot
    assert prompt_ids(reloaded_tokenizer, SYSTEM, "Apple") == probe[0].tolist()
    print("Reloading adapter on a freshly loaded base...", flush=True)
    restored = PeftModel.from_pretrained(load_base(), args.output, is_trainable=False).eval()
    with torch.no_grad():
        actual = restored(input_ids=probe, use_cache=False).logits[:, -1, :].float().cpu()
    delta = (expected - actual).abs().max().item()
    if not math.isfinite(delta) or not torch.allclose(expected, actual, rtol=1e-3, atol=1e-3):
        raise RuntimeError(f"Reloaded adapter logits differ: max_abs={delta}")
    report = {"result": "passed", "scope": "neutral full-checkpoint smoke test", "seed": SEED,
              "device": names[index], "base_dtype": dtype, "steps": args.steps,
              "trainable_parameters": trained, "changed_adapter_tensors": changed,
              "tokenization_examples": len(rows), "losses": losses, "peak_gpu_gib": peak_gib,
              "train_seconds": train_seconds, "total_seconds": time.perf_counter() - start,
              "fresh_base_reload": True, "saved_tokenizer_verified": True,
              "reload_max_abs_logit_difference": delta}
    (args.output / "smoke_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
