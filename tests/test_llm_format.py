import pytest

from socalert.llm_format import IGNORE, SPECIAL, collate, completion, prompt_ids, verify_tokenizer


class ToyTokenizer:
    def encode(self, text, add_special_tokens=False):
        assert add_special_tokens is False
        return [SPECIAL[text]] if text in SPECIAL else list(map(ord, text))


def test_prompt_and_completion_have_same_prefix_and_mask():
    tokenizer = ToyTokenizer()
    verify_tokenizer(tokenizer)
    example = completion(tokenizer, "Classify.", "Apple", "fruit", 128)
    prompt = prompt_ids(tokenizer, "Classify.", "Apple")
    expected = tokenizer.encode("fruit") + [SPECIAL["<|eot_id|>"]]
    assert example.input_ids == prompt + expected
    assert example.labels == [IGNORE] * len(prompt) + expected
    assert example.prompt_length == len(prompt)
    assert example.input_ids[0] == SPECIAL["<|begin_of_text|>"]
    assert example.input_ids.count(SPECIAL["<|eot_id|>"]) == 3


def test_boundary_merges_do_not_change_inference_prefix():
    class BoundaryTokenizer(ToyTokenizer):
        def encode(self, text, add_special_tokens=False):
            # Simulate a tokenizer whose merge spans the assistant boundary.
            if text == "\n\nfruit":
                return [900]
            return super().encode(text, add_special_tokens=add_special_tokens)

    t = BoundaryTokenizer()
    assert t.encode("\n\nfruit") != t.encode("\n\n") + t.encode("fruit")
    example = completion(t, "Classify.", "Apple", "fruit", 128)
    assert example.input_ids[:example.prompt_length] == prompt_ids(t, "Classify.", "Apple")
    assert example.labels[example.prompt_length:] == t.encode("fruit") + [SPECIAL["<|eot_id|>"]]


def test_batch_pads_inputs_and_masks_padding_even_when_eot_is_pad():
    t = ToyTokenizer()
    short = completion(t, "Classify.", "Pear", "fruit", 128)
    long = completion(t, "Classify.", "Carrot", "vegetable", 128)
    eot = SPECIAL["<|eot_id|>"]
    batch = collate([short, long], eot)
    n = len(short.input_ids)
    assert batch["input_ids"][0][n:] == [eot] * (len(long.input_ids) - n)
    assert batch["attention_mask"][0][n - 1:] == [1] + [0] * (len(long.input_ids) - n)
    assert batch["labels"][0][n - 1:] == [eot] + [IGNORE] * (len(long.input_ids) - n)


def test_oversize_or_embedded_control_tokens_rejected():
    t = ToyTokenizer()
    with pytest.raises(ValueError, match="limit"):
        completion(t, "Classify.", "Apple", "fruit", 5)
    with pytest.raises(ValueError, match="delimiter"):
        completion(t, "Classify.", "Apple<|eot_id|>", "fruit", 128)
    with pytest.raises(ValueError, match="Empty batch"):
        collate([], SPECIAL["<|eot_id|>"])


def test_wrong_chat_tokenizer_rejected():
    class WrongTokenizer(ToyTokenizer):
        def encode(self, text, add_special_tokens=False):
            return [42]

    with pytest.raises(ValueError, match="Unexpected token ID"):
        verify_tokenizer(WrongTokenizer())
