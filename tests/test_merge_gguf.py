import numpy as np
import pytest

from socalert.merge_gguf import export_copy, gguf_name, to_gguf_layout


def test_query_layout_inverts_decoder_permutation():
    weight = np.arange(48, dtype=np.float16).reshape(12, 4)
    reordered = to_gguf_layout(weight, "blk.0.attn_q.weight", 2)
    assert not np.array_equal(reordered, weight)
    restored = reordered.reshape(2, 3, 2, 4).swapaxes(1, 2).reshape(weight.shape)
    np.testing.assert_array_equal(restored, weight)
    np.testing.assert_array_equal(to_gguf_layout(weight, "blk.0.attn_v.weight", 2), weight)


def test_merge_names_are_limited_to_expected_target_modules():
    assert gguf_name("model.layers.13.self_attn.q_proj.weight") == "blk.13.attn_q.weight"
    assert gguf_name("model.layers.1.self_attn.v_proj.weight") == "blk.1.attn_v.weight"
    with pytest.raises(ValueError):
        gguf_name("model.layers.1.self_attn.k_proj.weight")


def test_gguf_export_preserves_original_and_untouched_tensor(tmp_path):
    gguf = pytest.importorskip("gguf")
    source, target = tmp_path / "source.gguf", tmp_path / "merged.gguf"
    writer = gguf.GGUFWriter(source, "llama")
    writer.add_name("fixture")
    original = np.ones((4, 4), dtype=np.float16)
    writer.add_tensor("blk.0.attn_q.weight", original)
    writer.add_tensor("untouched.weight", original)
    writer.write_header_to_file()
    writer.write_kv_data_to_file()
    writer.write_tensors_to_file()
    writer.close()
    source_bytes = source.read_bytes()
    changed = np.full((4, 4), 2, dtype=np.float16)
    assert export_copy(source, target, {"blk.0.attn_q.weight": changed}) == 1
    reader = gguf.GGUFReader(target)
    assert reader.fields["general.name"].contents() == "fixture"
    np.testing.assert_array_equal(reader.tensors[0].data, changed)
    np.testing.assert_array_equal(reader.tensors[1].data, original)
    assert source.read_bytes() == source_bytes
    with pytest.raises(FileExistsError):
        export_copy(source, target, {"blk.0.attn_q.weight": changed})
