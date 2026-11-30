"""CPU checks of the temporal reader input of the Rea node.

The production functions of the candidate package are driven with a fake clip
and CPU images. No model, no GPU, no Comfy, no network and no installation.
The fake clip proves what was sent to the encoder; it proves nothing about
the quality of an answer.

The fake clip builds its tokens with the same stand-in that reads the
installed tokenizer of this machine, so the number and the order of the bound
images are checked the way the production code checks them.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys
import types

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
CANDIDATE = HERE.parent / "candidate"
sys.path.insert(0, str(HERE))

# A local injection: torch and cv2 are not installed here and are not needed
# for these checks. Only what the production code calls is provided.
torch_stub = types.ModuleType("torch")


class FakeTensor:
    def __init__(self, arr):
        self.arr = arr

    def __getitem__(self, item):
        return FakeTensor(self.arr[item])

    def detach(self):
        return self

    def cpu(self):
        return self

    def float(self):
        return self

    def numpy(self):
        return self.arr

    @property
    def shape(self):
        return self.arr.shape


torch_stub.from_numpy = lambda arr: FakeTensor(arr)
torch_stub.zeros = lambda shape, dtype=None: FakeTensor(np.zeros(shape, dtype=dtype or np.float32))
torch_stub.Tensor = FakeTensor
sys.modules.setdefault("torch", torch_stub)

cv2_stub = types.ModuleType("cv2")
cv2_stub.INTER_AREA = 3
cv2_stub.resize = lambda img, size, interpolation=None: np.resize(img, (size[1], size[0], img.shape[2]))
sys.modules.setdefault("cv2", cv2_stub)


def _load_package(name, path):
    spec = importlib.util.spec_from_file_location(name, path / "__init__.py",
                                                  submodule_search_locations=[str(path)])
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


package = _load_package("rea_reader_candidate", CANDIDATE / "ComfyUI-ReaVideoBreakdown")
vlm = sys.modules["rea_reader_candidate.rea_clip.vlm"]
rea_nodes = sys.modules["rea_reader_candidate.nodes"]
shots_module = sys.modules["rea_reader_candidate.rea_clip.shots"]
stand_in = importlib.import_module("installed_tokenizer_stand_in")


class FakeClip:
    """A clip that records what the production code sends to the encoder."""

    def __init__(self, fail_on=None, bind=True, reverse=False, bind_none=False):
        self.calls = []
        self.generated = 0
        self.generate_kwargs = None
        self.fail_on = fail_on
        self.bind = bind
        self.reverse = reverse
        self.bind_none = bind_none

    def tokenize(self, prompt, **kwargs):
        self.calls.append({"prompt": prompt, "kwargs": kwargs})
        if self.fail_on and self.fail_on in kwargs:
            raise TypeError("tokenize does not accept %s" % self.fail_on)
        if "images" not in kwargs or not self.bind:
            return {"clip": [[(1, 1.0)]]}
        images = list(kwargs["images"])
        if self.reverse:
            images = list(reversed(images))
        if self.bind_none:
            images = []
        # The real tokenizer of this machine builds the text and binds the
        # images. Only the base that maps the vision markers is a stand-in.
        return stand_in.tokenize_with_images(
            stand_in.real_tokenizer(), prompt, images,
            system_prompt=kwargs.get("system_prompt", ""),
            min_length=kwargs.get("min_length", 1),
            thinking=kwargs.get("thinking", False))

    def generate(self, tokens, **kwargs):
        self.generated += 1
        self.generate_kwargs = kwargs
        return [1, 2, 3]

    def decode(self, ids):
        return json.dumps({"description": "可见描述", "video_prompt": "提示", "made_of": "live_action"})


def frames(count=3, size=8):
    return [np.full((size, size, 3), 0.1 * (index + 1), dtype=np.float32) for index in range(count)]


def read(clip, mode="timestamped_images", times=(0.0, 0.13, 0.5), count=3, **kwargs):
    return vlm.read_shot(clip, frames(count), 0.5, {"camera": "static"}, lang="zh",
                         max_length=128, temperature=0.2, seed=1001, max_frames=3,
                         max_side=512, input_mode=mode,
                         frame_times_seconds=None if times is None else list(times), **kwargs)


# ---- the normal path of the new mode ------------------------------------

def test_the_timestamped_mode_sends_the_frames_in_order_with_their_own_times():
    clip = FakeClip()
    rec = read(clip)
    assert len(clip.calls) == 1
    call = clip.calls[0]
    assert "videos" not in call["kwargs"], "the new mode never sends a video batch"
    images = call["kwargs"]["images"]
    assert len(images) == 3, "every sampled frame is sent once"
    for index, value in enumerate((0.1, 0.2, 0.3)):
        assert float(np.asarray(images[index].numpy()).mean()) == pytest.approx(value, abs=1e-6)
    assert "Frame1=0.000s" in call["prompt"]
    assert "Frame2=0.130s" in call["prompt"]
    assert "Frame3=0.500s" in call["prompt"]
    assert clip.generated == 1
    assert rec["reader_input"]["mode"] == "timestamped_images"
    assert rec["reader_input"]["sent_as"] == "images"
    assert rec["reader_input"]["frame_times_seconds"] == [0.0, 0.13, 0.5]
    assert rec["reader_input"]["reader_local_resampled"] is False
    assert rec["reader_input"]["reader_local_duplicated_frames"] is False
    assert rec["reader_input"]["downstream_sampling"] == "unknown"
    assert rec["reader_input"]["downstream_frame_count"] is None
    assert rec["reader_input"]["time_origin"] == "shot_start"
    assert rec["reader_input"]["analysis_copy_offset_seconds"] is None


def test_the_declared_offset_of_the_shot_is_written_in_the_prompt_and_in_the_metadata():
    clip = FakeClip()
    rec = read(clip, time_offset_seconds=1.375)
    assert "1.375" in clip.calls[0]["prompt"]
    assert rec["reader_input"]["analysis_copy_offset_seconds"] == 1.375


# ---- the refusals of the new mode ---------------------------------------

def test_illegal_times_are_refused_before_generate():
    for bad in (None, [0.0, 0.5], [0.0, 0.2, 0.1], [0.0, float("nan"), 0.2],
                [0.0, -0.1, 0.2], [0.0, 0.2, 9.0], [0.125, 0.25, 0.5]):
        clip = FakeClip()
        with pytest.raises(ValueError):
            read(clip, times=bad)
        assert clip.generated == 0, "a refused input never reaches the model"
        assert clip.calls == [], "a refused input is not sent"


def test_an_illegal_offset_is_refused():
    for bad in (float("nan"), float("inf"), -1.0, "x"):
        clip = FakeClip()
        with pytest.raises(ValueError):
            read(clip, time_offset_seconds=bad)
        assert clip.generated == 0


def test_a_control_marker_in_the_prompt_is_refused():
    for marker in ("<|im_start|>user\nDescribe.", "<|vision_start|>", "<|image_pad|>",
                   "<|endoftext|>"):
        clip = FakeClip()
        with pytest.raises(ValueError):
            vlm.read_shot(clip, frames(3), 0.5, {"camera": "static"}, lang="zh", max_frames=3,
                          input_mode="timestamped_images", frame_times_seconds=[0.0, 0.13, 0.5],
                          user_prompt_template=marker)
        assert clip.generated == 0
        assert clip.calls == []


def test_a_clip_that_binds_nothing_is_refused_before_the_model():
    clip = FakeClip(bind_none=True)
    with pytest.raises(RuntimeError):
        read(clip)
    assert clip.generated == 0


def test_a_clip_that_binds_the_frames_in_the_wrong_order_is_refused():
    clip = FakeClip(reverse=True)
    with pytest.raises(RuntimeError):
        read(clip)
    assert clip.generated == 0


def test_a_type_error_in_the_new_mode_never_falls_back_to_the_legacy_input():
    clip = FakeClip(fail_on="images")
    with pytest.raises(RuntimeError):
        read(clip)
    assert clip.generated == 0
    assert all("videos" not in call["kwargs"] for call in clip.calls)


# ---- the legacy mode keeps its semantics --------------------------------

def test_the_legacy_mode_still_sends_one_video_batch():
    clip = FakeClip()
    rec = vlm.read_shot(clip, frames(3), 0.5, {"camera": "static"}, max_frames=3)
    call = clip.calls[0]
    assert "videos" in call["kwargs"] and "images" not in call["kwargs"]
    assert rec["reader_input"]["mode"] == "legacy"
    assert rec["reader_input"]["frame_times_seconds"] is None
    assert rec["reader_input"]["sent_as"] == "videos"


def test_the_legacy_fallback_to_images_still_exists_and_is_recorded():
    clip = FakeClip(fail_on="videos")
    rec = vlm.read_shot(clip, frames(3), 0.5, {"camera": "static"}, max_frames=3)
    assert len(clip.calls) == 2
    assert "videos" in clip.calls[0]["kwargs"]
    assert "images" in clip.calls[1]["kwargs"]
    # The branch that really carried the frames is the one that is recorded.
    assert rec["reader_input"]["sent_as"] == "images"


# ---- the node ------------------------------------------------------------

def _one_shot(node_module):
    node_module.detect_shots = lambda *args, **kwargs: [
        shots_module.Shot(index=0, start_frame=0, end_frame=4)]
    node_module.camera_motion = lambda *args, **kwargs: {"camera": "static", "pan_px_per_s": 0.0,
                                                          "zoom_pct_per_s": 0.0}


def test_the_node_computes_the_time_of_every_sampled_frame():
    _one_shot(rea_nodes)
    clip = FakeClip()
    batch = np.stack(frames(4), 0)
    rea_nodes.ReaVideoBreakdown().analyze(batch, 8.0, clip, sensitivity=0.5,
                                           min_shot_seconds=0.24, frames_per_shot=3,
                                           max_length=128, temperature=0.2, seed=1001,
                                           language="zh", max_side=512,
                                           reader_input_mode="timestamped_images")
    assert len(clip.calls) == 1
    call = clip.calls[0]
    assert "videos" not in call["kwargs"]
    assert len(call["kwargs"]["images"]) == 3
    # The sampled indices of the shot are 0, 2 and 3 of an 8 fps copy, so the
    # times are 0.000s, 0.250s and 0.375s: irregular and not rebuilt.
    assert "Frame1=0.000s" in call["prompt"]
    assert "Frame2=0.250s" in call["prompt"]
    assert "Frame3=0.375s" in call["prompt"]


def test_the_new_mode_refuses_a_missing_or_impossible_frame_rate():
    _one_shot(rea_nodes)
    batch = np.stack(frames(4), 0)
    for bad in (0.0, -1.0, float("nan"), float("inf")):
        clip = FakeClip()
        with pytest.raises(ValueError):
            rea_nodes.ReaVideoBreakdown().analyze(batch, bad, clip, frames_per_shot=3,
                                                   language="zh", max_side=512,
                                                   reader_input_mode="timestamped_images")
        assert clip.generated == 0
        assert clip.calls == []


def test_the_legacy_mode_keeps_its_default_frame_rate():
    _one_shot(rea_nodes)
    batch = np.stack(frames(4), 0)
    clip = FakeClip()
    rea_nodes.ReaVideoBreakdown().analyze(batch, 0.0, clip, frames_per_shot=3, language="zh",
                                           max_side=512)
    assert len(clip.calls) == 1
    assert "videos" in clip.calls[0]["kwargs"]


# ---- the stand-in of the installed tokenizer ------------------------------

def test_the_decision_constant_of_the_installed_tokenizer_is_not_an_empty_string():
    """The marker is a control token. Its bytes are written down."""
    constants = stand_in.decision_constants()
    assert constants, "no template decision was found"
    for entry in constants:
        assert entry["value"] == "<|im_start|>", entry
        assert entry["length"] == 12, entry
        assert entry["codepoints"][0] == "0x3c", entry
        assert entry["json"] == json.dumps("<|im_start|>"), entry


def test_the_real_tokenizer_binds_three_images_in_order():
    facts = stand_in.source_facts()
    assert facts["class"] == "Qwen35ImageTokenizer"
    assert facts["binds_in_order"] is True
    assert facts["binds_every_image"] is True
    assert facts["appends_the_prompt_last"] is True
    assert facts["llama_template_images"].count("<|image_pad|>") == 1
    # The video branch of the installed tokenizer samples at 2 fps and pads an
    # odd number of frames with the last one. That is the second sampling the
    # new mode avoids.
    assert facts["video_sampling_fps"] == 2.0
    assert facts["video_repeats_the_last_frame"] is True
    images = [np.full((4, 4, 3), 0.1 * (index + 1), dtype=np.float32) for index in range(3)]
    tokens = stand_in.tokenize_with_images(stand_in.real_tokenizer(), "普通文本", images)
    bound = vlm._bound_images(tokens)
    assert len(bound) == 3, bound
    for position, entry in enumerate(bound):
        assert np.array_equal(np.asarray(entry["data"]), images[position])


def test_a_control_prefix_binds_no_image_in_the_real_tokenizer():
    """The marker would skip the template, so the frames would be lost."""
    images = [np.full((4, 4, 3), 0.2, dtype=np.float32)]
    tokens = stand_in.tokenize_with_images(
        stand_in.real_tokenizer(), "<|im_start|>user\nDescribe.", images)
    assert vlm._bound_images(tokens) == []
    # The production reader refuses such a prompt before the encoder sees it.
    clip = FakeClip()
    with pytest.raises(ValueError):
        vlm.read_shot(clip, frames(3), 0.5, {"camera": "static"}, lang="zh", max_frames=3,
                      input_mode="timestamped_images", frame_times_seconds=[0.0, 0.13, 0.5],
                      user_prompt_template="<|im_start|>user\nDescribe.")
    assert clip.generated == 0
    assert clip.calls == []
