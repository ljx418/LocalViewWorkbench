"""WF-PROMPT-01 · 固定视频图的两个提示词、能力拒绝与图片路径

这些用例核对的是「生产图里到底送了什么」和「能力不足时是否在提交前拒绝」。
它们**不是**模型语义准确率测试：没有真实推理，没有 A/B，也没有准确率结论。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from app import engine_preview
from app.engine_preview import (
    PROMPT_INPUT_UNSUPPORTED, VIDEO_PROMPT_INPUTS, prompt_input_support, workflow_digest,
)

from test_engine_preview import (
    FakeComfy, client_for, image_history, make_root, object_info, submit_preview, upload,
    upload_video, video_history_for, wait_terminal,
)

VIDEO_GRAPH = Path(engine_preview.WORKFLOW_DIR) / "video.json"
IMAGE_GRAPH = Path(engine_preview.WORKFLOW_DIR) / "image.json"

PLACEHOLDER = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)(?::[^{}]*)?\}")


def video_node_inputs() -> dict:
    return json.loads(VIDEO_GRAPH.read_text(encoding="utf-8"))["4"]["inputs"]


def unpatched_object_info() -> dict:
    """The object info of a plugin that does not know the two prompt inputs."""
    info = object_info()
    info["ReaVideoBreakdown"] = {"input": {"required": {}, "optional": {}}, "output": []}
    return info


# ---- P01 · the production graph really carries the new prompts -------------

def test_the_production_video_graph_carries_the_two_prompts():
    inputs = video_node_inputs()
    assert inputs["system_prompt"].strip(), "the system prompt is the single authority"
    assert inputs["user_prompt_template"].strip()
    # The graph file is the single authority and it is hash bound.
    assert workflow_digest("video") == engine_preview.file_sha256(VIDEO_GRAPH)


def test_the_user_template_uses_only_the_four_known_placeholders():
    template = video_node_inputs()["user_prompt_template"]
    found = {name for name in PLACEHOLDER.findall(template)}
    assert found == {"duration", "camera", "pan", "zoom"}
    # No execution, no eval, no path in the template.
    for forbidden in ("eval(", "exec(", "open(", "__", "import"):
        assert forbidden not in template


def test_the_submitted_video_graph_carries_the_prompts(tmp_path):
    """The graph that leaves the process is the one that is checked."""
    root = Path(tmp_path) / "comfy"
    (root / "input").mkdir(parents=True)
    (root / "output").mkdir(parents=True)
    comfy = FakeComfy()
    comfy.history_value = video_history_for(comfy, root / "output")
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload_video(client, tmp_path)
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
        assert data["phase"] == "succeeded", data
    submitted = comfy.submissions[0]["4"]["inputs"]
    assert submitted["system_prompt"] == video_node_inputs()["system_prompt"]
    assert submitted["user_prompt_template"] == video_node_inputs()["user_prompt_template"]
    # The other parameters of the fixed graph are not touched by this package.
    assert submitted["frames_per_shot"] == 3
    assert submitted["max_side"] == 512
    assert submitted["max_length"] == 2048
    assert submitted["temperature"] == 0.2
    assert submitted["seed"] == 1001
    assert submitted["language"] == "zh"


# ---- P01 · a plugin without the inputs is refused before the submission -----

def test_a_plugin_without_the_prompt_inputs_is_refused_before_the_submission(tmp_path):
    root = make_root(tmp_path)
    comfy = FakeComfy(info=unpatched_object_info())
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload_video(client, tmp_path)
        response = submit_preview(client, media["id"])
        assert response.status_code == 503, response.text
        error = response.json()["error"]
        assert error["code"] == PROMPT_INPUT_UNSUPPORTED
        assert "插件" in error["message"] and "补丁" in error["message"]
        assert error["details"]["missing_inputs"] == list(VIDEO_PROMPT_INPUTS)
    # Nothing was submitted to Comfy.
    assert "submit" not in comfy.calls
    assert comfy.submissions == []


def test_the_image_path_is_not_affected_by_the_missing_prompt_inputs(tmp_path, png_bytes):
    """The image graph does not use this node, so it keeps working."""
    root = make_root(tmp_path)
    comfy = FakeComfy(info=unpatched_object_info())
    comfy.history_value = image_history()
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload(client, png_bytes, name="sample.png").json()["data"]
        response = submit_preview(client, media["id"])
        assert response.status_code == 202, response.text
    assert "submit" in comfy.calls


def test_the_status_reports_the_prompt_input_state(tmp_path):
    comfy = FakeComfy(info=unpatched_object_info())
    with client_for(tmp_path, comfy) as client:
        data = client.get("/api/v1/engine-previews/status").json()["data"]
        assert data["prompt_input_state"] == "unsupported"
        assert data["prompt_input_missing"] == list(VIDEO_PROMPT_INPUTS)
    comfy = FakeComfy()
    with client_for(tmp_path, comfy) as client:
        data = client.get("/api/v1/engine-previews/status").json()["data"]
        assert data["prompt_input_state"] == "supported"
        assert data["prompt_input_missing"] == []


def test_prompt_input_support_reads_the_string_kind():
    supported, missing = prompt_input_support(object_info())
    assert supported is True
    assert missing == []
    info = object_info()
    info["ReaVideoBreakdown"]["input"]["optional"]["system_prompt"] = ["INT", {}]
    supported, missing = prompt_input_support(info)
    assert supported is False
    assert missing == ["system_prompt"]
    assert prompt_input_support({}) == (False, list(VIDEO_PROMPT_INPUTS))
