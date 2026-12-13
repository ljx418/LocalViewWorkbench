"""CPU-only tests for the ComfyUI text generation capability probe.

No GPU, no service, no model load, no network.  Every fixture is a tiny
synthetic safetensors file written into a temporary directory.
"""
from __future__ import annotations

import importlib.util
import json
import struct
import sys
from pathlib import Path

import pytest

MODULE_PATH = Path(__file__).resolve().parent / 'comfy_weight_capability.py'
SPEC = importlib.util.spec_from_file_location(
    'lvw_comfy_weight_capability', MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


def write_safetensors(path, tensors):
    """Write a minimal but structurally valid safetensors file.

    ``tensors`` maps a tensor name to its shape.  Every tensor gets one byte
    of payload; only the header is ever read by the probe.
    """
    header = {}
    offset = 0
    for name, shape in tensors.items():
        count = 1
        for dim in shape:
            count *= dim
        header[name] = {'dtype': 'F16', 'shape': list(shape),
                        'data_offsets': [offset, offset + count]}
        offset += count
    raw = json.dumps(header).encode('utf-8')
    payload = b'\x00' * offset
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'wb') as handle:
        handle.write(struct.pack('<Q', len(raw)))
        handle.write(raw)
        handle.write(payload)
    return path


LM_HEAD = {'lm_head.weight': [8, 4]}
EMBED_TOKENS = {'model.embed_tokens.weight': [8, 4]}
LAYER = {'model.layers.0.self_attn.q_proj.weight': [4, 4]}
LAYER_49 = {'model.layers.49.self_attn.q_proj.weight': [4, 4]}
H3_VISION = {'visual.deepstack_merger_list.0.norm.weight': [4]}
QWEN3VL_VISION = {'model.visual.deepstack_merger_list.0.norm.weight': [4]}


def test_generation_capable_weight_has_lm_head(tmp_path):
    path = write_safetensors(tmp_path / 'capable.safetensors',
                             {**LM_HEAD, **LAYER})
    report = MODULE.probe_text_generation_capability(path)
    assert report['text_generation_capable'] is True
    assert report['reason'] == MODULE.REASON_CAPABLE
    assert report['has_lm_head'] is True
    assert report['layer_count'] == 1
    assert report['probe_scope'] == 'SAFETENSORS_HEADER_ONLY_NO_TENSOR_LOAD'


def test_weight_without_any_output_projection_is_refused(tmp_path):
    path = write_safetensors(tmp_path / 'no-head.safetensors', dict(LAYER))
    report = MODULE.probe_text_generation_capability(path)
    assert report['text_generation_capable'] is False
    assert report['reason'] == MODULE.REASON_NO_OUTPUT_PROJECTION
    assert report['has_lm_head'] is False
    assert report['has_tied_embedding'] is False
    with pytest.raises(MODULE.WeightCapabilityError):
        MODULE.assert_text_generation_capable(path)


def test_tied_embedding_weight_is_capable(tmp_path):
    """ComfyUI's own Qwen3-VL-4B/2B configs tie the word embeddings.

    ``BaseGenerate.logits`` falls back to ``model.embed_tokens`` as the
    output projection, so a weight without ``lm_head`` but with the tied
    embedding matrix can generate text and must not be refused.
    """
    path = write_safetensors(tmp_path / 'tied.safetensors',
                             {**EMBED_TOKENS, **LAYER})
    report = MODULE.probe_text_generation_capability(path)
    assert report['text_generation_capable'] is True
    assert report['reason'] == MODULE.REASON_CAPABLE_TIED
    assert report['has_lm_head'] is False
    assert report['has_tied_embedding'] is True


def test_tied_embedding_qwen3vl_weight_is_capable(tmp_path):
    """The local qwen3vl_4b_fp8_scaled shape: tied embeddings, no lm_head."""
    path = write_safetensors(
        tmp_path / 'qwen3vl_4b.safetensors',
        {**EMBED_TOKENS, **LAYER, **QWEN3VL_VISION})
    report = MODULE.probe_text_generation_capability(path)
    assert report['comfy_dispatch'] == MODULE.DISPATCH_QWEN3VL
    assert report['text_generation_capable'] is True
    assert report['reason'] == MODULE.REASON_CAPABLE_TIED


def test_h3_signature_with_tied_embedding_is_still_refused(tmp_path):
    """The H3 has embed_tokens but its config has final_norm disabled."""
    path = write_safetensors(
        tmp_path / 'h3-tied.safetensors',
        {**EMBED_TOKENS, **LAYER_49, **H3_VISION})
    report = MODULE.probe_text_generation_capability(path)
    assert report['comfy_dispatch'] == MODULE.DISPATCH_H3_CONDITIONING
    assert report['has_tied_embedding'] is True
    assert report['text_generation_capable'] is False
    assert report['reason'] == MODULE.REASON_H3_CONDITIONING


def test_h3_conditioning_shape_is_refused_even_with_lm_head(tmp_path):
    """Comfy routes this shape to a config whose lm_head is False."""
    path = write_safetensors(
        tmp_path / 'h3.safetensors',
        {**LM_HEAD, **LAYER_49, **H3_VISION})
    report = MODULE.probe_text_generation_capability(path)
    assert report['comfy_dispatch'] == MODULE.DISPATCH_H3_CONDITIONING
    assert report['has_lm_head'] is True
    assert report['text_generation_capable'] is False
    assert report['reason'] == MODULE.REASON_H3_CONDITIONING


def test_qwen3vl_marker_alone_is_not_the_h3_route(tmp_path):
    path = write_safetensors(
        tmp_path / 'qwen3vl.safetensors',
        {**LM_HEAD, **LAYER, **QWEN3VL_VISION})
    report = MODULE.probe_text_generation_capability(path)
    assert report['comfy_dispatch'] == MODULE.DISPATCH_QWEN3VL
    assert report['text_generation_capable'] is True


def test_non_safetensors_file_fails_closed(tmp_path):
    path = tmp_path / 'plain.bin'
    path.write_bytes(b'not a safetensors header at all')
    with pytest.raises(MODULE.WeightCapabilityError):
        MODULE.probe_text_generation_capability(path)


def test_truncated_header_fails_closed(tmp_path):
    path = tmp_path / 'short.safetensors'
    path.write_bytes(struct.pack('<Q', 4096) + b'{"a":')
    with pytest.raises(MODULE.WeightCapabilityError):
        MODULE.probe_text_generation_capability(path)


def test_missing_file_fails_closed(tmp_path):
    with pytest.raises(MODULE.WeightCapabilityError):
        MODULE.probe_text_generation_capability(tmp_path / 'absent.safetensors')


def test_oversized_header_length_is_refused(tmp_path):
    path = tmp_path / 'huge.safetensors'
    path.write_bytes(struct.pack('<Q', 1 << 40) + b'{}')
    with pytest.raises(MODULE.WeightCapabilityError):
        MODULE.probe_text_generation_capability(path)


def test_layer_indices_are_counted_across_prefixes(tmp_path):
    path = write_safetensors(
        tmp_path / 'layers.safetensors',
        {**LM_HEAD,
         'model.layers.0.mlp.gate.weight': [2],
         'model.layers.1.mlp.gate.weight': [2],
         'model.layers.2.mlp.gate.weight': [2]})
    report = MODULE.probe_text_generation_capability(path)
    assert report['layer_count'] == 3
    assert report['layer_max'] == 2


def test_cli_exit_code_refuses_incapable_weight(tmp_path, capsys):
    capable = write_safetensors(tmp_path / 'ok.safetensors',
                                {**LM_HEAD, **LAYER})
    refused = write_safetensors(tmp_path / 'bad.safetensors', dict(LAYER))
    assert MODULE.main([str(capable)]) == 0
    assert json.loads(capsys.readouterr().out)[-1]['text_generation_capable'] \
        is True
    assert MODULE.main([str(refused)]) == 2
    payload = json.loads(capsys.readouterr().out)
    assert payload[-1]['text_generation_capable'] is False
