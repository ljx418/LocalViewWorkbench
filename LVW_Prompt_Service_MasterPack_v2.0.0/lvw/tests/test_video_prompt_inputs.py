"""H3 native video reader contract and optional prompt override checks.

这些用例核对的是「生产图里到底送了什么」和「能力不足时是否在提交前拒绝」。
它们**不是**模型语义准确率测试：没有真实推理，没有 A/B，也没有准确率结论。
"""
from __future__ import annotations

import json
from pathlib import Path

from app import engine_preview
from app.engine_preview import (
    PROMPT_INPUT_UNSUPPORTED, prompt_input_state, reader_input_mode_state, workflow_digest,
)

from test_engine_preview import (
    FakeComfy, LEGACY_MODEL_FILE_NAME, client_for, image_history, make_root, object_info,
    submit_preview, upload, upload_video, video_history_for, wait_terminal,
)

# The retired H3 graph and the primary Qwen3.5-9B graph. The V0-LU route
# runs the primary profile; the retired profile stays bound and auditable but
# is never the default and never an automatic fallback.
RETIRED_PROFILE = engine_preview.LEGACY_PROFILE_ID
PRIMARY_PROFILE = engine_preview.PROFILE_ID
VIDEO_GRAPH = Path(engine_preview.WORKFLOW_DIR) / "video.json"
PRIMARY_VIDEO_GRAPH = Path(engine_preview.WORKFLOW_DIR) / "legacy_qwen35" / "video.json"
IMAGE_GRAPH = Path(engine_preview.WORKFLOW_DIR) / "image.json"

def video_node_inputs() -> dict:
    return json.loads(VIDEO_GRAPH.read_text(encoding="utf-8"))["4"]["inputs"]


def unpatched_object_info() -> dict:
    """The plugin has the native H3 reader mode but no optional overrides."""
    info = object_info()
    info["ReaVideoBreakdown"]["input"]["optional"].pop("system_prompt", None)
    info["ReaVideoBreakdown"]["input"]["optional"].pop("user_prompt_template", None)
    return info


# ---- P01 · the graph follows the user's native Comfy video route ----------

def test_the_primary_video_graph_uses_the_timestamped_images_reader():
    inputs = json.loads(PRIMARY_VIDEO_GRAPH.read_text(encoding="utf-8"))["4"]["inputs"]
    assert inputs["reader_input_mode"] == "timestamped_images"
    assert "system_prompt" in inputs
    assert "user_prompt_template" in inputs
    assert inputs["frames_per_shot"] == 3
    assert inputs["min_shot_seconds"] == 0.24
    assert inputs["sensitivity"] == 0.5
    assert inputs["max_length"] == 2048
    assert inputs["temperature"] == 0.2
    assert inputs["language"] == "zh"
    # The graph file is the single authority and it is hash bound.
    assert workflow_digest("video", PRIMARY_PROFILE) == engine_preview.file_sha256(PRIMARY_VIDEO_GRAPH)


def test_the_retired_h3_video_graph_keeps_the_native_video_frames():
    inputs = video_node_inputs()
    assert "system_prompt" not in inputs
    assert "user_prompt_template" not in inputs
    assert inputs["reader_input_mode"] == "minimax_native_video"
    assert inputs["frames_per_shot"] == 3
    assert inputs["min_shot_seconds"] == 0.24
    assert inputs["sensitivity"] == 0.5
    assert inputs["max_length"] == 1024
    assert inputs["temperature"] == 0.4
    # The graph file is the single authority and it is hash bound.
    assert workflow_digest("video", RETIRED_PROFILE) == engine_preview.file_sha256(VIDEO_GRAPH)


def test_the_submitted_primary_video_graph_uses_the_timestamped_reader(tmp_path):
    """The default request binds the timestamped reader of the primary graph."""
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
    assert submitted["system_prompt"].startswith("你是视觉观察记录员")
    assert submitted["user_prompt_template"].startswith("本镜头时长")
    assert submitted["frames_per_shot"] == 3
    assert submitted["max_side"] == 512
    assert submitted["max_length"] == 2048
    assert submitted["temperature"] == 0.2
    assert submitted["seed"] == 1001
    assert submitted["language"] == "zh"


def test_the_retired_h3_profile_submits_the_minimax_native_reader(tmp_path):
    """The submitted graph of the retired profile selects the H3 reader mode."""
    root = make_root(tmp_path)
    comfy = FakeComfy(info=object_info(model=LEGACY_MODEL_FILE_NAME))
    comfy.history_value = video_history_for(comfy, root / "output")
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload_video(client, tmp_path)
        created = submit_preview(client, media["id"], profile_id=RETIRED_PROFILE).json()["data"]
        data = wait_terminal(client, created["id"])
        assert data["phase"] == "succeeded", data
    submitted = comfy.submissions[0]["4"]["inputs"]
    assert "system_prompt" not in submitted
    assert "user_prompt_template" not in submitted
    assert submitted["reader_input_mode"] == "minimax_native_video"
    assert submitted["frames_per_shot"] == 3
    assert submitted["max_side"] == 512
    assert submitted["max_length"] == 1024
    assert submitted["temperature"] == 0.4
    assert submitted["seed"] == 1001
    assert submitted["language"] == "en"


# ---- WFP-M1 · the capability gate is the same in every owner ---------------

def test_the_retired_route_does_not_require_optional_prompt_overrides(tmp_path):
    root = make_root(tmp_path)
    info = unpatched_object_info()
    info["CLIPLoader"]["input"]["required"]["clip_name"] = [[LEGACY_MODEL_FILE_NAME]]
    comfy = FakeComfy(info=info)
    comfy.history_value = video_history_for(comfy, root / "output")
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload_video(client, tmp_path)
        created = submit_preview(client, media["id"], profile_id=RETIRED_PROFILE)
        assert created.status_code == 202, created.text
        data = wait_terminal(client, created.json()["data"]["id"])
        assert data["phase"] == "succeeded", data
    assert len(comfy.submissions) == 1


def test_the_primary_route_refuses_a_plugin_without_the_prompt_overrides(tmp_path):
    """The primary graph sends prompt overrides, so an unpatched plugin is refused."""
    root = make_root(tmp_path)
    comfy = FakeComfy(info=unpatched_object_info())
    comfy.history_value = video_history_for(comfy, root / "output")
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload_video(client, tmp_path)
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
    assert data["phase"] == "failed", data
    assert data["error"]["code"] == "PROMPT_INPUT_UNSUPPORTED"
    # Nothing was submitted to the shared Comfy.
    assert not comfy.submissions


def test_the_primary_video_readiness_requires_the_optional_prompt_fields(tmp_path):
    root = make_root(tmp_path)
    comfy = FakeComfy(info=unpatched_object_info())
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        data = client.get("/api/v1/engine-previews/status").json()["data"]
    assert data["prompt_input_state"] == "unsupported"
    assert data["prompt_input_missing"] == list(engine_preview.VIDEO_PROMPT_INPUTS)
    assert data["prompt_inputs_required"] is True
    # The primary video route is not usable without the prompt overrides.
    assert data["available_by_kind"]["video"] is False
    assert data["effective_readiness"]["video"] is False
    assert data["available"] is False
    # The image path is untouched.
    assert data["available_by_kind"]["image"] is True
    assert data["effective_readiness"]["image"] is True


def test_the_public_status_reports_the_primary_route_with_the_prompt_overrides(tmp_path):
    root = make_root(tmp_path)
    comfy = FakeComfy()
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        data = client.get("/api/v1/engine-previews/status").json()["data"]
    assert data["prompt_input_state"] == "supported"
    assert data["prompt_input_missing"] == []
    assert data["prompt_inputs_required"] is True
    assert data["profile_id"] == PRIMARY_PROFILE
    assert data["available_by_kind"]["video"] is True
    assert data["effective_readiness"]["video"] is True
    assert data["effective_readiness"]["image"] is True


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


def test_malformed_optional_prompt_metadata_blocks_the_primary_route(tmp_path):
    """A prompt override the plugin cannot read is never sent silently."""
    root = make_root(tmp_path)
    info = object_info()
    info["ReaVideoBreakdown"]["input"]["optional"]["system_prompt"] = "malformed"
    comfy = FakeComfy(info=info)
    comfy.history_value = video_history_for(comfy, root / "output")
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        data = client.get("/api/v1/engine-previews/status").json()["data"]
        assert data["prompt_input_state"] == "unsupported"
        assert data["prompt_inputs_required"] is True
        assert data["available_by_kind"]["video"] is False
        assert data["effective_readiness"]["video"] is False
        # The image path is not affected by a broken video node.
        assert data["effective_readiness"]["image"] is True
        media = upload_video(client, tmp_path)
        created = submit_preview(client, media["id"]).json()["data"]
        result = wait_terminal(client, created["id"])
        assert result["phase"] == "failed", result
        assert result["error"]["code"] == "PROMPT_INPUT_UNSUPPORTED"
    assert not comfy.submissions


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


def test_prompt_capability_is_required_only_for_graphs_that_override_fields():
    graph = json.loads(VIDEO_GRAPH.read_text(encoding="utf-8"))
    assert engine_preview.workflow_uses_prompt_inputs(graph) is False
    graph["4"]["inputs"]["system_prompt"] = ""
    assert engine_preview.workflow_uses_prompt_inputs(graph) is True
    state, missing = prompt_input_state(unpatched_object_info())
    assert state == "unsupported"
    assert missing == ["system_prompt", "user_prompt_template"]


def test_prompt_capability_check_visits_every_reader_node():
    graph = {
        "4": {"class_type": "ReaVideoBreakdown", "inputs": {}},
        "5": {"class_type": "ReaVideoBreakdown",
              "inputs": {"user_prompt_template": ""}},
    }
    assert engine_preview.workflow_uses_prompt_inputs(graph) is True


# ---- the input mode of the reader ----------------------------------------


def test_the_production_video_graph_requires_minimax_native_reader_mode():
    inputs = video_node_inputs()
    assert inputs["reader_input_mode"] == "minimax_native_video"


def object_info_without_the_reader_mode():
    """The object info of a plugin that does not know the input mode."""
    info = object_info()
    info["ReaVideoBreakdown"]["input"]["optional"].pop("reader_input_mode", None)
    return info


def test_a_plugin_without_a_reader_mode_refuses_native_video_before_submit(tmp_path):
    root = make_root(tmp_path)
    comfy = FakeComfy(info=object_info_without_the_reader_mode())
    comfy.history_value = video_history_for(comfy, root / "output")
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload_video(client, tmp_path)
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
    assert data["phase"] == "failed", data
    assert data["error"]["code"] == "COMFY_READER_MODE_UNSUPPORTED"
    assert not comfy.submissions


def test_an_unreadable_reader_mode_is_reported_for_explicit_native_mode():
    info = object_info()
    info["ReaVideoBreakdown"]["input"]["optional"]["reader_input_mode"] = "not an option list"
    assert reader_input_mode_state(info, "minimax_native_video") == ("unknown", [])


def test_the_public_status_disables_video_without_minimax_native_reader_mode(tmp_path):
    root = make_root(tmp_path)
    comfy = FakeComfy(info=object_info_without_the_reader_mode())
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        data = client.get("/api/v1/engine-previews/status").json()["data"]
    assert data["available_by_kind"]["video"] is False
    assert data["effective_readiness"]["video"] is False
    assert data["available"] is False
    # The image path is untouched.
    assert data["available_by_kind"]["image"] is True
    assert data["effective_readiness"]["image"] is True


def test_the_submitted_video_graph_explicitly_binds_its_reader_mode(tmp_path):
    """The production request binds the configured reader mode explicitly."""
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
    assert submitted["frames_per_shot"] == 3
    assert submitted["max_length"] == 2048
    assert submitted["temperature"] == 0.2
    assert submitted["max_side"] == 512
    assert submitted["seed"] == 1001
