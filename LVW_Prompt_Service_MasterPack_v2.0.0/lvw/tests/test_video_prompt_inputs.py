"""WF-PROMPT-01 · 固定视频图的两个提示词、能力门与图片路径

这些用例核对的是「生产图里到底送了什么」和「能力不足时是否在提交前拒绝」。
它们**不是**模型语义准确率测试：没有真实推理，没有 A/B，也没有准确率结论。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from app import engine_preview
from app.engine_preview import (
    PROMPT_INPUT_UNREADABLE, PROMPT_INPUT_UNSUPPORTED, PROMPT_INPUT_UNSUPPORTED_MESSAGE,
    VIDEO_PROMPT_INPUTS, prompt_input_state, workflow_digest,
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


def test_the_user_template_sends_no_unverified_motion_estimate():
    template = video_node_inputs()["user_prompt_template"]
    found = {name for name in PLACEHOLDER.findall(template)}
    # Only the duration of the shot is sent. The motion estimate of the
    # workflow is unverified and must not reach the model as a fact.
    assert found == {"duration"}
    for forbidden in ("{camera}", "{pan", "{zoom", "px/s", "%/s"):
        assert forbidden not in template
    # No execution, no eval, no path in the template.
    for forbidden in ("eval(", "exec(", "open(", "__", "import"):
        assert forbidden not in template


def test_the_submitted_video_graph_carries_the_prompts(tmp_path):
    """The graph that leaves the process is the one that is checked."""
    root = make_root(tmp_path)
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


# ---- WFP-M1 · the capability gate is the same in every owner ---------------

def test_a_plugin_without_the_prompt_inputs_is_refused_before_the_submission(tmp_path):
    root = make_root(tmp_path)
    comfy = FakeComfy(info=unpatched_object_info())
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload_video(client, tmp_path)
        response = submit_preview(client, media["id"])
        assert response.status_code == 503, response.text
        error = response.json()["error"]
        assert error["code"] == PROMPT_INPUT_UNSUPPORTED
        assert error["message"] == PROMPT_INPUT_UNSUPPORTED_MESSAGE
        assert "插件" in error["message"] and "补丁" in error["message"]
        assert "重载" in error["message"]
    # Nothing was submitted to Comfy.
    assert "submit" not in comfy.calls
    assert comfy.submissions == []


def test_the_public_status_does_not_advertise_an_unsupported_video(tmp_path):
    """The public owner of the readiness tells the truth about the video."""
    root = make_root(tmp_path)
    comfy = FakeComfy(info=unpatched_object_info())
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        data = client.get("/api/v1/engine-previews/status").json()["data"]
    assert data["prompt_input_state"] == "unsupported"
    assert data["prompt_input_missing"] == list(VIDEO_PROMPT_INPUTS)
    assert data["available_by_kind"]["video"] is False
    assert data["effective_readiness"]["video"] is False
    assert data["available"] is False
    assert data["reason"] == PROMPT_INPUT_UNSUPPORTED
    assert data["message"] == PROMPT_INPUT_UNSUPPORTED_MESSAGE
    # The image path is untouched.
    assert data["available_by_kind"]["image"] is True
    assert data["effective_readiness"]["image"] is True


def test_the_public_status_keeps_the_video_ready_when_the_capability_is_there(tmp_path):
    root = make_root(tmp_path)
    comfy = FakeComfy()
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        data = client.get("/api/v1/engine-previews/status").json()["data"]
    assert data["prompt_input_state"] == "supported"
    assert data["prompt_input_missing"] == []
    assert data["available_by_kind"]["video"] is True
    assert data["effective_readiness"]["video"] is True
    assert data["effective_readiness"]["image"] is True


def test_a_capability_that_is_lost_before_the_worker_stops_the_run(tmp_path):
    """The worker reads the object info again; a lost capability refuses."""
    root = make_root(tmp_path)

    class CapabilityLost(FakeComfy):
        async def object_info(self):
            self.calls.append("object_info")
            if self.calls.count("object_info") == 1:
                return object_info()
            return unpatched_object_info()

    comfy = CapabilityLost()
    comfy.history_value = video_history_for(comfy, root / "output")
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload_video(client, tmp_path)
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
    assert data["phase"] == "failed"
    assert data["error"]["code"] == PROMPT_INPUT_UNSUPPORTED
    # The graph was never sent, and the run owns no file any more.
    assert comfy.submissions == []
    assert "submit" not in comfy.calls
    assert data["cleanup_state"] == "released"
    assert data["submission_state"] == "not_sent"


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


def test_a_malformed_object_info_is_unknown_and_not_a_crash(tmp_path):
    """A broken container is an unknown capability, never an exception."""
    root = make_root(tmp_path)
    info = object_info()
    info["ReaVideoBreakdown"] = {"input": "not a container", "output": []}
    comfy = FakeComfy(info=info)
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        data = client.get("/api/v1/engine-previews/status").json()["data"]
        assert data["prompt_input_state"] == "unknown"
        assert data["available_by_kind"]["video"] is False
        assert data["effective_readiness"]["video"] is False
        assert data["reason"] == PROMPT_INPUT_UNREADABLE
        # The image path is not affected by a broken video node.
        assert data["effective_readiness"]["image"] is True
        media = upload_video(client, tmp_path)
        response = submit_preview(client, media["id"])
        assert response.status_code == 503
        assert response.json()["error"]["code"] == PROMPT_INPUT_UNREADABLE
    assert comfy.submissions == []


def test_an_unreachable_service_never_claims_a_stale_capability(tmp_path):
    """The connection is unknown, so no capability claim is made."""
    root = make_root(tmp_path)

    class Offline(FakeComfy):
        async def object_info(self):
            self.calls.append("object_info")
            raise engine_preview.AppError("ENGINE_UNAVAILABLE", "连不上", status_code=503)

    comfy = Offline()
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        data = client.get("/api/v1/engine-previews/status").json()["data"]
    assert data["prompt_input_state"] == "unknown"
    assert data["reason"] != PROMPT_INPUT_UNSUPPORTED
    assert data["service_state"] == "offline"


def test_prompt_input_state_reads_the_string_kind():
    state, missing = prompt_input_state(object_info())
    assert state == "supported"
    assert missing == []
    info = object_info()
    info["ReaVideoBreakdown"]["input"]["optional"]["system_prompt"] = ["INT", {}]
    state, missing = prompt_input_state(info)
    assert state == "unsupported"
    assert missing == ["system_prompt"]
    assert prompt_input_state({}) == ("unknown", [])
    assert prompt_input_state({"ReaVideoBreakdown": {"input": {"optional": []}}}) == ("unknown", [])


# ---- the input mode of the reader ----------------------------------------


def test_the_production_video_graph_asks_for_the_timestamped_mode():
    inputs = video_node_inputs()
    assert inputs["reader_input_mode"] == "timestamped_images"


def object_info_without_the_reader_mode():
    """The object info of a plugin that does not know the input mode."""
    info = object_info()
    info["ReaVideoBreakdown"]["input"]["optional"].pop("reader_input_mode", None)
    return info


def test_a_plugin_without_the_reader_mode_refuses_the_video(tmp_path):
    root = make_root(tmp_path)
    comfy = FakeComfy(info=object_info_without_the_reader_mode())
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload_video(client, tmp_path)
        error = submit_preview(client, media["id"]).json()["error"]
    assert error["code"] == "COMFY_READER_MODE_UNSUPPORTED", error
    assert "timestamped_images" in error["message"]
    # The legacy video batch is never used as a silent fallback.
    assert comfy.submissions == []
    assert "submit" not in comfy.calls


def test_an_unreadable_reader_mode_refuses_the_video(tmp_path):
    root = make_root(tmp_path)
    info = object_info()
    info["ReaVideoBreakdown"]["input"]["optional"]["reader_input_mode"] = "not an option list"
    comfy = FakeComfy(info=info)
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload_video(client, tmp_path)
        error = submit_preview(client, media["id"]).json()["error"]
    assert error["code"] == "COMFY_READER_MODE_UNREADABLE", error
    assert comfy.submissions == []


def test_the_public_status_does_not_advertise_a_video_the_plugin_cannot_read(tmp_path):
    root = make_root(tmp_path)
    comfy = FakeComfy(info=object_info_without_the_reader_mode())
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        data = client.get("/api/v1/engine-previews/status").json()["data"]
    assert data["available_by_kind"]["video"] is False
    assert data["effective_readiness"]["video"] is False
    assert data["available"] is False
    assert data["reason"] == "COMFY_READER_MODE_UNSUPPORTED"
    # The image path is untouched.
    assert data["available_by_kind"]["image"] is True
    assert data["effective_readiness"]["image"] is True


def test_the_submitted_video_graph_carries_the_reader_mode(tmp_path):
    """The graph that leaves the process asks for the mode of the fixed graph."""
    root = make_root(tmp_path)
    comfy = FakeComfy()
    comfy.history_value = video_history_for(comfy, root / "output")
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload_video(client, tmp_path)
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
    assert data["phase"] == "succeeded", data
    submitted = comfy.submissions[0]["4"]["inputs"]
    assert submitted["reader_input_mode"] == "timestamped_images"
    # The other parameters of the fixed graph are not touched by this package.
    assert submitted["frames_per_shot"] == 3
    assert submitted["max_side"] == 512
    assert submitted["max_length"] == 2048
    assert submitted["temperature"] == 0.2
    assert submitted["seed"] == 1001
