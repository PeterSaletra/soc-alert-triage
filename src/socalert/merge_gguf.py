"""Export vanilla Llama Q/V LoRA merges into copies of the original F16 GGUF."""

import hashlib
import re
import shutil
from pathlib import Path

import numpy as np


def sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def gguf_name(hf_name):
    match = re.fullmatch(r"model\.layers\.(\d+)\.self_attn\.([qv])_proj\.weight", hf_name)
    if not match:
        raise ValueError(f"Unexpected merged parameter: {hf_name}")
    layer, projection = match.groups()
    return f"blk.{layer}.attn_{projection}.weight"


def to_gguf_layout(weight, name, num_heads):
    """Invert Transformers' LlamaTensorProcessor Q permutation."""
    if ".attn_q." in name:
        if weight.ndim != 2 or weight.shape[0] % (num_heads * 2):
            raise ValueError("Invalid Llama attention shape")
        weight = weight.reshape(num_heads, 2, -1, weight.shape[1]).swapaxes(1, 2).reshape(weight.shape)
    return np.ascontiguousarray(weight)


def export_copy(source, destination, replacements):
    """Preserve all metadata, unmodified tensors, alignment and tokenizer bytes."""
    from gguf import GGUFReader, GGMLQuantizationType

    source, destination = Path(source), Path(destination)
    if destination.exists() or source.resolve() == destination.resolve():
        raise FileExistsError(destination)
    reader = GGUFReader(source)
    if reader.fields["general.architecture"].contents() != "llama" or reader.byte_order != "I":
        raise ValueError("Expected native-endian Llama GGUF")
    tensors = {t.name: t for t in reader.tensors}
    if not replacements or not replacements.keys() <= tensors.keys():
        raise ValueError("Missing or unknown replacement tensor")
    for name, array in replacements.items():
        tensor = tensors[name]
        if tensor.tensor_type != GGMLQuantizationType.F16 or array.dtype != np.float16:
            raise ValueError(f"Expected F16 weights for {name}")
        if array.shape != tensor.data.shape or not np.isfinite(array).all():
            raise ValueError(f"Invalid replacement for {name}")
        if np.array_equal(array, tensor.data):
            raise ValueError(f"Merge did not change {name}")
    with source.open("rb") as original, destination.open("xb") as target:
        shutil.copyfileobj(original, target, length=8 * 1024 * 1024)
        for name, array in replacements.items():
            target.seek(tensors[name].data_offset)
            target.write(array.tobytes(order="C"))
    exported = GGUFReader(destination)
    if len(exported.tensors) != len(reader.tensors) or source.stat().st_size != destination.stat().st_size:
        raise ValueError("Exported GGUF structure has changed")
    # Hash untouched file ranges, including all metadata and alignment padding.
    cursor = 0
    with source.open("rb") as original, destination.open("rb") as target:
        for tensor in sorted((tensors[n] for n in replacements), key=lambda t: t.data_offset):
            remaining = tensor.data_offset - cursor
            while remaining:
                size = min(remaining, 8 * 1024 * 1024)
                if original.read(size) != target.read(size):
                    raise ValueError("Unexpected change outside merged tensors")
                remaining -= size
            if target.read(tensor.n_bytes) != replacements[tensor.name].tobytes():
                raise ValueError(f"Incorrect bytes for {tensor.name}")
            original.seek(tensor.n_bytes, 1)
            cursor = tensor.data_offset + tensor.n_bytes
        while chunk := original.read(8 * 1024 * 1024):
            if chunk != target.read(len(chunk)):
                raise ValueError("Unexpected change in trailing tensors")
    for tensor in exported.tensors:
        if tensor.name in replacements and not np.array_equal(tensor.data, replacements[tensor.name]):
            raise ValueError(f"GGUF reload did not preserve {tensor.name}")
    return len(replacements)
