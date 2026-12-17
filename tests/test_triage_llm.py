"""CPU checks for constrained decoding. The IDS-only environment can skip these."""

import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("peft")
from transformers import LlamaConfig, LlamaForCausalLM

from socalert import triage_llm
from socalert.llm_format import SPECIAL


class CodeTokenizer:
    def encode(self, text, add_special_tokens):
        return [ord(text)]


def test_left_padding_and_real_eot_preserve_class_logits():
    torch.manual_seed(42)
    model = LlamaForCausalLM(LlamaConfig(
        vocab_size=max(SPECIAL.values()) + 1, hidden_size=16, intermediate_size=32,
        num_attention_heads=2, num_key_value_heads=2, num_hidden_layers=1,
    )).eval()
    codes = triage_llm.code_ids(CodeTokenizer())
    prompts = [[1, triage_llm.EOT, 2], [1, 3, 5, triage_llm.EOT, 4]]
    with torch.no_grad():
        expected = torch.cat([
            model(torch.tensor([p])).logits[:, -1, codes] for p in prompts
        ])
        torch.testing.assert_close(triage_llm.logits(model, prompts, codes), expected)


def test_batch_sort_restores_input_order(monkeypatch):
    monkeypatch.setattr(triage_llm, "encode", lambda tokenizer, row: row)
    monkeypatch.setattr(triage_llm, "logits", lambda model, prompts, codes:
                        torch.eye(3)[[p[0] for p in prompts]])
    labels, _ = triage_llm.predict(None, CodeTokenizer(), [[1, 0, 0], [2], [0, 0]], batch_size=2)
    assert labels == ["DoS Hulk", "FTP-Patator", "BENIGN"]


def test_threshold_and_argmax_use_different_decision_rules():
    scores = torch.tensor([[2., 1., 0.], [1., 0., 1.1], [3., 0., 0.]])
    assert triage_llm.decisions(scores, None).tolist() == [0, 2, 0]
    assert triage_llm.decisions(scores, 0.8).tolist() == [1, 2, 0]
    assert triage_llm.decisions(scores, 0.3).tolist() == [0, 0, 0]
    with pytest.raises(ValueError):
        triage_llm.decisions(scores, 0)


def test_full_inference_reuses_duplicate_prompts(monkeypatch):
    from types import SimpleNamespace

    calls = []

    def fake_logits(model, prompts, codes, width):
        calls.extend(prompts)
        return torch.eye(3)[[p[0] for p in prompts]] * 10

    monkeypatch.setattr(triage_llm, "index_prompts", lambda rows: (["1", "22"], [0, 1, 0]))
    monkeypatch.setattr(triage_llm, "prompt_ids", lambda tokenizer, system, text: list(map(int, text)))
    monkeypatch.setattr(triage_llm, "logits", fake_logits)
    labels, _ = triage_llm.predict(SimpleNamespace(triage_threshold=0.9), CodeTokenizer(), [{}, {}, {}])
    assert calls == [[1], [2, 2]]
    assert labels == ["DoS Hulk", "FTP-Patator", "DoS Hulk"]


def test_missing_calibration_does_not_silently_use_old_format(tmp_path):
    (tmp_path / "adapter_config.json").write_text('{"layers_to_transform":[12,13,14,15]}')
    with pytest.raises(ValueError, match="triage_report.json"):
        triage_llm.load_model(tmp_path)


def test_reject_modified_adapter_before_gpu_load(tmp_path):
    import json

    (tmp_path / "adapter_model.safetensors").write_bytes(b"modified")
    spec = {"prompt_version": triage_llm.FULL_VERSION, "adapter_sha256": "incorrect"}
    (tmp_path / "triage_report.json").write_text(json.dumps(spec))
    with pytest.raises(ValueError, match="does not match"):
        triage_llm.load_model(tmp_path)
