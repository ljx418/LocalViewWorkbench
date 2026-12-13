"""Read-only text-generation capability probe for ComfyUI text encoder weights.

Why this exists
---------------
The Q01 H3 round of 2026-12-13 produced a degenerate model answer on row I02:
2084 characters of which 2039 were commas, with a longest identical-punctuation
run of 1510 and no end-of-sequence token.  The LVW parser correctly refused
that answer, but the refusal was recorded as a *model* failure.  The real cause
is structural and is visible without any GPU, service or model action:

* ComfyUI loads the MiniMax H3 checkpoint through
  ``comfy/text_encoders/llama.py::Qwen3VL_32BConfig``, whose own comment says
  it is a *conditioning* checkpoint: "truncated to the first 50 of 64 layers
  ... (no final norm, no lm_head)"; the dataclass sets
  ``lm_head: bool = False`` and ``final_norm: bool = False``.
* ``comfy/text_encoders/llama.py::BaseGenerate.logits`` falls back to
  ``model.embed_tokens`` when the loaded module has no ``lm_head``.  With a
  final norm applied this is the ordinary *tied embedding* output projection
  and it is a valid text generator; the H3 config has ``final_norm: bool =
  False``, so its hidden state is unnormalized and the projection degenerates.
* ``comfy/sd.py::detect_te`` routes any weight that carries
  ``visual.deepstack_merger_list.0.norm.weight`` **and**
  ``model.layers.49.self_attn.q_proj.weight`` to exactly that config.

A weight that satisfies that signature therefore cannot produce text under
this ComfyUI build, whatever the prompt, the seed, the sampler or the
quantisation variant.  Every local H3 file satisfies it.  Spending campaign
budget on such a weight can only produce non-usable rows.

Correction 2026-12-13 (candidate -02)
------------------------------------
The first revision of this probe decided "no ``lm_head`` -> not capable".
That is wrong for the tied-embedding models that this ComfyUI build itself
ships a config for: ``Qwen3VL_4BConfig`` and ``Qwen3VL_2BConfig`` set
``lm_head: bool = False`` *because the word embeddings are tied*, they keep
``final_norm`` enabled, and ``BaseGenerate.logits`` then projects the
normalized hidden state onto the tied embedding matrix.  The revision-01
rule therefore refused a weight that can generate text
(``qwen3vl_4b_fp8_scaled.safetensors`` is such a weight: no ``lm_head``,
``model.embed_tokens.weight`` present, 36 layers, final norm present).

The corrected rule mirrors the installed build exactly:

* the H3 conditioning signature (unprefixed ``visual.deepstack...`` plus
  ``model.layers.49...``) is refused -- it is the only config in the build
  with ``final_norm`` disabled;
* a weight with no output projection at all (neither ``lm_head.weight`` nor
  ``model.embed_tokens.weight``) is refused;
* every other weight is capable: it has either an explicit ``lm_head`` or a
  tied ``model.embed_tokens`` output projection, and the config it is routed
  to applies the final norm.

What this module does
----------------------
It reads the **safetensors header only** (8 bytes of length plus the JSON
header) and decides whether the weight can generate text under the ComfyUI
build that is installed.  It never loads a tensor, never touches a service,
never submits anything and never writes to the weight.  A file that cannot be
parsed is *not* treated as capable: the probe fails closed.

The decision is intentionally a property of the bytes on disk, so it can be
recomputed by any reviewer without a GPU.
"""
from __future__ import annotations

import json
import struct
from pathlib import Path

CAPABILITY_SCHEMA = 'lvw.comfy-weight-text-generation-capability/2'

#: ComfyUI routes a weight with this marker to the Qwen3-VL family.
QWEN3VL_MARKER = 'model.visual.deepstack_merger_list.0.norm.weight'
#: ComfyUI routes a weight with both of these markers to ``Qwen3VL_32BConfig``,
#: the MiniMax H3 *conditioning* config, whose ``lm_head`` is False.
H3_VISION_MARKER = 'visual.deepstack_merger_list.0.norm.weight'
H3_LAYER_MARKER = 'model.layers.49.self_attn.q_proj.weight'
#: The output projection a text generator needs: an explicit language head, or
#: the word embeddings when the model ties them (ComfyUI's own
#: ``Qwen3VL_4BConfig``/``Qwen3VL_2BConfig`` do exactly that).
LM_HEAD_KEYS = ('lm_head.weight',)
TIED_EMBEDDING_KEYS = ('model.embed_tokens.weight',)

DISPATCH_H3_CONDITIONING = 'QWEN3VL_32B_H3_CONDITIONING'
DISPATCH_QWEN3VL = 'QWEN3VL_GENERIC'
DISPATCH_GENERIC = 'GENERIC'

REASON_CAPABLE = 'LM_HEAD_PRESENT'
REASON_CAPABLE_TIED = 'TIED_EMBEDDING_OUTPUT_PROJECTION'
REASON_NO_OUTPUT_PROJECTION = 'WEIGHT_HAS_NO_OUTPUT_PROJECTION'
REASON_NO_LM_HEAD = 'WEIGHT_HAS_NO_LM_HEAD'
REASON_H3_CONDITIONING = 'COMFY_DISPATCHES_H3_CONDITIONING_CONFIG_WITHOUT_LM_HEAD'


class WeightCapabilityError(ValueError):
    """Raised when a weight cannot be probed or cannot generate text."""


def read_safetensors_header(path):
    """Return the parsed safetensors header of ``path``.

    Only the header is read.  Anything that is not a readable safetensors
    header raises :class:`WeightCapabilityError`.
    """
    target = Path(path)
    try:
        with open(target, 'rb') as handle:
            prefix = handle.read(8)
            if len(prefix) != 8:
                raise WeightCapabilityError(
                    'WEIGHT_HEADER_TRUNCATED: %s' % target)
            (length,) = struct.unpack('<Q', prefix)
            if length <= 0 or length > 512 * 1024 * 1024:
                raise WeightCapabilityError(
                    'WEIGHT_HEADER_LENGTH_INVALID: %s: %d' % (target, length))
            raw = handle.read(length)
            if len(raw) != length:
                raise WeightCapabilityError(
                    'WEIGHT_HEADER_TRUNCATED: %s' % target)
    except OSError as error:
        raise WeightCapabilityError(
            'WEIGHT_UNREADABLE: %s: %s' % (target, error)) from error
    try:
        header = json.loads(raw.decode('utf-8'))
    except (UnicodeDecodeError, ValueError) as error:
        raise WeightCapabilityError(
            'WEIGHT_HEADER_UNPARSABLE: %s' % target) from error
    if not isinstance(header, dict):
        raise WeightCapabilityError(
            'WEIGHT_HEADER_INVALID: %s' % target)
    return header


def _layer_indices(keys):
    layers = set()
    for key in keys:
        parts = key.split('.')
        for index, part in enumerate(parts):
            if part == 'layers' and index + 1 < len(parts) \
                    and parts[index + 1].isdigit():
                layers.add(int(parts[index + 1]))
    return sorted(layers)


def comfy_dispatch_kind(keys):
    """Mirror the ComfyUI ``detect_te`` routing for the H3 family."""
    if H3_VISION_MARKER in keys and H3_LAYER_MARKER in keys:
        return DISPATCH_H3_CONDITIONING
    if QWEN3VL_MARKER in keys:
        return DISPATCH_QWEN3VL
    return DISPATCH_GENERIC


def probe_text_generation_capability(path):
    """Decide whether ``path`` can generate text under this ComfyUI build.

    Returns a JSON-serialisable report.  The report is a fact about the bytes
    of the weight and about the installed ComfyUI routing rules; it never
    claims that a model produced a good answer.
    """
    target = Path(path)
    header = read_safetensors_header(target)
    keys = [key for key in header if key != '__metadata__']
    dispatch = comfy_dispatch_kind(keys)
    has_lm_head = any(key in keys for key in LM_HEAD_KEYS)
    has_tied_embedding = any(key in keys for key in TIED_EMBEDDING_KEYS)
    layers = _layer_indices(keys)
    if dispatch == DISPATCH_H3_CONDITIONING:
        capable = False
        reason = REASON_H3_CONDITIONING
    elif not has_lm_head and not has_tied_embedding:
        capable = False
        reason = REASON_NO_OUTPUT_PROJECTION
    else:
        capable = True
        reason = REASON_CAPABLE if has_lm_head else REASON_CAPABLE_TIED
    return {
        'schema': CAPABILITY_SCHEMA,
        'path': str(target),
        'file_bytes': target.stat().st_size,
        'tensor_count': len(keys),
        'layer_count': len(layers),
        'layer_max': max(layers) if layers else None,
        'has_lm_head': has_lm_head,
        'has_tied_embedding': has_tied_embedding,
        'comfy_dispatch': dispatch,
        'text_generation_capable': capable,
        'reason': reason,
        'probe_scope': 'SAFETENSORS_HEADER_ONLY_NO_TENSOR_LOAD',
    }


def assert_text_generation_capable(path):
    """Return the probe report, or refuse a weight that cannot generate text."""
    report = probe_text_generation_capability(path)
    if not report['text_generation_capable']:
        raise WeightCapabilityError(
            'WEIGHT_NOT_TEXT_GENERATION_CAPABLE: %s: %s' %
            (report['path'], report['reason']))
    return report


def main(argv=None):
    import argparse
    import sys

    parser = argparse.ArgumentParser(
        description='Probe ComfyUI text encoder weights for text generation '
                    'capability. Reads safetensors headers only.')
    parser.add_argument('paths', nargs='+')
    arguments = parser.parse_args(argv)
    reports = []
    for path in arguments.paths:
        try:
            reports.append(probe_text_generation_capability(path))
        except WeightCapabilityError as error:
            reports.append({'schema': CAPABILITY_SCHEMA, 'path': str(path),
                            'text_generation_capable': False,
                            'reason': str(error)})
    print(json.dumps(reports, ensure_ascii=False, indent=1))
    return 0 if all(report.get('text_generation_capable')
                    for report in reports) else 2


if __name__ == '__main__':
    raise SystemExit(main())
