"""CPU-only tests for MiniMax H3 native video binding in the ReaVideo owner.

The tokenizer under test is extracted from the installed Comfy source. Only
its text-token base and tensor concatenation are stubbed; the MiniMax class
body and token binding logic are the installed source. No model, Comfy server,
GPU, network, or plugin installation is used.
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import types

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
PLUGIN = HERE.parent / "candidate" / "ComfyUI-ReaVideoBreakdown"
MINIMAX_SOURCE = Path(os.environ.get(
    "LVW_MINIMAX_TOKENIZER",
    "/mnt/c/ComfyUI-aki-v2/ComfyUI/comfy/text_encoders/minimax.py"))
EXPECTED_MINIMAX_SHA256 = "46683b1cc6fba3ab8aaa181ea1d5cffc991502e0a32a383b9a4fa47188b632ad"


class FakeTensor:
    def __init__(self, array):
        self.array = np.asarray(array)

    def __getitem__(self, item):
        return FakeTensor(self.array[item])

    def detach(self):
        return self

    def cpu(self):
        return self

    def float(self):
        return self

    def numpy(self):
        return self.array

    @property
    def shape(self):
        return self.array.shape


torch_stub = types.ModuleType("torch")
torch_stub.from_numpy = lambda array: FakeTensor(array)
torch_stub.cat = lambda tensors, dim=0: FakeTensor(
    np.concatenate([item.array if isinstance(item, FakeTensor) else np.asarray(item)
                    for item in tensors], axis=dim))
sys.modules["torch"] = torch_stub

cv2_stub = types.ModuleType("cv2")
cv2_stub.INTER_AREA = 3
cv2_stub.resize = lambda image, size, interpolation=None: np.resize(
    image, (size[1], size[0], image.shape[2]))
sys.modules["cv2"] = cv2_stub


def load_real_minimax_tokenizer():
    source_bytes = MINIMAX_SOURCE.read_bytes()
    assert hashlib.sha256(source_bytes).hexdigest() == EXPECTED_MINIMAX_SHA256
    tree = ast.parse(source_bytes.decode("utf-8"))
    class_node = next(node for node in tree.body
                      if isinstance(node, ast.ClassDef) and node.name == "MiniMaxH3Tokenizer")

    class BaseTokenizer:
        pass

    namespace = {"comfy": types.SimpleNamespace(
        sd1_clip=types.SimpleNamespace(SD1Tokenizer=BaseTokenizer)),
        "torch": torch_stub, "VISION_START": 151652, "VISION_END": 151653,
        "MiniMaxQwenSDTokenizer": object, "__builtins__": __builtins__}
    exec(compile(ast.Module(body=[class_node], type_ignores=[]), str(MINIMAX_SOURCE), "exec"), namespace)
    tokenizer = object.__new__(namespace["MiniMaxH3Tokenizer"])

    class TextTokenizer:
        def tokenize_with_weights(self, text, **kwargs):
            # Each source add_text call is retained as one sentinel token. This
            # makes the tokenizer's exact time-label order inspectable.
            return [[("TEXT:" + text, 1.0)]]

    tokenizer.clip = "qwen3vl_32b"
    tokenizer.qwen3vl_32b = TextTokenizer()
    return tokenizer


class FakeClip:
    def __init__(self):
        self.tokenizer = load_real_minimax_tokenizer()
        self.calls = []
        self.generated = 0

    def tokenize(self, prompt, **kwargs):
        self.calls.append({"prompt": prompt, "kwargs": kwargs})
        return self.tokenizer.tokenize_with_weights(prompt, **kwargs)

    def generate(self, tokens, **kwargs):
        self.generated += 1
        return [1]

    def decode(self, ids):
        return json.dumps({"description": "visible", "video_prompt": "prompt",
                           "made_of": "live_action"})


def load_candidate_vlm():
    spec = importlib.util.spec_from_file_location("minimax_candidate_vlm",
                                                  PLUGIN / "rea_clip" / "vlm.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


vlm = load_candidate_vlm()


def frames(count):
    return [np.full((8, 8, 3), (index + 1) / 10, dtype=np.float32)
            for index in range(count)]


_DEFAULT_TIMES = object()


def run(clip, count=4, times=_DEFAULT_TIMES, mode="minimax_native_video"):
    values = ([index * 0.13 for index in range(count)]
              if times is _DEFAULT_TIMES else times)
    duration = max(values, default=0.1) + 0.01 if values is not None else 1.0
    return vlm.read_shot(clip, frames(count), duration, {"camera": "static"},
                         lang="en", max_length=128, max_frames=16, max_side=512,
                         input_mode=mode, frame_times_seconds=values,
                         analysis_fps=8.0)


def _video_blocks(tokens):
    return [item[0] for item in tokens["qwen3vl_32b"][0]
            if isinstance(item[0], dict) and item[0].get("minimax_video_block") is True]


def test_h3_receives_native_minimax_video_items_and_exact_frame_pairs_with_time_anchors():
    clip = FakeClip()
    record = run(clip, 4, [0.0, 0.13, 0.50, 0.77])
    call = clip.calls[0]
    assert "videos" not in call["kwargs"] and "images" not in call["kwargs"]
    assert call["kwargs"]["minimax_ref_items"][0]["type"] == "video"
    assert call["kwargs"]["minimax_ref_items"][0]["timestamps"] == [0.0, 0.13, 0.50, 0.77]
    blocks = _video_blocks(clip.tokenizer.tokenize_with_weights(
        "", minimax_ref_items=call["kwargs"]["minimax_ref_items"]))
    assert len(blocks) == 2
    assert np.array_equal(blocks[0]["data"].array,
                          np.stack([frames(4)[0], frames(4)[1]]))
    assert np.array_equal(blocks[1]["data"].array,
                          np.stack([frames(4)[2], frames(4)[3]]))
    tokens = clip.tokenize("", minimax_ref_items=call["kwargs"]["minimax_ref_items"])
    text = [item[0] for item in tokens["qwen3vl_32b"][0] if isinstance(item[0], str)]
    assert "TEXT:<0.1 seconds>" in text
    assert "TEXT:<0.6 seconds>" in text
    assert clip.generated == 1
    assert record["reader_input"]["mode"] == "minimax_native_video"
    assert record["reader_input"]["sent_as"] == "minimax_ref_items_video"
    assert record["reader_input"]["native_temporal_pair_count"] == 2
    assert record["reader_input"]["frame_binding_count"] == 2
    assert record["reader_input"]["frame_binding_unit"] == "minimax_temporal_frame_pairs"
    assert record["reader_input"]["analysis_copy_fps"] == 8.0
    assert record["reader_input"]["frame_times_seconds"] == [0.0, 0.13, 0.5, 0.77]
    assert record["reader_input"]["native_pair_midpoint_seconds"] == pytest.approx([0.065, 0.635])
    assert record["reader_input"]["native_time_contract"] == "analysis_copy_frame_pair_midpoints_not_source_pts"


def test_odd_frame_count_is_padded_only_by_mini_max_and_recorded():
    clip = FakeClip()
    record = run(clip, 3, [0.0, 0.13, 0.5])
    blocks = _video_blocks(clip.calls and clip.tokenize(
        "", minimax_ref_items=clip.calls[0]["kwargs"]["minimax_ref_items"]))
    assert len(blocks) == 2
    assert np.array_equal(blocks[1]["data"].array,
                          np.stack([frames(3)[2], frames(3)[2]]))
    assert record["reader_input"]["native_odd_frame_padding"] is True
    assert record["reader_input"]["native_temporal_pair_count"] == 2


@pytest.mark.parametrize("bad_times", [None, [], [0.1], [0.0, 0.2, 0.1],
                                         [0.0, float("nan"), 0.2], [0.0, -0.1, 0.2]])
def test_missing_or_invalid_time_anchors_refuse_before_tokenize_or_generate(bad_times):
    clip = FakeClip()
    with pytest.raises(ValueError):
        run(clip, 3, bad_times)
    assert clip.calls == []
    assert clip.generated == 0


def test_non_minimax_tokenizer_is_refused_without_images_or_legacy_fallback():
    class WrongClip(FakeClip):
        def tokenize(self, prompt, **kwargs):
            self.calls.append({"prompt": prompt, "kwargs": kwargs})
            raise TypeError("minimax_ref_items unsupported")

    clip = WrongClip()
    with pytest.raises(RuntimeError, match="MINIMAX_NATIVE_VIDEO_TOKENIZE_TYPE_ERROR"):
        run(clip, 2, [0.0, 0.13])
    assert len(clip.calls) == 1
    assert "videos" not in clip.calls[0]["kwargs"]
    assert "images" not in clip.calls[0]["kwargs"]
    assert clip.generated == 0


@pytest.mark.parametrize("damage", ["drop", "reverse"])
def test_missing_or_reordered_video_frame_binding_refuses_before_generate(damage):
    class DamagedClip(FakeClip):
        def tokenize(self, prompt, **kwargs):
            tokens = super().tokenize(prompt, **kwargs)
            entries = tokens["qwen3vl_32b"][0]
            indices = [index for index, item in enumerate(entries)
                       if isinstance(item[0], dict)
                       and item[0].get("minimax_video_block") is True]
            if damage == "drop":
                del entries[indices[-1]]
            else:
                entries[indices[0]], entries[indices[1]] = entries[indices[1]], entries[indices[0]]
            return tokens

    clip = DamagedClip()
    with pytest.raises(RuntimeError, match="MINIMAX_VIDEO_BINDING"):
        run(clip, 4, [0.0, 0.13, 0.5, 0.77])
    assert clip.generated == 0


def test_h3_candidate_workflows_pin_model_and_native_video_reader():
    workflows = HERE.parent / "candidate" / "lvw" / "backend" / "app" / "workflows"
    image = json.loads((workflows / "image.json").read_text(encoding="utf-8"))
    video = json.loads((workflows / "video.json").read_text(encoding="utf-8"))
    model = "qwen3vl_32b_heretic_minimax_h3_nvfp4.safetensors"
    assert image["3"]["inputs"]["clip_name"] == model
    assert video["3"]["inputs"]["clip_name"] == model
    assert image["3"]["inputs"]["type"] == video["3"]["inputs"]["type"] == "minimax"
    assert video["4"]["inputs"]["reader_input_mode"] == "minimax_native_video"


def test_empty_frame_array_never_generates():
    clip = FakeClip()
    with pytest.raises(ValueError):
        run(clip, 0, [])
    assert clip.generated == 0

