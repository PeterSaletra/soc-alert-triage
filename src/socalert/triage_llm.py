"""Local Llama with constrained one-token decoding using its original LM head."""

import hashlib
import json
import time
from pathlib import Path

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

from .config import CLASSES, MODELS_DIR, ROOT
from .llm_format import SPECIAL, prompt_ids, verify_tokenizer
from .triage import CODES, PROMPT_VERSION, SYSTEM, format_alert
from .triage_search import FULL_VERSION, PAD_WIDTH, index_prompts

CHECKPOINT = ROOT / "llm" / "Llama-3.2-1B-Instruct-f16.gguf"
ADAPTER = MODELS_DIR / "lora_triage"
MERGED_DIR = MODELS_DIR / "merged"
EOT = SPECIAL["<|eot_id|>"]


def load_gguf(checkpoint, tokenizer_dir=None):
    checkpoint = Path(checkpoint)
    if not checkpoint.is_file() or not torch.cuda.is_available():
        raise RuntimeError("Requires local Llama GGUF and PyTorch GPU")
    devices = [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())]
    device = next((i for i, name in enumerate(devices) if "9070 XT" in name), 0)
    torch.cuda.set_device(device)
    print(f"Loading {checkpoint.name} on {devices[device]}", flush=True)
    tokenizer = AutoTokenizer.from_pretrained(
        str(tokenizer_dir or checkpoint.parent), local_files_only=True,
        **({} if tokenizer_dir else {"gguf_file": checkpoint.name}),
    )
    verify_tokenizer(tokenizer)
    tokenizer.eos_token = tokenizer.pad_token = "<|eot_id|>"
    base = AutoModelForCausalLM.from_pretrained(
        str(checkpoint.parent), gguf_file=checkpoint.name, local_files_only=True,
        dtype=torch.float16,
    ).to(device)
    base.config.use_cache = False
    base.config.pad_token_id = EOT
    base.generation_config.pad_token_id = EOT
    return base.eval(), tokenizer


def load_model(adapter=None):
    spec = None
    if adapter:
        adapter = Path(adapter)
        manifest = adapter / "triage_report.json"
        if manifest.is_file():
            spec = json.loads(manifest.read_text(encoding="utf-8"))
            digest = hashlib.sha256((adapter / "adapter_model.safetensors").read_bytes()).hexdigest()
            if (spec.get("prompt_version") not in (PROMPT_VERSION, FULL_VERSION)
                    or spec["adapter_sha256"] != digest or spec["system"] != SYSTEM
                    or spec["codes"] != CODES or spec["checkpoint"] != CHECKPOINT.name):
                raise ValueError("Adapter or prompt does not match the triage run")
            if spec["prompt_version"] == FULL_VERSION and not 0 < spec["threshold"] < 1:
                raise ValueError("Expected a calibrated BENIGN threshold")
        elif json.loads((adapter / "adapter_config.json").read_text(encoding="utf-8")).get("layers_to_transform"):
            raise ValueError("Missing triage_report.json with the calibrated decision threshold")
    base, tokenizer = load_gguf(CHECKPOINT, adapter)
    if spec and code_ids(tokenizer) != spec["token_ids"]:
        raise ValueError("Unexpected tokenizer class codes")
    if adapter:
        base = PeftModel.from_pretrained(base, adapter, is_trainable=False, local_files_only=True)
        if spec and spec["prompt_version"] == FULL_VERSION:
            base.triage_threshold = spec["threshold"]
    return base.eval(), tokenizer


def load_merged_model(checkpoint):
    """Load merged weights with the original SOC prompt and decision rule."""
    from .merge_gguf import sha256

    checkpoint = Path(checkpoint)
    manifest = json.loads(checkpoint.with_suffix(".json").read_text(encoding="utf-8"))
    if (manifest["gguf_sha256"] != sha256(checkpoint)
            or manifest["prompt_version"] not in (PROMPT_VERSION, FULL_VERSION)
            or manifest["system"] != SYSTEM or manifest["codes"] != CODES):
        raise ValueError("Merged weights or triage configuration do not match")
    threshold = manifest["threshold"]
    if ((manifest["prompt_version"] == FULL_VERSION and (threshold is None or not 0 < threshold < 1))
            or (manifest["prompt_version"] == PROMPT_VERSION and threshold is not None)):
        raise ValueError("Invalid merged decision threshold")
    model, tokenizer = load_gguf(checkpoint)
    if code_ids(tokenizer) != manifest["token_ids"]:
        raise ValueError("Unexpected tokenizer class codes")
    if threshold is not None:
        model.triage_threshold = threshold
    return model, tokenizer


def code_ids(tokenizer):
    ids = [tokenizer.encode(c, add_special_tokens=False) for c in CODES]
    if list(CODES.values()) != CLASSES or any(len(x) != 1 for x in ids) or len(set(map(tuple, ids))) != 3:
        raise ValueError("Expected distinct single-token codes in class order")
    return [x[0] for x in ids]


def encode(tokenizer, row):
    return prompt_ids(tokenizer, SYSTEM, format_alert(row))


def padded_inputs(prompts, device, width=None):
    # Left padding puts the assistant boundary at the last position in every row.
    required = max(map(len, prompts))
    if width is None:
        width = required
    elif required > width:
        raise ValueError(f"Prompt requires {required} tokens, limit is {width}")
    ids = torch.tensor([[EOT] * (width - len(p)) + p for p in prompts], device=device)
    lengths = torch.tensor([len(p) for p in prompts], device=device)
    mask = torch.arange(width, device=device) >= width - lengths[:, None]
    positions = (mask.long().cumsum(1) - 1).clamp_min(0)
    return dict(input_ids=ids, attention_mask=mask.long(), position_ids=positions)


def logits(model, prompts, codes, width=None):
    out = model(**padded_inputs(prompts, model.device, width), logits_to_keep=1, use_cache=False)
    return out.logits[:, -1, codes].float()


def decisions(scores, threshold):
    if threshold is None:
        return scores.argmax(1)
    if not 0 < threshold < 1:
        raise ValueError("Invalid BENIGN threshold")
    benign = scores.softmax(1)[:, 0] >= threshold
    return (scores[:, 1:].argmax(1) + 1).masked_fill(benign, 0)


@torch.inference_mode()
def predict(model, tokenizer, rows, batch_size=None, *, progress=False, use_threshold=True):
    """Classify cards without requiring references. Return labels in input order and GPU loop time."""
    threshold = getattr(model, "triage_threshold", None)
    if batch_size is None:
        batch_size = 64 if threshold is None else 32
    if batch_size < 1:
        raise ValueError("Expected a positive batch size")
    codes = code_ids(tokenizer)
    if threshold is None:
        prompts = [encode(tokenizer, row) for row in rows]
        mapping = range(len(rows))
        order = sorted(range(len(prompts)), key=lambda i: len(prompts[i]))
    else:
        texts, mapping = index_prompts(rows)
        prompts = [prompt_ids(tokenizer, SYSTEM, text) for text in texts]
        # Fixed width needs no length sort. Match validation's original order.
        order = list(range(len(prompts)))
    predictions = [None] * len(prompts)
    start = time.perf_counter()
    for offset in range(0, len(order), batch_size):
        indices = order[offset:offset + batch_size]
        batch = [prompts[i] for i in indices]
        scores = logits(model, batch, codes) if threshold is None else logits(model, batch, codes, PAD_WIDTH)
        if not torch.isfinite(scores).all():
            raise RuntimeError("Non-finite class scores")
        labels = decisions(scores, threshold if use_threshold else None)
        for i, pred in zip(indices, labels.tolist(), strict=True):
            predictions[i] = CLASSES[pred]
        if progress and offset % (batch_size * 25) == 0:
            print(f"{offset + len(indices)} / {len(prompts)} in {time.perf_counter() - start:.1f}s", flush=True)
    return [predictions[i] for i in mapping], time.perf_counter() - start
