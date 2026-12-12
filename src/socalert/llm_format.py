"""Explicit Llama 3 chat boundaries for completion-only supervised learning."""

from dataclasses import dataclass


IGNORE = -100
SPECIAL = {
    "<|begin_of_text|>": 128000,
    "<|start_header_id|>": 128006,
    "<|end_header_id|>": 128007,
    "<|eot_id|>": 128009,
}


@dataclass(frozen=True)
class Completion:
    input_ids: list[int]
    labels: list[int]
    prompt_length: int


def verify_tokenizer(tokenizer) -> None:
    """Fail closed if the checkpoint does not have the expected chat tokens."""
    for token, expected in SPECIAL.items():
        if tokenizer.encode(token, add_special_tokens=False) != [expected]:
            raise ValueError(f"Unexpected token ID for {token}")


def _text(tokenizer, value: str) -> list[int]:
    if not value or any(token in value for token in SPECIAL):
        raise ValueError("Empty text or embedded chat delimiter")
    ids = tokenizer.encode(value, add_special_tokens=False)
    if not ids or any(i in SPECIAL.values() for i in ids):
        raise ValueError("Text encoded to a chat delimiter or no tokens")
    return ids


def _header(tokenizer, role: str) -> list[int]:
    return [SPECIAL["<|start_header_id|>"], *_text(tokenizer, role),
            SPECIAL["<|end_header_id|>"], *_text(tokenizer, "\n\n")]


def prompt_ids(tokenizer, system: str, user: str) -> list[int]:
    """This exact prefix must also be used when generating an answer."""
    eot = SPECIAL["<|eot_id|>"]
    return [SPECIAL["<|begin_of_text|>"],
            *_header(tokenizer, "system"), *_text(tokenizer, system), eot,
            *_header(tokenizer, "user"), *_text(tokenizer, user), eot,
            *_header(tokenizer, "assistant")]


def completion(tokenizer, system: str, user: str, answer: str,
               max_length: int) -> Completion:
    """Construct segments independently; BPE can merge across text boundaries.

    Never tokenize a concatenated prompt and completion to infer the mask.
    The response, including the end-of-turn token, is supervised; all earlier
    tokens are ignored. Reject oversize examples instead of truncating labels.
    """
    prompt = prompt_ids(tokenizer, system, user)
    target = [*_text(tokenizer, answer), SPECIAL["<|eot_id|>"]]
    ids = prompt + target
    if len(ids) > max_length:
        raise ValueError(f"Example requires {len(ids)} tokens; limit is {max_length}")
    return Completion(ids, [IGNORE] * len(prompt) + target, len(prompt))


def collate(rows: list[Completion], pad_id: int) -> dict:
    """Right-pad input, attention and loss mask without training on padding."""
    if not rows:
        raise ValueError("Empty batch")
    width = max(len(r.input_ids) for r in rows)
    return {
        "input_ids": [r.input_ids + [pad_id] * (width - len(r.input_ids)) for r in rows],
        "attention_mask": [[1] * len(r.input_ids) + [0] * (width - len(r.input_ids)) for r in rows],
        "labels": [r.labels + [IGNORE] * (width - len(r.labels)) for r in rows],
    }
