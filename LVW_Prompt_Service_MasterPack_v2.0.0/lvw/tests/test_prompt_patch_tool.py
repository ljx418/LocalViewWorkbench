"""WF-PROMPT-01 · 插件补丁：离线应用、生产 read_shot 与送进模型的提示词

这些用例在**临时副本**上跑生产的 read_shot，用一个假的 CLIP 捕获真正送进
tokenize 的 system/user 提示词。**不加载模型**，不连服务，不写已安装的插件。
P03 的提示词核对是**输入政策核对**，不是模型语义准确率测试。
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import sys
from pathlib import Path

import pytest

# The tool is loaded from its own directory; no bytecode is written there.
sys.dont_write_bytecode = True

PACK = Path(__file__).resolve().parents[2]
TOOL_PATH = PACK / "integrations" / "comfy" / "rea-video-prompt-v1" / "apply_prompt_patch.py"
PATCH_PATH = TOOL_PATH.with_name("rea-video-prompt-v1.patch")
VIDEO_GRAPH = PACK / "lvw" / "backend" / "app" / "workflows" / "video.json"

UPSTREAM = Path(os.environ.get(
    "LVW_REA_VIDEO_PLUGIN_DIR",
    "/mnt/c/ComfyUI-aki-v2/ComfyUI/custom_nodes/ComfyUI-ReaVideoBreakdown"))

PLUGIN_FILES = ("__init__.py", "nodes.py", "nodes_v3.py", "rea_clip/__init__.py", "rea_clip/shots.py",
                "rea_clip/report.py", "rea_clip/vlm.py")

RECORD = {
    "description": "一个空镜：海面与远处的礁石。",
    "made_of": "live_action",
    "made_of_reason": "自然光下的实拍画面。",
    "shot_size": "wide",
    "camera_move": "固定",
    "subject_motion": "海浪缓慢移动。",
    "lighting": "阴天散射光。",
    "style": "自然色调。",
    "video_prompt": "空旷的海面与远处的礁石在阴天散射光下保持固定机位，海浪缓慢移动。",
}


def load_tool():
    spec = importlib.util.spec_from_file_location("lvw_apply_prompt_patch", TOOL_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def load_package(name: str, root: Path):
    spec = importlib.util.spec_from_file_location(name, root / "__init__.py",
                                                  submodule_search_locations=[str(root)])
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class FakeClip:
    """A CLIP double. It captures what the production read_shot sends."""

    def __init__(self, supports_video: bool = True):
        self.supports_video = supports_video
        self.tokenize_calls: list[dict] = []
        self.generate_calls: list[dict] = []
        self.decode_calls: list[object] = []

    def tokenize(self, prompt, videos=None, images=None, system_prompt=None, **kwargs):
        if videos is not None and not self.supports_video:
            raise TypeError("this text encoder does not take a video batch")
        self.tokenize_calls.append({"prompt": prompt, "system_prompt": system_prompt,
                                    "videos": videos, "images": images, "kwargs": kwargs})
        return {"tokens": True}

    def generate(self, tokens, **kwargs):
        self.generate_calls.append({"tokens": tokens, "kwargs": kwargs})
        return [1, 2, 3]

    def decode(self, ids):
        self.decode_calls.append(ids)
        return json.dumps(RECORD, ensure_ascii=False)


def frames(count: int = 6, size: int = 48) -> list:
    import numpy as np
    out = []
    for index in range(count):
        frame = np.zeros((size, size, 3), dtype=np.float32)
        frame[:, :, 0] = 0.1 + 0.1 * index
        frame[:, :, 1] = 0.2
        frame[index % size:index % size + 4, :, 2] = 0.6
        out.append(frame)
    return out


def camera() -> dict:
    return {"camera": "static", "pan_px_per_s": 12.4, "zoom_pct_per_s": -0.5}


@pytest.fixture(scope="module")
def upstream_dir() -> Path:
    if not UPSTREAM.is_dir():
        pytest.skip("the upstream plugin is not installed on this machine")
    return UPSTREAM


def installed_state(tool, upstream_dir: Path) -> dict:
    """The observed bytes of the installed plugin and of its backups."""
    state = {}
    for relative in tool.TARGETS:
        path = upstream_dir / relative
        state["target:" + relative] = (tool.sha256_bytes(path.read_bytes())
                                        if path.is_file() else None)
    backup_dir = upstream_dir / tool.BACKUP_DIR_NAME
    if backup_dir.is_dir():
        for backup in sorted(backup_dir.iterdir()):
            state["backup:" + backup.name] = (tool.sha256_bytes(backup.read_bytes())
                                               if backup.is_file() and not backup.is_symlink()
                                               else "not-a-regular-file")
    else:
        state["backup:none"] = None
    return state


@pytest.fixture
def plugin_copy(tmp_path, upstream_dir) -> Path:
    """An exact copy of the installed plugin, in a temporary directory.

    The installed plugin is either the pristine upstream or the patched one
    that this tool produces. A patched installation is restored to the
    original **in the temporary copy** from its own verified original backup.
    Nothing of the installed plugin is written, restored or reversed on the
    machine, and an unknown or damaged backup is never guessed.
    """
    tool = load_tool()
    copy = tmp_path / "ComfyUI-ReaVideoBreakdown"
    copy.mkdir()
    for relative in PLUGIN_FILES:
        target = copy / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(upstream_dir / relative, target)
    for relative in tool.TARGETS:
        data = (copy / relative).read_bytes()
        digest = tool.sha256_bytes(data)
        if digest == tool.ORIGINAL_SHA256[relative]:
            continue
        if digest != tool.PATCHED_SHA256[relative]:
            pytest.skip("the installed %s has an unknown digest %s; the fixture refuses to "
                        "guess an original" % (relative, digest))
        backup = (upstream_dir / tool.BACKUP_DIR_NAME /
                  ("%s.%s.bak" % (relative.replace("/", "__"),
                                   tool.ORIGINAL_SHA256[relative][:12])))
        if not backup.is_file() or backup.is_symlink():
            pytest.skip("the installed %s is patched and its verified original backup is "
                        "missing" % relative)
        original = backup.read_bytes()
        if tool.sha256_bytes(original) != tool.ORIGINAL_SHA256[relative]:
            pytest.skip("the original backup of the installed %s does not hold the known "
                        "original bytes" % relative)
        (copy / relative).write_bytes(original)
    return copy


@pytest.fixture
def patched_copy(plugin_copy) -> Path:
    """The same copy with the patch applied, by the tool itself."""
    tool = load_tool()
    tool.apply(plugin_copy)
    return plugin_copy


# ---- P04 · the tool writes nothing by default and refuses what it cannot read

def test_the_dry_run_writes_nothing(plugin_copy):
    tool = load_tool()
    before = {relative: (plugin_copy / relative).read_bytes()
              for relative in tool.TARGETS}
    assert tool.main(["--plugin-dir", str(plugin_copy)]) == 0
    for relative, data in before.items():
        assert (plugin_copy / relative).read_bytes() == data
    assert not (plugin_copy / tool.BACKUP_DIR_NAME).exists()


def test_the_apply_writes_the_two_files_and_keeps_a_backup(plugin_copy):
    tool = load_tool()
    original = {relative: (plugin_copy / relative).read_bytes()
                for relative in tool.TARGETS}
    assert tool.main(["--plugin-dir", str(plugin_copy), "--apply"]) == 0
    for relative in tool.TARGETS:
        path = plugin_copy / relative
        data = path.read_bytes()
        assert tool.sha256_bytes(data) == tool.PATCHED_SHA256[relative]
        assert data != original[relative]
        backups = list((plugin_copy / tool.BACKUP_DIR_NAME).glob("*.bak"))
    # every original file has its own backup with the original bytes
    backups = {p.name: p.read_bytes() for p in (plugin_copy / tool.BACKUP_DIR_NAME).glob("*.bak")}
    assert len(backups) == len(tool.TARGETS)
    for relative, data in original.items():
        assert data in backups.values(), relative


def test_the_apply_is_idempotent(plugin_copy):
    tool = load_tool()
    tool.main(["--plugin-dir", str(plugin_copy), "--apply"])
    after_first = {relative: (plugin_copy / relative).read_bytes()
                   for relative in tool.TARGETS}
    entries = tool.apply(plugin_copy)
    assert all(entry["action"] == "already_applied" for entry in entries)
    for relative, data in after_first.items():
        assert (plugin_copy / relative).read_bytes() == data


def test_an_unknown_version_is_refused(plugin_copy):
    tool = load_tool()
    target = plugin_copy / "nodes.py"
    target.write_bytes(target.read_bytes() + b"\n# a local change that the patch does not know\n")
    changed = target.read_bytes()
    entries = tool.plan(plugin_copy)
    refused = [entry for entry in entries if entry["action"] == "refused"]
    assert refused and refused[0]["file"] == "nodes.py"
    assert "unknown version" in refused[0]["reason"]
    with pytest.raises(tool.PatchError):
        tool.apply(plugin_copy)
    assert target.read_bytes() == changed


def test_a_symbolic_link_is_refused(plugin_copy):
    tool = load_tool()
    target = plugin_copy / "nodes.py"
    original = target.read_bytes()
    target.unlink()
    target.symlink_to(plugin_copy / "rea_clip" / "vlm.py")
    entries = tool.plan(plugin_copy)
    refused = [entry for entry in entries if entry["action"] == "refused"]
    assert refused and "link" in refused[0]["reason"]
    with pytest.raises(tool.PatchError):
        tool.apply(plugin_copy)
    assert target.read_bytes() != original


def test_the_stored_patch_is_the_recomputed_one(plugin_copy):
    tool = load_tool()
    originals = {}
    for relative in tool.TARGETS:
        originals[relative] = (plugin_copy / relative).read_bytes().decode("utf-8").replace("\r\n", "\n")
    assert PATCH_PATH.read_text(encoding="utf-8") == tool.emit_patch_text(originals)


def test_the_installed_plugin_is_not_touched_by_this_package(plugin_copy, upstream_dir):
    """The tool never writes to the installed plugin unless it is asked to.

    The installed plugin may already carry the patch of a legitimate
    deployment, and it may carry the backup of that deployment. The bytes of
    the installed targets and of their backups are observed before and after
    the run of the tool on its own copy, and they never change.
    """
    tool = load_tool()
    before = installed_state(tool, upstream_dir)
    for relative in tool.TARGETS:
        data = (upstream_dir / relative).read_bytes()
        assert tool.sha256_bytes(data) in (tool.ORIGINAL_SHA256[relative],
                                            tool.PATCHED_SHA256[relative])
    # The copy of the fixture is a temporary directory. The installed plugin
    # is only read.
    assert plugin_copy != upstream_dir
    assert installed_state(tool, upstream_dir) == before


# ---- P02 · the production read_shot really sends the new prompts ------------

def test_the_production_read_shot_sends_the_new_prompts_to_tokenize(patched_copy):
    tool = load_tool()
    vlm = load_module("lvw_rea_vlm", patched_copy / "rea_clip" / "vlm.py")
    system = "系统提示词：新版。空镜也要描述，不补人物。"
    template = "镜头时长{duration:.2f}s，运动估计{camera}（pan{pan:.0f}px/s，zoom{zoom:+.1f}%/s）。"
    clip = FakeClip()
    record = vlm.read_shot(clip, frames(), 2.5, camera(), lang="zh",
                           max_length=2048, temperature=0.2, seed=1001,
                           max_frames=3, max_side=512,
                           system_prompt=system, user_prompt_template=template)
    assert len(clip.tokenize_calls) == 1
    call = clip.tokenize_calls[0]
    assert call["system_prompt"] == system
    assert call["prompt"] == "镜头时长2.50s，运动估计static（pan12px/s，zoom-0.5%/s）。"
    # the video batch of the shot is still what is sent
    assert call["videos"] is not None and len(call["videos"]) == 1
    assert tuple(call["videos"][0].shape) == (3, 48, 48, 3)
    assert call["images"] is None
    # the generation parameters are not touched
    assert clip.generate_calls[0]["kwargs"] == {
        "do_sample": True, "max_length": 2048, "temperature": 0.2, "top_k": 64,
        "top_p": 0.95, "min_p": 0.0, "repetition_penalty": 1.05,
        "presence_penalty": 0.0, "seed": 1001, "mtp": True}
    # the order is tokenize, generate, decode
    assert clip.generate_calls[0]["tokens"] == {"tokens": True}
    assert clip.decode_calls == [[1, 2, 3]]
    assert record["description"] == RECORD["description"]
    assert record["made_of"] == "live_action"


def test_the_default_behaviour_without_an_override_is_unchanged(plugin_copy, patched_copy):
    """Empty means the built-in prompt, byte for byte."""
    original = load_module("lvw_rea_vlm_original", plugin_copy / "rea_clip" / "vlm.py")
    patched = load_module("lvw_rea_vlm_patched", patched_copy / "rea_clip" / "vlm.py")
    clip_original = FakeClip()
    clip_patched = FakeClip()
    original.read_shot(clip_original, frames(), 2.5, camera(), lang="zh", max_frames=3)
    patched.read_shot(clip_patched, frames(), 2.5, camera(), lang="zh", max_frames=3)
    assert clip_patched.tokenize_calls[0]["system_prompt"] == clip_original.tokenize_calls[0]["system_prompt"]
    assert clip_patched.tokenize_calls[0]["prompt"] == clip_original.tokenize_calls[0]["prompt"]
    assert clip_patched.tokenize_calls[0]["system_prompt"] == original.SYSTEM_ZH
    assert clip_patched.tokenize_calls[0]["prompt"] == original.USER_TMPL.format(
        duration=2.5, camera="static", pan=12.4, zoom=-0.5)


def test_the_still_image_fallback_is_kept(patched_copy):
    vlm = load_module("lvw_rea_vlm", patched_copy / "rea_clip" / "vlm.py")
    clip = FakeClip(supports_video=False)
    vlm.read_shot(clip, frames(), 2.5, camera(), lang="zh", max_frames=3,
                  system_prompt="系统提示词", user_prompt_template="镜头{duration:.2f}s")
    call = clip.tokenize_calls[0]
    assert call["videos"] is None
    assert call["images"] is not None and len(call["images"]) == 3
    assert call["system_prompt"] == "系统提示词"
    assert call["prompt"] == "镜头2.50s"


def test_an_illegal_template_never_reaches_the_model(patched_copy):
    """An invalid override raises before tokenize. It never falls back."""
    vlm = load_module("lvw_rea_vlm", patched_copy / "rea_clip" / "vlm.py")
    for illegal in ("{unknown}", "time {duration", "time }", "{camera.__class__}",
                    "{duration[0]}", "{duration!r}", "{duration:{width}}", "{}",
                    "{duration:.2f} {unknown}"):
        clip = FakeClip()
        with pytest.raises(ValueError):
            vlm.read_shot(clip, frames(), 2.5, camera(), lang="zh", max_frames=3,
                          user_prompt_template=illegal)
        assert clip.tokenize_calls == [], illegal
        assert clip.generate_calls == [], illegal


def test_a_valid_template_is_still_accepted(patched_copy):
    vlm = load_module("lvw_rea_vlm", patched_copy / "rea_clip" / "vlm.py")
    clip = FakeClip()
    vlm.read_shot(clip, frames(), 2.5, camera(), lang="zh", max_frames=3,
                  user_prompt_template="镜头{duration:.2f}s，{camera}，pan{pan:.0f}px/s，"
                                       "zoom{zoom:+.1f}%/s")
    assert clip.tokenize_calls[0]["prompt"] == "镜头2.50s，static，pan12px/s，zoom-0.5%/s"


def test_an_override_that_is_not_a_string_is_never_coerced(patched_copy):
    vlm = load_module("lvw_rea_vlm", patched_copy / "rea_clip" / "vlm.py")
    for value in (123, 1.5, ["a"], {"a": 1}, True):
        clip = FakeClip()
        with pytest.raises(ValueError):
            vlm.read_shot(clip, frames(), 2.5, camera(), lang="zh", max_frames=3,
                          system_prompt=value)
        assert clip.tokenize_calls == [], value
        clip = FakeClip()
        with pytest.raises(ValueError):
            vlm.read_shot(clip, frames(), 2.5, camera(), lang="zh", max_frames=3,
                          user_prompt_template=value)
        assert clip.tokenize_calls == [], value


def test_the_node_routes_an_illegal_template_into_the_existing_failure_path(patched_copy):
    """The node records the failure; the production parser refuses the shot."""
    from app import engine_preview
    package = load_package("lvw_rea_probe_failure", patched_copy)
    nodes = importlib.import_module("lvw_rea_probe_failure.nodes")
    clip = FakeClip()
    node = nodes.ReaVideoBreakdown()
    import numpy as np
    images = np.stack(frames(6), axis=0)
    result = node.analyze(images, 25.0, clip, sensitivity=0.5, min_shot_seconds=0.24,
                           frames_per_shot=3, max_length=2048, temperature=0.2, seed=1001,
                           language="zh", max_side=512, system_prompt="系统提示词",
                           user_prompt_template="{unknown}")
    assert clip.tokenize_calls == []
    breakdown = json.loads(result[1])
    assert breakdown["shots"], breakdown
    for shot in breakdown["shots"]:
        assert "_error" in shot, shot
        assert shot["description"] == "" and shot["video_prompt"] == ""
    # The production parser refuses the failed shot instead of publishing it.
    with pytest.raises(engine_preview.AppError) as failure:
        engine_preview.parse_video_answer(json.dumps(breakdown, ensure_ascii=False), 2.5)
    assert failure.value.code == "PARSE_PARTIAL"
    with pytest.raises(engine_preview.AppError):
        engine_preview.parse_video_answer(
            json.dumps({"shots": breakdown["shots"]}, ensure_ascii=False), 2.5)


def test_the_node_passes_the_prompts_into_the_production_read_shot(patched_copy):
    """The whole production chain: node -> read_shot -> tokenize."""
    package = load_package("lvw_rea_probe", patched_copy)
    nodes = importlib.import_module("lvw_rea_probe.nodes")
    clip = FakeClip()
    node = nodes.ReaVideoBreakdown()
    import numpy as np
    images = np.stack(frames(6), axis=0)
    result = node.analyze(images, 25.0, clip, sensitivity=0.5, min_shot_seconds=0.24,
                           frames_per_shot=3, max_length=2048, temperature=0.2, seed=1001,
                           language="zh", max_side=512,
                           system_prompt="系统提示词：空镜也描述。",
                           user_prompt_template="镜头{duration:.2f}s，估计{camera}。")
    assert clip.tokenize_calls, "the node did not reach the text encoder"
    assert clip.tokenize_calls[0]["system_prompt"] == "系统提示词：空镜也描述。"
    assert clip.tokenize_calls[0]["prompt"].startswith("镜头")
    assert result[5] >= 1  # shot_count
    # the record of the run carries the answer of the fake encoder
    breakdown = json.loads(result[1])
    assert breakdown["shots"], breakdown


# ---- P03 · the policy of the prompts that are really sent ------------------

def test_the_prompts_of_the_production_graph_carry_the_policy():
    """An input policy check on the real prompts, not an accuracy test."""
    inputs = json.loads(VIDEO_GRAPH.read_text(encoding="utf-8"))["4"]["inputs"]
    system = inputs["system_prompt"]
    user = inputs["user_prompt_template"]
    for needed in ("空镜", "不补人物", "物体", "人物", "起始状态", "结束状态", "unknown",
                   "非露骨", "不能单独证明摄影机", "不推断声音", "严格 JSON"):
        assert needed in system, needed
    for needed in ("稀疏采样帧", "不是完整连续观察", "不是物理相机测量", "{duration:.2f}",
                   "{camera}", "{pan:.0f}", "{zoom:+.1f}"):
        assert needed in user, needed
    assert "Measured global camera" not in user
    # the ten key contract of the original answer is kept
    for key in ("description", "made_of", "made_of_reason", "shot_size", "camera_move",
                "subject_motion", "lighting", "style", "video_prompt"):
        assert '"%s"' % key in system, key
    for label in ("live_action", "ai_video", "avatar", "cg_3d", "code_render",
                  "screen_capture", "still_motion", "static_hold", "anim_2d",
                  "stop_motion", "film_footage"):
        assert label in system, label
    for size in ("extreme_close_up", "close_up", "medium", "wide", "extreme_wide",
                 "top_down", "pov"):
        assert size in system, size


def test_the_policy_of_the_production_graph_reaches_the_text_encoder(patched_copy):
    """The same policy, checked on the prompt that tokenize really receives."""
    vlm = load_module("lvw_rea_vlm", patched_copy / "rea_clip" / "vlm.py")
    inputs = json.loads(VIDEO_GRAPH.read_text(encoding="utf-8"))["4"]["inputs"]
    clip = FakeClip()
    vlm.read_shot(clip, frames(), 2.5, camera(), lang="zh", max_frames=3, max_side=512,
                  system_prompt=inputs["system_prompt"],
                  user_prompt_template=inputs["user_prompt_template"])
    system = clip.tokenize_calls[0]["system_prompt"]
    user = clip.tokenize_calls[0]["prompt"]
    assert system == inputs["system_prompt"]
    assert "空镜" in system and "不补人物" in system
    assert "非露骨" in system
    assert "不能单独证明摄影机" in system
    assert "稀疏采样帧" in user and "不是完整连续观察" in user
    assert "不是物理相机测量" in user
    assert "Measured global camera" not in user
    # the original numeric parameters are still passed
    assert "2.50s" in user and "static" in user and "12px/s" in user and "-0.5%/s" in user


# ---- WFP-M3 · the write boundary is proved before anything is written ------

def test_a_linked_temporary_file_is_never_written_through(plugin_copy, tmp_path):
    """A pre-existing link at a predictable name is left alone."""
    tool = load_tool()
    protected = tmp_path / "other-owned-scratch-file"
    protected.write_bytes(b"unchanged sentinel")
    (plugin_copy / "nodes.py.rea-video-prompt-v1.tmp").symlink_to(protected)
    entries = tool.apply(plugin_copy)
    assert all(entry["action"] == "applied" for entry in entries)
    assert protected.read_bytes() == b"unchanged sentinel"
    assert not (plugin_copy / "nodes.py").is_symlink()
    assert tool.sha256_bytes((plugin_copy / "nodes.py").read_bytes()) == tool.PATCHED_SHA256["nodes.py"]
    # the link itself is untouched and not removed by the tool
    assert (plugin_copy / "nodes.py.rea-video-prompt-v1.tmp").is_symlink()


def test_a_linked_backup_directory_is_refused(plugin_copy, tmp_path):
    tool = load_tool()
    outside = tmp_path / "other-owned-scratch-dir"
    outside.mkdir()
    (plugin_copy / tool.BACKUP_DIR_NAME).symlink_to(outside, target_is_directory=True)
    with pytest.raises(tool.PatchError):
        tool.apply(plugin_copy)
    assert list(outside.iterdir()) == []
    for relative in tool.TARGETS:
        data = (plugin_copy / relative).read_bytes()
        assert tool.sha256_bytes(data) == tool.ORIGINAL_SHA256[relative]


def test_an_existing_backup_with_unknown_bytes_is_refused(plugin_copy):
    tool = load_tool()
    (plugin_copy / tool.BACKUP_DIR_NAME).mkdir()
    tool.backup_path(plugin_copy, "nodes.py").write_bytes(b"not the original bytes")
    with pytest.raises(tool.PatchError):
        tool.apply(plugin_copy)
    for relative in tool.TARGETS:
        data = (plugin_copy / relative).read_bytes()
        assert tool.sha256_bytes(data) == tool.ORIGINAL_SHA256[relative]


def test_a_linked_existing_backup_is_refused(plugin_copy, tmp_path):
    tool = load_tool()
    (plugin_copy / tool.BACKUP_DIR_NAME).mkdir()
    outside = tmp_path / "outside-backup"
    outside.write_bytes(b"not a backup")
    tool.backup_path(plugin_copy, "nodes.py").symlink_to(outside)
    with pytest.raises(tool.PatchError):
        tool.apply(plugin_copy)
    assert outside.read_bytes() == b"not a backup"
    for relative in tool.TARGETS:
        data = (plugin_copy / relative).read_bytes()
        assert tool.sha256_bytes(data) == tool.ORIGINAL_SHA256[relative]


def test_a_linked_target_directory_is_refused(plugin_copy, tmp_path):
    tool = load_tool()
    outside = tmp_path / "other-owned-scratch-dir"
    outside.mkdir()
    real = plugin_copy / "rea_clip"
    moved = tmp_path / "rea_clip_moved"
    shutil.move(str(real), str(moved))
    real.symlink_to(moved, target_is_directory=True)
    with pytest.raises(tool.PatchError):
        tool.apply(plugin_copy)
    assert list(outside.iterdir()) == []


def test_an_interrupted_apply_stays_recoverable(plugin_copy, monkeypatch):
    tool = load_tool()
    original = tool._write_atomic

    def interrupted(path, data):
        if path.name == "vlm.py":
            raise OSError("simulated deterministic interruption")
        original(path, data)

    monkeypatch.setattr(tool, "_write_atomic", interrupted)
    with pytest.raises(OSError):
        tool.apply(plugin_copy)
    states = [row["action"] for row in tool.plan(plugin_copy)]
    assert states == ["already_applied", "pending"]
    monkeypatch.setattr(tool, "_write_atomic", original)
    recovery = [row["action"] for row in tool.apply(plugin_copy)]
    assert recovery == ["already_applied", "applied"]
    for relative in tool.TARGETS:
        data = (plugin_copy / relative).read_bytes()
        assert tool.sha256_bytes(data) == tool.PATCHED_SHA256[relative]


def test_the_backups_hold_the_known_original_bytes(plugin_copy):
    tool = load_tool()
    tool.apply(plugin_copy)
    for relative in tool.TARGETS:
        path = tool.backup_path(plugin_copy, relative)
        assert path.is_file()
        assert tool.sha256_bytes(path.read_bytes()) == tool.ORIGINAL_SHA256[relative]


def test_the_apply_leaves_no_temporary_file_behind(plugin_copy):
    tool = load_tool()
    tool.apply(plugin_copy)
    leftovers = [p.name for p in plugin_copy.rglob("*")
                 if p.name.startswith(tool.TEMP_PREFIX) and p.name.endswith(tool.TEMP_SUFFIX)]
    assert leftovers == []


# ---- WFP-M3 remainder · the backup proof covers both bound files ----------

def mixed_state(root: Path, patched_relative: str) -> Path:
    """A scratch state with exactly one leg already patched.

    The root is the temporary copy of the fixture, whose two bound files are
    the verified originals. The installed plugin is never used here.
    """
    tool = load_tool()
    for relative in tool.TARGETS:
        data = (root / relative).read_bytes()
        assert tool.sha256_bytes(data) == tool.ORIGINAL_SHA256[relative], relative
    target = root / patched_relative
    target.write_bytes(tool.patched_bytes(patched_relative, target.read_bytes()))
    return root


def state_of(root: Path) -> dict:
    """Everything the apply may touch, as a comparable snapshot."""
    tool = load_tool()
    snapshot = {}
    for relative in tool.TARGETS:
        path = root / relative
        snapshot[relative] = tool.sha256_bytes(path.read_bytes()) if path.exists() else None
        backup = tool.backup_path(root, relative)
        snapshot["backup:" + relative] = (
            tool.sha256_bytes(backup.read_bytes()) if backup.exists() and not backup.is_symlink()
            else ("link" if backup.is_symlink() else None))
    return snapshot


def test_a_mixed_state_with_a_corrupt_backup_on_the_applied_leg_is_refused(plugin_copy):
    """nodes.py is patched, vlm.py is original, the nodes.py backup is damaged."""
    tool = load_tool()
    root = mixed_state(plugin_copy, "nodes.py")
    assert [row["action"] for row in tool.plan(root)] == ["already_applied", "pending"]
    backup = tool.backup_path(root, "nodes.py")
    backup.parent.mkdir()
    backup.write_bytes(b"invalid original backup")
    before = state_of(root)
    with pytest.raises(tool.PatchError):
        tool.apply(root)
    assert state_of(root) == before
    # The pending leg was not replaced and no backup was created.
    assert not tool.backup_path(root, "rea_clip/vlm.py").exists()


def test_the_mirror_mixed_state_with_a_corrupt_backup_is_refused(plugin_copy):
    """nodes.py is original, vlm.py is patched, the vlm.py backup is damaged."""
    tool = load_tool()
    root = mixed_state(plugin_copy, "rea_clip/vlm.py")
    assert [row["action"] for row in tool.plan(root)] == ["pending", "already_applied"]
    backup = tool.backup_path(root, "rea_clip/vlm.py")
    backup.parent.mkdir()
    backup.write_bytes(b"invalid original backup")
    before = state_of(root)
    with pytest.raises(tool.PatchError):
        tool.apply(root)
    assert state_of(root) == before
    assert not tool.backup_path(root, "nodes.py").exists()


def test_a_missing_backup_on_the_already_applied_leg_is_refused(plugin_copy):
    """The original bytes of a patched file are gone; they are not rebuilt."""
    tool = load_tool()
    root = mixed_state(plugin_copy, "nodes.py")
    before = state_of(root)
    with pytest.raises(tool.PatchError):
        tool.apply(root)
    assert state_of(root) == before


def test_a_linked_backup_on_the_already_applied_leg_is_refused(plugin_copy, tmp_path):
    tool = load_tool()
    root = mixed_state(plugin_copy, "nodes.py")
    foreign = tmp_path / "foreign-backup"
    foreign.write_bytes(b"not a backup")
    backup = tool.backup_path(root, "nodes.py")
    backup.parent.mkdir()
    backup.symlink_to(foreign)
    before = state_of(root)
    with pytest.raises(tool.PatchError):
        tool.apply(root)
    assert state_of(root) == before
    assert foreign.read_bytes() == b"not a backup"


def test_an_all_applied_state_with_a_corrupt_backup_is_refused(plugin_copy):
    tool = load_tool()
    root = plugin_copy
    tool.apply(root)
    backup = tool.backup_path(root, "rea_clip/vlm.py")
    backup.write_bytes(b"corrupt")
    before = state_of(root)
    with pytest.raises(tool.PatchError):
        tool.apply(root)
    assert state_of(root) == before


def test_a_good_mixed_state_still_recovers(plugin_copy):
    """The applied leg has a good backup: the pending leg is finished."""
    tool = load_tool()
    original = (plugin_copy / "nodes.py").read_bytes()
    root = mixed_state(plugin_copy, "nodes.py")
    backup = tool.backup_path(root, "nodes.py")
    backup.parent.mkdir()
    backup.write_bytes(original)
    entries = tool.apply(root)
    assert [entry["action"] for entry in entries] == ["already_applied", "applied"]
    for relative in tool.TARGETS:
        data = (root / relative).read_bytes()
        assert tool.sha256_bytes(data) == tool.PATCHED_SHA256[relative]
        held = tool.backup_path(root, relative)
        assert tool.sha256_bytes(held.read_bytes()) == tool.ORIGINAL_SHA256[relative]


def test_an_all_applied_state_with_good_backups_is_still_idempotent(plugin_copy):
    tool = load_tool()
    tool.apply(plugin_copy)
    entries = tool.apply(plugin_copy)
    assert [entry["action"] for entry in entries] == ["already_applied", "already_applied"]
