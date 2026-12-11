"""Offline smoke test for the intended frozen-LLM + trainable-head workflow.

No pretrained weights or Hugging Face account are needed. The miniature Llama
uses random weights solely to check the runtime and a single optimizer step.
Run with --require-gpu to fail instead of falling back to CPU.
"""

import argparse
import importlib.metadata
import json
import sys

import torch
from transformers import LlamaConfig, LlamaModel


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-gpu", action="store_true")
    args = parser.parse_args()

    gpu_available = torch.cuda.is_available()
    devices = [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())]
    gpu_index = next((i for i, name in enumerate(devices) if "9070 XT" in name), 0)
    device = torch.device(f"cuda:{gpu_index}" if gpu_available else "cpu")
    info = {
        "python": sys.version.split()[0],
        "executable": sys.executable,
        "packages": {
            name: importlib.metadata.version(name)
            for name in ("torch", "transformers", "accelerate", "safetensors", "numpy", "pandas", "scikit-learn", "pyarrow", "joblib")
        },
        "hip": torch.version.hip,
        "gpu_available": gpu_available,
        "devices": devices,
        "selected_device": str(device),
    }
    print(json.dumps(info, indent=2), flush=True)
    if args.require_gpu and not gpu_available:
        raise SystemExit("GPU required, but PyTorch did not detect one.")

    torch.manual_seed(42)
    dtype = torch.float16 if gpu_available else torch.float32
    config = LlamaConfig(
        vocab_size=128,
        hidden_size=64,
        intermediate_size=128,
        num_hidden_layers=2,
        num_attention_heads=4,
        num_key_value_heads=2,
        max_position_embeddings=64,
        pad_token_id=0,
    )
    base = LlamaModel(config).to(device=device, dtype=dtype).eval()
    base.requires_grad_(False)
    head = torch.nn.Linear(config.hidden_size, 3).to(device)
    optimizer = torch.optim.AdamW(head.parameters(), lr=0.01)

    # Toy right-padded sequences; last non-padding token represents each input.
    ids = torch.tensor([[1, 12, 23, 2], [1, 44, 2, 0]], device=device)
    mask = ids.ne(0).long()
    labels = torch.tensor([0, 2], device=device)
    with torch.no_grad():
        hidden = base(input_ids=ids, attention_mask=mask).last_hidden_state
        features = hidden[torch.arange(ids.size(0), device=device), mask.sum(1) - 1].float()
    before = head.weight.detach().clone()
    loss = torch.nn.functional.cross_entropy(head(features), labels)
    optimizer.zero_grad()
    loss.backward()
    optimizer.step()
    assert torch.isfinite(loss).item(), "Non-finite training loss"
    assert not torch.equal(before, head.weight), "Classification head did not update"
    assert all(p.grad is None for p in base.parameters()), "Frozen base received gradients"
    if gpu_available:
        torch.cuda.synchronize(device)

    print(json.dumps({"smoke_test": "passed", "loss": loss.item(), "dtype": str(dtype)}, indent=2))


if __name__ == "__main__":
    main()
