from __future__ import annotations

import asyncio
import contextlib
from dataclasses import replace
import hashlib
import json
import shutil
import subprocess
import threading
import time
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.errors import AppError
from app.main import create_app
from app import engine_preview
from app.engine_preview import (
    EXPECTED_MODEL_SHA256, LEGACY_MODEL_FILE_NAME, LEGACY_PROFILE_ID, MODEL_FILE_NAME,
    PROFILE_ID, ComfyClient, EnginePreviewService,
    PreviewRecord, garbage_reason, parse_image_answer, parse_video_answer, queue_is_busy,
    resolve_host_path, valid_prompt_id, validate_loopback_endpoint)

# The raw answer of the real image run with prompt_id
# 2835f46b-c3bc-4cc6-9ca0-c27340477642. Source: the main tree
# reports/workflow-mvp-01/live-01/image-landscape-terminal.json. It is kept
# verbatim as a fixture of a known source; it is not a new model result and
# the recorded failure of that run is not rewritten.
REAL_IMAGE_RAW = '{\n  "observations": {\n    "主体": "连绵起伏的沙丘，表面有细腻的波纹纹理，点缀着稀疏的灌木和枯草",\n    "服饰": "无",\n    "配饰": "无",\n    "姿势": "无",\n    "环境": "沙漠景观，远处是层叠的山脉，山顶有积雪，天空中有薄云",\n    "光线与质感": "柔和的晨光或夕阳照射在沙丘上，形成温暖的色调，沙丘表面有细腻的纹理，山脉在光影下显得层次分明"\n  },\n  "camera": {\n    "景别": "广角",\n    "机位": "低角度拍摄，突出沙丘的起伏和远处的山脉",\n    "构图": "前景为沙丘，中景为稀疏植被，背景为山脉和天空，层次分明",\n    "未知焦段": "未知"\n  },\n  "positive_prompt": "沙漠景观，连绵起伏的沙丘，细腻的波纹纹理，稀疏的灌木和枯草，远处层叠的山脉，山顶有积雪，柔和的晨光或夕阳照射，温暖的色调，天空中有薄云",\n  "negative_prompt": "过度曝光，阴影过重，色彩失真，模糊不清，细节丢失",\n  "uncertainties": [\n    "具体拍摄时间（早晨还是傍晚）",\n    "沙丘的具体材质和湿度",\n    "山脉的具体名称和高度"\n  ]\n}'

IMAGE_ANSWER = json.dumps({
    "observations": ["画面中央是一只钴蓝色的立方体", "背景是浅灰色墙面"],
    "camera": {"shot": "中景", "angle": "平视"},
    "positive_prompt": "一只钴蓝色立方体居中，浅灰背景，柔和顶光",
    "negative_prompt": "blur, watermark",
    "uncertainties": ["光源方向无法确认"],
}, ensure_ascii=False)

VIDEO_ANSWER = json.dumps({
    "shots": [
        {"start": 0.0, "end": 2.0, "description": "人物抬手", "video_prompt": "人物缓慢抬手"},
        {"start": 2.0, "end": 4.0, "description": "人物放下手", "video_prompt": "人物放下手臂"},
    ],
}, ensure_ascii=False)

NODE_NAMES = ("LoadImage", "LoadVideo", "GetVideoComponents", "CLIPLoader", "TextGenerateV2",
              "ReaVideoBreakdown", "ShowText|pysssss", "SaveImage")


def object_info(model: str = MODEL_FILE_NAME, missing: tuple = ()) -> dict:
    info = {name: {"input": {"required": {}, "optional": {}}, "output": []} for name in NODE_NAMES
            if name not in missing}
    info["CLIPLoader"] = {"input": {"required": {
        "clip_name": [[model]], "type": [["minimax", "flux"]]}}, "output": ["CLIP"]}
    # The plugin of this machine carries the optional prompt inputs of the
    # fixed video graph. The refusal for a plugin without them has its own
    # test, which builds the object info without these two entries.
    if "ReaVideoBreakdown" not in missing:
        info["ReaVideoBreakdown"] = {"input": {"required": {}, "optional": {
            "system_prompt": ["STRING", {"default": "", "multiline": True}],
            "user_prompt_template": ["STRING", {"default": "", "multiline": True}],
            "reader_input_mode": [["legacy", "timestamped_images", "minimax_native_video"],
                                  {"default": "legacy"}],
        }}, "output": []}
    return info


class FakeComfy:
    """A Comfy double. It records every call so a test can prove what did not happen."""

    def __init__(self, *, history=None, queue=None, info=None, submit_error=None):
        self.calls: list[str] = []
        self.submissions: list[dict] = []
        self.info = info if info is not None else object_info()
        self.queue_value = queue if queue is not None else {"queue_running": [], "queue_pending": []}
        self.history_value = history
        self.submit_error = submit_error
        self.history_calls = 0

    async def object_info(self):
        self.calls.append("object_info")
        return self.info

    async def queue(self):
        self.calls.append("queue")
        return self.queue_value

    async def submit(self, graph):
        self.calls.append("submit")
        self.submissions.append(graph)
        if self.submit_error is not None:
            raise self.submit_error
        return {"prompt_id": "prompt-test-1"}

    async def history(self, prompt_id, timeout_seconds=None):
        self.calls.append("history")
        self.history_calls += 1
        if callable(self.history_value):
            return self.history_value(prompt_id, self.history_calls)
        return self.history_value


class FakeProvider:
    model = "gemma4:26b"

    def __init__(self):
        self.calls = 0

    async def readiness(self):
        return {"ready": True, "model": self.model, "reason": None, "loaded": False}

    async def analyze(self, image_path, *, mode, content_profile="standard", custom_guidance=""):
        self.calls += 1
        return "{}", None


class FakeRuntime:
    def __init__(self):
        self.calls = []
        self.value = {"lvw": {"state": "ready"},
                      "ollama": {"state": "stopped", "reachable": False, "model": "gemma4:26b",
                                 "model_ready": False, "model_loaded": False, "managed": False,
                                 "pid": None, "reason": "OLLAMA_UNAVAILABLE", "last_error": None},
                      "actions": {"can_start": True, "can_reset": False, "can_stop": False}}

    async def status(self):
        return self.value

    async def start(self):
        self.calls.append("start")
        return self.value

    async def reset(self):
        self.calls.append("reset")
        return self.value

    async def stop(self):
        self.calls.append("stop")
        return self.value

    async def close(self):
        return None


def image_history(text: str = IMAGE_ANSWER) -> dict:
    return {"status": {"status_str": "success"},
            "outputs": {"5": {"text": [text]}}}


def video_history(text: str = VIDEO_ANSWER, token: str = "token") -> dict:
    return {"status": {"status_str": "success"},
            "outputs": {"6": {"text": [text]},
                        "9": {"images": [{"filename": "keyframes_00001_.png",
                                          "subfolder": token, "type": "output"}]}}}


def video_history_for(comfy, output_root=None, text: str = VIDEO_ANSWER):
    """A video terminal record whose SaveImage receipt belongs to this run.

    The service writes the file behind its receipt, so the receipt can be
    verified and the file can be cleaned.
    """
    def history(prompt_id, call):
        prefix = comfy.submissions[0]["9"]["inputs"]["filename_prefix"]
        token = prefix.split("/")[0]
        if output_root is not None:
            owned = Path(output_root) / token
            owned.mkdir(parents=True, exist_ok=True)
            (owned / "keyframes_00001_.png").write_bytes(b"keyframe")
        return video_history(text, token)
    return history


def make_root(tmp_path) -> Path:
    root = tmp_path / "comfy"
    (root / "input").mkdir(parents=True)
    (root / "output").mkdir(parents=True)
    return root


def model_fixture_digests(root: Path) -> dict[str, str]:
    """Install tiny per-profile model fixtures for HTTP contract tests."""
    model_dir = root / "models" / "text_encoders"
    model_dir.mkdir(parents=True, exist_ok=True)
    digests = {}
    for profile_id, profile in engine_preview.MODEL_PROFILES.items():
        payload = ("fixture:" + profile_id).encode("utf-8")
        (model_dir / profile["model"]).write_bytes(payload)
        digests[profile_id] = hashlib.sha256(payload).hexdigest()
    return digests


@contextlib.contextmanager
def client_for(tmp_path, comfy, provider=None, runtime=None, comfy_root=None):
    settings = Settings.local(data_root=tmp_path / "data", comfy_root=comfy_root)
    expected_digests = model_fixture_digests(Path(comfy_root)) if comfy_root is not None else None
    app = create_app(settings, provider=provider or FakeProvider(),
                     runtime=runtime or FakeRuntime(), comfy=comfy,
                     comfy_model_digest_expectations=expected_digests)
    with TestClient(app) as client:
        yield client


def upload(client, payload, name="sample.png", key="upload-1"):
    return client.post("/api/v1/media", headers={"Idempotency-Key": key},
                       files={"file": (name, payload, "image/png")})


def make_video(path: Path, seconds: float = 3.0, size: str = "320x240", fps: int = 10) -> bool:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return False
    result = subprocess.run([ffmpeg, "-nostdin", "-v", "error", "-y", "-f", "lavfi",
                             "-i", f"testsrc=duration={seconds}:size={size}:rate={fps}",
                             "-pix_fmt", "yuv420p", str(path)], capture_output=True, timeout=120)
    return result.returncode == 0


def make_audio_video(path: Path, video_seconds: float = 58.0, audio_seconds: float = 60.0) -> bool:
    """A container whose audio is longer than its visual track."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return False
    result = subprocess.run([ffmpeg, "-nostdin", "-v", "error", "-y",
        "-f", "lavfi", "-i", f"testsrc=duration={video_seconds}:size=320x240:rate=10",
        "-f", "lavfi", "-i", f"sine=frequency=440:duration={audio_seconds}",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
        "-t", str(audio_seconds), str(path)], capture_output=True, timeout=300)
    return result.returncode == 0


def upload_video(client, tmp_path, name="clip.mp4", seconds=3.0, key="vid"):
    clip = tmp_path / name
    if not make_video(clip, seconds=seconds):
        pytest.skip("ffmpeg is not available in this environment")
    with clip.open("rb") as stream:
        response = client.post("/api/v1/media", headers={"Idempotency-Key": key},
                               files={"file": (name, stream, "video/mp4")})
    assert response.status_code == 201, response.text
    return response.json()["data"]


def wait_terminal(client, preview_id, timeout=30.0):
    deadline = time.monotonic() + timeout
    data = None
    while time.monotonic() < deadline:
        data = client.get(f"/api/v1/engine-previews/{preview_id}").json()["data"]
        if data["phase"] in {"succeeded", "failed", "cancelled"}:
            return data
        time.sleep(0.05)
    return data


async def wait_terminal_async(client, preview_id, timeout=5.0):
    deadline = time.monotonic() + timeout
    data = None
    while time.monotonic() < deadline:
        data = (await client.get(f"/api/v1/engine-previews/{preview_id}")).json()["data"]
        if data["phase"] in {"succeeded", "failed", "cancelled"}:
            return data
        await asyncio.sleep(0.01)
    return data


def test_preview_create_returns_id_before_slow_comfy_metadata_and_fails_closed(tmp_path, png_bytes):
    async def scenario():
        class SlowMetadata(FakeComfy):
            async def object_info(self):
                self.calls.append("object_info")
                await asyncio.sleep(10)
                return self.info

        root = make_root(tmp_path)
        expected_digests = model_fixture_digests(root)
        comfy = SlowMetadata(history=image_history())
        settings = replace(Settings.local(data_root=tmp_path / "data", comfy_root=root),
                           comfy_timeout_seconds=0.05)
        app = create_app(settings, provider=FakeProvider(), runtime=FakeRuntime(), comfy=comfy,
                         comfy_model_digest_expectations=expected_digests)
        async with async_client(app) as http:
            uploaded = await http.post("/api/v1/media", headers={"Idempotency-Key": "u"},
                                       files={"file": ("s.png", png_bytes, "image/png")})
            media_id = uploaded.json()["data"]["id"]
            started = time.monotonic()
            response = await http.post("/api/v1/engine-previews",
                                       json={"media_id": media_id, "profile_id": PROFILE_ID})
            assert time.monotonic() - started < 0.5
            assert response.status_code == 202
            result = await wait_terminal_async(http, response.json()["data"]["id"])
            assert result["phase"] == "failed"
            assert result["error"]["code"] == "ENGINE_UNAVAILABLE"
            assert "submit" not in comfy.calls

    asyncio.run(scenario())


def test_preview_request_identity_survives_client_disconnect_during_model_hash(
        tmp_path, png_bytes, monkeypatch):
    async def scenario():
        root = make_root(tmp_path)
        expected_digests = model_fixture_digests(root)
        comfy = FakeComfy(history=image_history())
        app = create_app(Settings.local(data_root=tmp_path / "data", comfy_root=root),
                         provider=FakeProvider(), runtime=FakeRuntime(), comfy=comfy,
                         comfy_model_digest_expectations=expected_digests)
        hash_started = threading.Event()
        release_hash = threading.Event()
        calls = {"count": 0}

        def slow_digest(profile_id):
            calls["count"] += 1
            hash_started.set()
            assert release_hash.wait(5)
            return expected_digests[profile_id]

        monkeypatch.setattr(app.state.engine_previews,
                            "_verified_model_sha256", slow_digest)
        async with async_client(app) as http:
            uploaded = await http.post("/api/v1/media", headers={"Idempotency-Key": "u"},
                                       files={"file": ("s.png", png_bytes, "image/png")})
            media_id = uploaded.json()["data"]["id"]
            headers = {"Idempotency-Key": "a13-Q01-I01-test"}
            first = asyncio.create_task(http.post(
                "/api/v1/engine-previews", headers=headers,
                json={"media_id": media_id, "profile_id": PROFILE_ID}))
            hash_seen = await asyncio.to_thread(hash_started.wait, 2)
            if not hash_seen:
                response = await first
                assert response.status_code == 202, response.text
            assert hash_seen
            first.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await first

            pending = await http.get(
                "/api/v1/engine-previews/requests/a13-Q01-I01-test")
            assert pending.status_code == 200
            assert pending.json()["data"]["state"] == "preparing"
            release_hash.set()

            for _ in range(100):
                recovered = await http.get(
                    "/api/v1/engine-previews/requests/a13-Q01-I01-test")
                if recovered.json()["data"]["state"] == "accepted":
                    break
                await asyncio.sleep(0.01)
            accepted = recovered.json()["data"]
            assert accepted["state"] == "accepted"
            preview_id = accepted["preview_id"]
            replay = await http.post(
                "/api/v1/engine-previews", headers=headers,
                json={"media_id": media_id, "profile_id": PROFILE_ID})
            assert replay.status_code == 202
            assert replay.json()["data"]["id"] == preview_id
            conflict = await http.post(
                "/api/v1/engine-previews", headers=headers,
                json={"media_id": media_id, "profile_id": LEGACY_PROFILE_ID})
            assert conflict.status_code == 409
            assert conflict.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"
            assert calls["count"] == 1

    asyncio.run(scenario())


def test_the_request_identity_reports_a_failed_state_after_the_caller_disconnected(
        tmp_path, png_bytes, monkeypatch):
    """A refused request stays findable by its own identity.

    The identity record outlives the refusal, so a caller that lost the
    answer reads the terminal failure instead of submitting the sample a
    second time.
    """
    async def scenario():
        root = make_root(tmp_path)
        expected_digests = model_fixture_digests(root)
        comfy = FakeComfy(history=image_history())

        def refuse(_profile_id):
            raise AppError("MODEL_DIGEST_MISMATCH",
                           "本机模型文件 SHA-256 与批准版本不符；未提交工作流",
                           status_code=409)

        app = create_app(Settings.local(data_root=tmp_path / "data", comfy_root=root),
                         provider=FakeProvider(), runtime=FakeRuntime(), comfy=comfy,
                         comfy_model_digest_expectations=expected_digests)
        monkeypatch.setattr(app.state.engine_previews, "_verified_model_sha256", refuse)
        async with async_client(app) as http:
            uploaded = await http.post("/api/v1/media", headers={"Idempotency-Key": "u"},
                                       files={"file": ("s.png", png_bytes, "image/png")})
            media_id = uploaded.json()["data"]["id"]
            response = await http.post(
                "/api/v1/engine-previews",
                headers={"Idempotency-Key": "a13-Q01-I03-failed"},
                json={"media_id": media_id, "profile_id": PROFILE_ID})
            assert response.status_code == 409
            state = await http.get(
                "/api/v1/engine-previews/requests/a13-Q01-I03-failed")
            assert state.status_code == 200
            data = state.json()["data"]
            assert data["request_id"] == "a13-Q01-I03-failed"
            assert data["state"] == "failed"
            assert data["error"]["code"] == "MODEL_DIGEST_MISMATCH"
            assert "submit" not in comfy.calls

    asyncio.run(scenario())


def test_a_request_identity_of_another_service_process_is_absent_and_never_replayed(
        tmp_path, png_bytes):
    """The request identity lives in one LVW process.

    After a restart the identity of an earlier request is unknown. The
    service says so with a 404 and holds no preview of the earlier run, so
    a caller must fail closed instead of submitting the sample again.
    """
    root = make_root(tmp_path)
    expected_digests = model_fixture_digests(root)
    settings = Settings.local(data_root=tmp_path / "data", comfy_root=root)

    def build(comfy):
        return create_app(settings, provider=FakeProvider(), runtime=FakeRuntime(),
                          comfy=comfy,
                          comfy_model_digest_expectations=expected_digests)

    with TestClient(build(FakeComfy(history=image_history()))) as client:
        media = upload(client, png_bytes).json()["data"]
        created = submit_preview(client, media["id"], key="a13-Q01-I04-restart")
        assert created.status_code == 202
        preview_id = created.json()["data"]["id"]

    # A restart of the service: a fresh process with the same configuration
    # and with no memory of the earlier request.
    restarted = build(FakeComfy(history=image_history()))
    with TestClient(restarted) as client:
        state = client.get("/api/v1/engine-previews/requests/a13-Q01-I04-restart")
        assert state.status_code == 404
        assert state.json()["error"]["code"] == "NOT_FOUND"
        # The earlier preview is not carried over and nothing was resubmitted.
        assert restarted.state.engine_previews.previews == {}
        missing = client.get(f"/api/v1/engine-previews/{preview_id}")
        assert missing.status_code == 404
        assert missing.json()["error"]["code"] == "PREVIEW_NOT_FOUND"


def test_the_time_breakdown_keeps_every_phase_and_leaves_the_unprovable_unknown(
        tmp_path, png_bytes):
    """The breakdown of one run keeps every phase it knows.

    A phase this interface cannot prove stays unknown; it is never filled
    with a zero and never dropped from the record.
    """
    root = make_root(tmp_path)
    comfy = FakeComfy(history=image_history())
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload(client, png_bytes).json()["data"]
        created = submit_preview(client, media["id"]).json()["data"]
        result = wait_terminal(client, created["id"])
    assert result["phase"] == "succeeded"
    timings = result["timings_ms"]
    for field in ("model_sha_validation", "model_sha_cache_hit", "comfy_model_load",
                  "comfy_queue_wait", "comfy_inference", "preprocessing",
                  "preflight", "comfy_submit", "comfy_queue_inference_result_polling",
                  "result_parse", "cleanup"):
        assert field in timings, field
    # The load of the model, the independent queue wait and the inference
    # itself cannot be proven from this interface.
    assert timings["comfy_model_load"] is None
    assert timings["comfy_queue_wait"] is None
    assert timings["comfy_inference"] is None
    # The phases this run really measured are numbers.
    for field in ("model_sha_validation", "preprocessing", "preflight",
                  "comfy_submit", "comfy_queue_inference_result_polling",
                  "result_parse", "cleanup"):
        assert isinstance(timings[field], int), field
        assert timings[field] >= 0, field


def submit_preview(client, media_id, key="preview-1", profile_id=PROFILE_ID):
    return client.post("/api/v1/engine-previews",
                       headers={"Idempotency-Key": key},
                       json={"media_id": media_id, "profile_id": profile_id})


# ---- admission, unknown execution and receipt classification ------------

class BlockingComfy(FakeComfy):
    """A Comfy double that holds the preflight open until the test releases it."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def object_info(self):
        self.calls.append("object_info")
        self.entered.set()
        await self.release.wait()
        return self.info


class BlockingProvider(FakeProvider):
    """A provider whose readiness probe holds the legacy request open."""

    def __init__(self):
        super().__init__()
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def readiness(self):
        self.entered.set()
        await self.release.wait()
        return {"ready": True, "model": self.model, "reason": None, "loaded": False}


def async_client(app):
    # The loopback origin guard of the service is part of the public surface,
    # so the concurrent checks address it the same way the browser does.
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1")


def build_app(tmp_path, comfy, provider=None, runtime=None):
    root = tmp_path / "comfy"
    (root / "input").mkdir(parents=True, exist_ok=True)
    (root / "output").mkdir(parents=True, exist_ok=True)
    expected_digests = model_fixture_digests(root)
    settings = Settings.local(data_root=tmp_path / "data", comfy_root=root)
    return create_app(settings, provider=provider or FakeProvider(),
                      runtime=runtime or FakeRuntime(), comfy=comfy,
                      comfy_model_digest_expectations=expected_digests)


def test_overlapping_preview_submissions_admit_only_one(tmp_path, png_bytes):
    async def scenario():
        comfy = BlockingComfy(history=image_history())
        app = build_app(tmp_path, comfy)
        async with async_client(app) as http:
            uploaded = await http.post("/api/v1/media", headers={"Idempotency-Key": "u"},
                                       files={"file": ("s.png", png_bytes, "image/png")})
            media_id = uploaded.json()["data"]["id"]
            body = {"media_id": media_id, "profile_id": PROFILE_ID}
            first = await http.post("/api/v1/engine-previews", json=body)
            assert first.status_code == 202
            await comfy.entered.wait()
            second = await http.post("/api/v1/engine-previews", json=body)
            assert second.status_code == 409
            assert second.json()["error"]["code"] == "RESOURCE_BUSY"
            comfy.release.set()
            data = await wait_terminal_async(http, first.json()["data"]["id"])
            assert data["phase"] == "succeeded"

    asyncio.run(scenario())


def test_legacy_analysis_is_refused_while_a_preview_holds_the_admission(tmp_path, png_bytes):
    async def scenario():
        comfy = BlockingComfy(history=image_history())
        app = build_app(tmp_path, comfy)
        async with async_client(app) as http:
            uploaded = await http.post("/api/v1/media", headers={"Idempotency-Key": "u"},
                                       files={"file": ("s.png", png_bytes, "image/png")})
            media_id = uploaded.json()["data"]["id"]
            preview = await http.post("/api/v1/engine-previews",
                                      json={"media_id": media_id, "profile_id": PROFILE_ID})
            await comfy.entered.wait()
            legacy = await http.post("/api/v1/jobs/analyze", headers={"Idempotency-Key": "a"},
                                     json={"media_ref_id": media_id, "shot_id": None,
                                           "mode": "realistic", "config_profile": "local-default"})
            assert legacy.status_code == 409
            assert legacy.json()["error"]["code"] == "RESOURCE_BUSY"
            comfy.release.set()
            assert (await wait_terminal_async(http, preview.json()["data"]["id"]))["phase"] == "succeeded"

    asyncio.run(scenario())


def test_legacy_analysis_in_flight_is_refused_when_a_preview_takes_the_admission(tmp_path,
                                                                                 png_bytes):
    async def scenario():
        comfy = BlockingComfy(history=image_history())
        provider = BlockingProvider()
        app = build_app(tmp_path, comfy, provider=provider)
        async with async_client(app) as http:
            uploaded = await http.post("/api/v1/media", headers={"Idempotency-Key": "u"},
                                       files={"file": ("s.png", png_bytes, "image/png")})
            media_id = uploaded.json()["data"]["id"]
            legacy = asyncio.create_task(http.post(
                "/api/v1/jobs/analyze", headers={"Idempotency-Key": "a"},
                json={"media_ref_id": media_id, "shot_id": None, "mode": "realistic",
                      "config_profile": "local-default"}))
            await provider.entered.wait()
            preview = await http.post(
                "/api/v1/engine-previews",
                json={"media_id": media_id, "profile_id": PROFILE_ID})
            await comfy.entered.wait()
            provider.release.set()
            refused = await legacy
            assert refused.status_code == 409
            assert refused.json()["error"]["code"] == "RESOURCE_BUSY"
            comfy.release.set()
            assert (await wait_terminal_async(http, preview.json()["data"]["id"]))["phase"] == "succeeded"

    asyncio.run(scenario())


def test_unknown_execution_keeps_every_heavy_path_blocked(tmp_path, png_bytes):
    root = make_root(tmp_path)
    comfy = FakeComfy(submit_error=AppError("SUBMISSION_UNKNOWN", "提交结果未知", status_code=503))
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload(client, png_bytes).json()["data"]
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
        assert data["execution_state"] == "unknown"
        assert data["cleanup_state"] == "unknown"
        # The unknown execution keeps the machine blocked for every heavy path.
        assert submit_preview(client, media["id"], key="second").status_code == 409
        legacy = client.post("/api/v1/jobs/analyze", headers={"Idempotency-Key": "a"},
                              json={"media_ref_id": media["id"], "shot_id": None,
                                    "mode": "realistic", "config_profile": "local-default"})
        assert legacy.status_code == 409
        cleanup = client.post("/api/v1/runtime/resources/cleanup",
                              headers={"X-LVW-Control": "local-ui"})
        assert cleanup.status_code == 409
        status = client.get("/api/v1/engine-previews/status").json()["data"]
        assert status["admission_blocked"] is True
        assert status["admission_note"]
        # The scoped files of the unknown run are kept for coordination.
        assert len(list((root / "input").iterdir())) == 1


def test_partial_graph_validation_is_tracked_to_its_terminal_and_refuses_the_result(tmp_path,
                                                                                    png_bytes):
    root = make_root(tmp_path)
    comfy = FakeComfy(history=image_history())
    original_submit = comfy.submit

    async def submit_with_node_errors(graph):
        result = await original_submit(graph)
        return {**result, "node_errors": {"4": {"errors": ["bad input"]}}}

    comfy.submit = submit_with_node_errors
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload(client, png_bytes).json()["data"]
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
        assert data["phase"] == "failed"
        assert data["error"]["code"] == "ENGINE_REJECTED"
        # The request was owned and reached its terminal, so the result is
        # refused and the scoped files may be cleaned.
        assert data["execution_state"] == "terminal"
        assert data["cleanup_state"] == "released"
        assert data["shots"] == []
        assert data["prompt_id"] == "prompt-test-1"
        assert list((root / "input").iterdir()) == []


def test_a_history_without_a_terminal_status_is_not_a_terminal_state(tmp_path, png_bytes,
                                                                    monkeypatch):
    monkeypatch.setattr(engine_preview, "PREVIEW_TIMEOUT_SECONDS", 0.5)
    monkeypatch.setattr(engine_preview, "POLL_INTERVAL_SECONDS", 0.01)
    root = make_root(tmp_path)
    comfy = FakeComfy(history={"outputs": {"5": {"text": ["not a terminal record"]}}})
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload(client, png_bytes).json()["data"]
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
        assert data["phase"] == "failed"
        assert data["error"]["code"] == "ENGINE_TIMEOUT"
        assert data["execution_state"] == "unknown"
        assert data["cleanup_state"] == "unknown"
        # The possibly still running request keeps its inputs.
        assert len(list((root / "input").iterdir())) == 1


def test_a_successful_submit_without_a_prompt_id_is_unknown(tmp_path, png_bytes):
    root = make_root(tmp_path)
    comfy = FakeComfy(history=image_history())

    async def submit_without_id(graph):
        comfy.calls.append("submit")
        comfy.submissions.append(graph)
        return {"node_errors": {}}

    comfy.submit = submit_without_id
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload(client, png_bytes).json()["data"]
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
        assert data["phase"] == "failed"
        assert data["error"]["code"] == "SUBMISSION_UNKNOWN"
        assert data["execution_state"] == "unknown"
        assert data["cleanup_state"] == "unknown"
        assert len(list((root / "input").iterdir())) == 1


# ---- status ---------------------------------------------------------------

def test_status_without_comfy_root_is_explicit_and_touches_no_service(tmp_path):
    comfy = FakeComfy()
    with client_for(tmp_path, comfy) as client:
        response = client.get("/api/v1/engine-previews/status")
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["available"] is False
        assert data["reason"] == "COMFY_ROOT_NOT_CONFIGURED"
        assert data["model"] == MODEL_FILE_NAME
        assert "TextGenerateV2" in data["required_nodes"]
        # A missing path is not a missing service: the metadata of the
        # service is read, and nothing is submitted or loaded.
        assert data["path_state"] == "missing"
        assert data["service_state"] == "online"
        assert data["load_state"] == "on_demand"
        assert set(comfy.calls) <= {"object_info", "queue"}
        assert "submit" not in comfy.calls


def test_status_reports_nodes_model_and_does_not_claim_visual_quality(tmp_path):
    comfy = FakeComfy()
    root = make_root(tmp_path)
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        data = client.get("/api/v1/engine-previews/status").json()["data"]
        assert data["available"] is True
        assert data["model"] == MODEL_FILE_NAME
        assert data["expected_model_sha256"] == EXPECTED_MODEL_SHA256
        assert data["actual_model_sha256"] is None
        assert data["queue_busy"] is False
        assert data["available_by_kind"] == {"image": True, "video": True}
        assert "不等于视觉质量" in data["capability_note"]
        assert "object_info" in comfy.calls and "queue" in comfy.calls
        assert "submit" not in comfy.calls


def test_preview_binds_the_hashed_workflow_snapshot_not_a_stale_asset_cache(
        tmp_path, png_bytes, monkeypatch):
    root = make_root(tmp_path)
    comfy = FakeComfy(history=image_history())
    graph_path = tmp_path / "workflow-snapshot.json"
    graph = json.loads((Path(engine_preview.__file__).resolve().parent / "workflows/image.json")
                       .read_text(encoding="utf-8"))
    graph["1"]["inputs"]["snapshot_marker"] = "captured-from-disk"
    raw = json.dumps(graph, ensure_ascii=False).encode("utf-8")
    graph_path.write_bytes(raw)
    original_path = engine_preview._workflow_path

    def workflow_path(kind, profile_id=PROFILE_ID):
        if kind == "image" and profile_id == PROFILE_ID:
            return graph_path
        return original_path(kind, profile_id)

    monkeypatch.setattr(engine_preview, "_workflow_path", workflow_path)
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        service = client.app.state.engine_previews
        service._assets[(PROFILE_ID, "image")] = json.loads(
            (Path(engine_preview.__file__).resolve().parent / "workflows/image.json")
            .read_text(encoding="utf-8"))
        media = upload(client, png_bytes).json()["data"]
        created = submit_preview(client, media["id"])
        assert created.status_code == 202, created.text
        preview_id = created.json()["data"]["id"]
        assert created.json()["data"]["workflow_sha256"] == hashlib.sha256(raw).hexdigest()
        assert created.json()["data"]["model_sha256"] == \
            service.expected_model_digests[PROFILE_ID]
        result = wait_terminal(client, preview_id)
        assert result["phase"] == "succeeded", result
        assert comfy.submissions[0]["1"]["inputs"]["snapshot_marker"] == "captured-from-disk"
        record = service.previews[preview_id]
        assert record.workflow_template["1"]["inputs"]["snapshot_marker"] == "captured-from-disk"


def test_model_digest_is_rechecked_when_the_model_file_identity_changes(tmp_path):
    root = make_root(tmp_path)
    with client_for(tmp_path, FakeComfy(), comfy_root=root) as client:
        service = client.app.state.engine_previews
        model_path = root / "models" / "text_encoders" / MODEL_FILE_NAME
        assert service._verified_model_sha256(PROFILE_ID) == \
            service.expected_model_digests[PROFILE_ID]
        model_path.write_bytes(b"replacement model bytes")
        with pytest.raises(AppError) as error:
            service._verified_model_sha256(PROFILE_ID)
        assert error.value.code == "MODEL_DIGEST_MISMATCH"


def test_model_digest_mismatch_refuses_before_contacting_comfy(tmp_path, png_bytes):
    root = make_root(tmp_path)
    comfy = FakeComfy()
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        model_path = root / "models" / "text_encoders" / MODEL_FILE_NAME
        model_path.write_bytes(b"not the approved model")
        media = upload(client, png_bytes).json()["data"]
        response = submit_preview(client, media["id"])
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "MODEL_DIGEST_MISMATCH"
        assert comfy.calls == []


def test_status_reports_missing_model_and_missing_nodes(tmp_path):
    root = make_root(tmp_path)
    with client_for(tmp_path, FakeComfy(info=object_info(model="other.safetensors")),
                    comfy_root=root) as client:
        data = client.get("/api/v1/engine-previews/status").json()["data"]
        assert data["available"] is False
        assert data["reason"] == "MODEL_NOT_INSTALLED"
    with client_for(tmp_path, FakeComfy(info=object_info(missing=("ReaVideoBreakdown",))),
                    comfy_root=root) as client:
        data = client.get("/api/v1/engine-previews/status").json()["data"]
        assert data["available"] is False
        assert data["reason"] == "REQUIRED_NODES_MISSING"
        assert data["missing_nodes"]["video"] == ["ReaVideoBreakdown"]
        # The photo path stays usable when only the video nodes are absent.
        assert data["available_by_kind"]["image"] is True
        assert data["available_by_kind"]["video"] is False


def test_status_reports_unreachable_service(tmp_path):
    class Broken:
        async def object_info(self):
            raise AppError("ENGINE_UNAVAILABLE", "无法连接本机 Comfy 服务", status_code=503)

        async def queue(self):
            raise AppError("ENGINE_UNAVAILABLE", "无法连接本机 Comfy 服务", status_code=503)

    root = make_root(tmp_path)
    with client_for(tmp_path, Broken(), comfy_root=root) as client:
        data = client.get("/api/v1/engine-previews/status").json()["data"]
        assert data["available"] is False
        assert data["reason"] == "ENGINE_UNAVAILABLE"


# ---- request contract -----------------------------------------------------

def test_submit_accepts_only_media_and_the_fixed_profile(tmp_path, png_bytes):
    root = make_root(tmp_path)
    with client_for(tmp_path, FakeComfy(history=image_history()), comfy_root=root) as client:
        media = upload(client, png_bytes).json()["data"]
        assert submit_preview(client, media["id"]).status_code == 202
        assert client.post("/api/v1/engine-previews", json={"media_id": media["id"],
            "profile_id": "some-other-profile"}).status_code == 422
        assert client.post("/api/v1/engine-previews", json={"media_id": media["id"],
            "profile_id": PROFILE_ID, "model": "x.safetensors"}).status_code == 422
        assert client.post("/api/v1/engine-previews", json={"media_id": media["id"],
            "profile_id": PROFILE_ID, "endpoint": "http://example.com"}).status_code == 422
        assert client.post("/api/v1/engine-previews", json={"profile_id": PROFILE_ID}).status_code == 422


def test_submit_rejects_unknown_media(tmp_path):
    root = make_root(tmp_path)
    with client_for(tmp_path, FakeComfy(history=image_history()), comfy_root=root) as client:
        response = submit_preview(client, "med_does_not_exist")
        assert response.status_code == 404


def test_submit_refuses_while_the_comfy_queue_is_busy(tmp_path, png_bytes):
    root = make_root(tmp_path)
    comfy = FakeComfy(history=image_history(),
                      queue={"queue_running": [{"prompt_id": "external"}], "queue_pending": []})
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload(client, png_bytes).json()["data"]
        response = submit_preview(client, media["id"])
        assert response.status_code == 202
        data = wait_terminal(client, response.json()["data"]["id"])
        assert data["phase"] == "failed"
        assert data["error"]["code"] == "RESOURCE_BUSY"
        assert "submit" not in comfy.calls


def test_submit_refuses_while_the_old_analysis_owns_the_gpu(tmp_path, png_bytes):
    root = make_root(tmp_path)
    with client_for(tmp_path, FakeComfy(history=image_history()), comfy_root=root) as client:
        media = upload(client, png_bytes).json()["data"]
        client.app.state.analysis._active = "job_running"
        response = submit_preview(client, media["id"])
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "RESOURCE_BUSY"
        client.app.state.analysis._active = None


def test_old_analysis_is_refused_while_a_preview_runs(tmp_path, png_bytes, monkeypatch):
    monkeypatch.setattr(engine_preview, "POLL_INTERVAL_SECONDS", 0.01)
    root = make_root(tmp_path)

    def slow_history(prompt_id, call):
        return None if call < 3 else image_history()

    comfy = FakeComfy(history=slow_history)
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload(client, png_bytes).json()["data"]
        assert submit_preview(client, media["id"]).status_code == 202
        response = client.post("/api/v1/jobs/analyze", headers={"Idempotency-Key": "a1"},
                               json={"media_ref_id": media["id"], "shot_id": None,
                                     "mode": "realistic", "config_profile": "local-default"})
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "RESOURCE_BUSY"
        wait_terminal(client, list(client.app.state.engine_previews.previews)[0])


# ---- happy path -----------------------------------------------------------

def test_image_preview_publishes_one_shot_card_from_this_prompt_id(tmp_path, png_bytes):
    root = make_root(tmp_path)
    comfy = FakeComfy(history=image_history())
    provider = FakeProvider()
    with client_for(tmp_path, comfy, provider=provider, comfy_root=root) as client:
        media = upload(client, png_bytes).json()["data"]
        stored = tmp_path / "data" / "media" / f"{media['id']}.png"
        expected_copy_hash = hashlib.sha256(stored.read_bytes()).hexdigest()
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
        assert data["phase"] == "succeeded"
        assert data["execution_state"] == "terminal"
        assert data["prompt_id"] == "prompt-test-1"
        assert data["cleanup_state"] == "released"
        assert data["media_sha256"] == media["sha256"]
        # The copy of this run is hashed separately from the uploaded original.
        assert data["input_copy_sha256"] == expected_copy_hash
        assert len(data["shots"]) == 1
        card = data["shots"][0]
        assert card["index"] == 0
        assert "钴蓝色" in card["description"]
        assert card["positive_prompt"]
        assert card["start_seconds"] is None and card["end_seconds"] is None
        assert data["keyframes"] == []
        # The Ollama path was never touched by the Comfy preview.
        assert provider.calls == 0
        # The graph carried the fixed model and the scoped copy of this run.
        graph = comfy.submissions[0]
        assert graph["3"]["inputs"]["clip_name"] == MODEL_FILE_NAME
        assert graph["3"]["inputs"]["type"] == "minimax"
        name = graph["1"]["inputs"]["image"]
        assert name.endswith("/input.png")
        token = name.split("/")[0]
        assert len(token) == 32 and token.isalnum()
        assert not (root / "input" / token).exists()


def test_preview_cleans_only_its_own_run_directory(tmp_path, png_bytes):
    root = make_root(tmp_path)
    foreign = root / "input" / "someone-else.png"
    foreign.write_bytes(b"not ours")
    comfy = FakeComfy(history=image_history())
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload(client, png_bytes).json()["data"]
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
        assert data["cleanup_state"] == "released"
        assert list((root / "input").iterdir()) == [foreign]
        assert (root / "output").is_dir()
        assert foreign.read_bytes() == b"not ours"


def test_preview_keeps_the_input_copy_when_the_submission_is_unknown(tmp_path, png_bytes):
    root = make_root(tmp_path)
    comfy = FakeComfy(submit_error=AppError("SUBMISSION_UNKNOWN", "提交结果未知", status_code=503))
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload(client, png_bytes).json()["data"]
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
        assert data["phase"] == "failed"
        assert data["error"]["code"] == "SUBMISSION_UNKNOWN"
        assert data["execution_state"] == "unknown"
        assert data["cleanup_state"] == "unknown"
        # No silent resubmission of an unknown submission.
        assert comfy.calls.count("submit") == 1
        # The possibly still used input copy is retained for coordination.
        retained = list((root / "input").iterdir())
        assert len(retained) == 1 and retained[0].is_dir()


# ---- answer validation ----------------------------------------------------

def test_garbage_answer_fails_and_keeps_the_raw_diagnostic(tmp_path, png_bytes):
    root = make_root(tmp_path)
    comfy = FakeComfy(history=image_history("。。。。。。。。。。。。"))
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload(client, png_bytes).json()["data"]
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
        assert data["phase"] == "failed"
        assert data["error"]["code"] == "PARSE_PARTIAL"
        assert data["shots"] == []
        assert data["raw"] == "。。。。。。。。。。。。"


def test_a_fallback_placeholder_shot_does_not_destroy_the_other_shots(tmp_path):
    """One unstructurable shot degrades; the structured shots stay usable."""
    root = make_root(tmp_path)
    answer = json.dumps({"shots": [
        {"start": 0, "end": 1, "description": "巢中幼鸟", "video_prompt": "树巢里的幼鸟"},
        {"start": 1, "end": 2, "description": '{"frame": 1, "visible": "截断',
         "video_prompt": '{"frame": 1, "visible": "截断', "_raw": True}]})
    comfy = FakeComfy()
    comfy.history_value = video_history_for(comfy, root / "output", answer)
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload_video(client, tmp_path)
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
        assert data["phase"] == "succeeded", data
        assert len(data["shots"]) == 2
        assert data["shots"][0]["description"] == "巢中幼鸟"
        assert data["shots"][0]["structured"] is True
        # The fallback shot keeps the model's own text and no invented field.
        assert data["shots"][1]["structured"] is False
        assert data["shots"][1]["description"].startswith('{"frame": 1')
        assert data["shots"][1]["video_prompt"] == ""
        assert data["shots"][1]["uncertainties"]
        assert data["raw"] == answer


def test_a_fallback_text_with_only_one_required_field_does_not_fail_the_preview():
    """A recovered object that misses one field degrades; it never kills the preview."""
    payload = {"shots": [
        {"start": 0, "end": 1, "description": "巢中幼鸟", "video_prompt": "树巢里的幼鸟"},
        {"start": 1, "end": 2, "description": '{"description":"只有描述"}',
         "video_prompt": '{"description":"只有描述"}', "_raw": True}]}
    cards, warnings = parse_video_answer(json.dumps(payload, ensure_ascii=False), 10.0)
    assert len(cards) == 2
    assert cards[0]["structured"] is True
    assert cards[0]["description"] == "巢中幼鸟"
    # The second shot keeps the model's own text and writes no field for it.
    assert cards[1]["structured"] is False
    assert cards[1]["video_prompt"] == ""
    assert "只有描述" in cards[1]["description"]
    assert any("未结构化" in warning for warning in warnings)


def test_a_fallback_text_that_is_truncated_says_so():
    """A text cut at the limit is marked as cut, never presented as complete."""
    long_text = "x" * 3000
    payload = {"shots": [
        {"start": 0, "end": 1, "description": "描述", "video_prompt": "提示词"},
        {"start": 1, "end": 2, "description": long_text, "video_prompt": long_text, "_raw": True}]}
    cards, _warnings = parse_video_answer(json.dumps(payload, ensure_ascii=False), 10.0)
    assert len(cards) == 2
    assert cards[1]["structured"] is False
    assert "截断" in cards[1]["description"]
    assert len(cards[1]["description"]) < len(long_text)


def test_a_recovered_shot_keeps_the_time_the_workflow_reported():
    """A recovered answer carries no time, so the workflow's own time is kept."""
    inner = json.dumps({"description": "两只猛禽栖息在树杈间", "video_prompt": "树杈间的两只猛禽"},
                       ensure_ascii=False)
    payload = {"shots": [
        {"start": 0, "end": 0.5, "description": inner, "video_prompt": inner, "_raw": True}]}
    cards, _warnings = parse_video_answer(json.dumps(payload, ensure_ascii=False), 10.0)
    assert len(cards) == 1
    assert cards[0]["structured"] is True
    assert cards[0]["start_seconds"] == 0
    assert cards[0]["end_seconds"] == 0.5
    assert cards[0]["description"] == "两只猛禽栖息在树杈间"


def test_a_preview_with_only_a_placeholder_shot_is_still_a_failure(tmp_path):
    root = make_root(tmp_path)
    answer = json.dumps({"shots": [{"start": 0, "end": 1, "description": "x",
                                     "video_prompt": "y", "_raw": "original"}]})
    comfy = FakeComfy(history=video_history(answer))
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload_video(client, tmp_path)
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
        assert data["phase"] == "failed"
        assert data["error"]["code"] == "PARSE_PARTIAL"
        assert data["shots"] == []
        assert data["raw"] == answer


def test_a_placeholder_shot_recovers_its_own_structured_answer():
    """A complete answer inside the fallback text is used as it is."""
    inner = json.dumps({"description": "两只猛禽栖息在树杈间", "video_prompt": "树杈间的两只猛禽",
                         "shot_size": "medium"}, ensure_ascii=False)
    cards, warnings = parse_video_answer(json.dumps({"shots": [
        {"start": 0, "end": 1, "description": inner, "video_prompt": inner, "_raw": True}]},
        ensure_ascii=False))
    assert len(cards) == 1
    assert cards[0]["structured"] is True
    assert cards[0]["description"] == "两只猛禽栖息在树杈间"
    assert cards[0]["video_prompt"] == "树杈间的两只猛禽"
    assert cards[0]["shot_size"] == "medium"
    assert any("恢复" in warning for warning in warnings)


def test_parser_rejects_empty_and_incomplete_answers():
    with pytest.raises(AppError):
        parse_image_answer("   ")
    with pytest.raises(AppError):
        parse_image_answer(json.dumps({"observations": ["x"], "camera": {}}))
    with pytest.raises(AppError):
        parse_video_answer(json.dumps({"shots": []}))
    with pytest.raises(AppError):
        parse_video_answer(json.dumps({"errors": ["reader failed"], "shots": []}))
    with pytest.raises(AppError):
        parse_video_answer(json.dumps({"shots": [{"description": "x"}]}))
    cards, warnings = parse_video_answer(VIDEO_ANSWER, 4.0)
    assert [card["index"] for card in cards] == [0, 1]
    assert cards[0]["start_seconds"] == 0.0
    assert cards[0]["end_seconds"] == 2.0
    assert cards[0]["video_prompt"] == "人物缓慢抬手"
    assert warnings == []


def test_parser_drops_times_outside_the_analysis_copy():
    answer = json.dumps({"shots": [{"start": 0.0, "end": 99.0, "description": "x",
                                    "video_prompt": "y"}]})
    cards, warnings = parse_video_answer(answer, 4.0)
    assert cards[0]["start_seconds"] is None and cards[0]["end_seconds"] is None
    assert warnings


def test_garbage_reason_covers_the_common_broken_answers():
    assert garbage_reason("") == "empty"
    assert garbage_reason("好的。。。。。。。。") == "repeated_punctuation"
    assert garbage_reason("好的�") == "replacement_character"
    assert garbage_reason("I cannot analyze this image") == "refusal"
    assert garbage_reason("好的，无法分析这张图片") == "refusal"
    assert garbage_reason("一幅钴蓝色立方体的照片") is None


# ---- cancellation ---------------------------------------------------------

def test_cancel_withdraws_the_publication_and_keeps_the_execution_honest(tmp_path, png_bytes,
                                                                          monkeypatch):
    monkeypatch.setattr(engine_preview, "POLL_INTERVAL_SECONDS", 0.01)
    root = make_root(tmp_path)
    state = {"cancelled": False}
    comfy = FakeComfy(history=lambda prompt_id, call: image_history() if state["cancelled"] else None)
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload(client, png_bytes).json()["data"]
        created = submit_preview(client, media["id"]).json()["data"]
        time.sleep(0.2)
        try:
            cancelled = client.post(f"/api/v1/engine-previews/{created['id']}/cancel",
                                    headers={"X-LVW-Control": "local-ui"})
            assert cancelled.status_code == 200
            # The cancel command is a receipt. The state still describes the
            # work that is running, and its cleanup is pending.
            assert cancelled.json()["data"]["phase"] == "running"
            assert cancelled.json()["data"]["cleanup_state"] == "pending"
            state["cancelled"] = True
            data = wait_terminal(client, created["id"])
            assert data["phase"] == "cancelled"
            assert data["execution_state"] == "terminal"
            assert data["cleanup_state"] == "released"
            assert data["shots"] == []
            assert data["raw"] is None
        finally:
            state["cancelled"] = True
        # The cancel endpoint never stopped somebody else's work.
        assert set(comfy.calls) <= {"object_info", "queue", "submit", "history"}
        assert client.post(f"/api/v1/engine-previews/{created['id']}/cancel").status_code == 403


def test_cancel_of_an_unknown_preview_is_explicit(tmp_path):
    root = make_root(tmp_path)
    with client_for(tmp_path, FakeComfy(), comfy_root=root) as client:
        response = client.post("/api/v1/engine-previews/prv_missing/cancel",
                               headers={"X-LVW-Control": "local-ui"})
        assert response.status_code == 404


# ---- host path resolution -------------------------------------------------

def test_host_path_resolution_maps_the_other_operating_system():
    import os
    if os.name == "nt":
        assert str(resolve_host_path("/mnt/c/ComfyUI")).lower().startswith("c:")
    else:
        assert str(resolve_host_path("C:\\ComfyUI-aki-v2\\ComfyUI")) == "/mnt/c/ComfyUI-aki-v2/ComfyUI"


# ---- video path -----------------------------------------------------------

def test_video_preview_uses_a_bounded_analysis_copy(tmp_path):
    root = make_root(tmp_path)
    comfy = FakeComfy()
    comfy.history_value = video_history_for(comfy, root / "output")
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload_video(client, tmp_path)
        assert media["kind"] == "video"
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
        assert data["phase"] == "succeeded", data
        assert data["workflow"] == "video"
        assert len(data["shots"]) == 2
        assert data["output_state"] == "verified"
        graph = comfy.submissions[0]
        name = graph["1"]["inputs"]["file"]
        assert name.endswith("analysis.mp4")
        token = name.split("/")[0]
        assert graph["9"]["inputs"]["filename_prefix"] == f"{token}/keyframes"
        # The analysis copy supplies its own frame rate to the workflow.
        assert graph["4"]["inputs"]["fps"] == ["2", 2]
        assert data["keyframes"] == ["keyframes_00001_.png"]
        assert any("分析副本" in warning for warning in data["warnings"])
        # The scoped copy of this run is gone after the terminal state, and
        # the verified keyframe of this run was removed with it.
        assert not (root / "input" / token).exists()
        assert not (root / "output" / token).exists()
        assert list((root / "output").iterdir()) == []


def test_video_longer_than_the_bound_is_refused_without_truncation(tmp_path):
    root = make_root(tmp_path)
    comfy = FakeComfy(history=video_history())
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        clip = tmp_path / "long.mp4"
        if not make_video(clip, seconds=61.0):
            pytest.skip("ffmpeg is not available in this environment")
        with clip.open("rb") as stream:
            response = client.post("/api/v1/media", headers={"Idempotency-Key": "vid2"},
                                   files={"file": ("long.mp4", stream, "video/mp4")})
        # The upload and the preview share the bound, so the source is refused
        # on the way in and nothing is ever submitted.
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "MEDIA_LIMIT_EXCEEDED"
        assert "submit" not in comfy.calls


# ---- the 60 second profile ------------------------------------------------

def test_a_source_of_sixty_seconds_keeps_its_whole_span(tmp_path):
    """The real preparation owner of a 60 second source.

    The copy is produced by the local FFmpeg, it covers the whole span of the
    source, it stays inside the frame rate, the long edge and the frame bound,
    and the source file itself is untouched.
    """
    root = make_root(tmp_path)
    comfy = FakeComfy()
    comfy.history_value = video_history_for(comfy, root / "output")
    captured = {}
    original = EnginePreviewService._require_proven_copy

    def spy(analysis):
        captured.update(analysis)
        return original(analysis)

    EnginePreviewService._require_proven_copy = staticmethod(spy)
    try:
        with client_for(tmp_path, comfy, comfy_root=root) as client:
            media = upload_video(client, tmp_path, name="minute.mp4", seconds=60.0, key="minute")
            source = tmp_path / "data" / "media" / f"{media['id']}.mp4"
            digest_before = hashlib.sha256(source.read_bytes()).hexdigest()
            created = submit_preview(client, media["id"]).json()["data"]
            data = wait_terminal(client, created["id"])
    finally:
        EnginePreviewService._require_proven_copy = staticmethod(original)

    assert data["phase"] == "succeeded", data
    # The copy proved its own bounds to the production owner.
    assert captured["fps"] <= 8
    assert max(captured["width"], captured["height"]) <= 640
    assert captured["frames"] <= 480
    assert captured["frames"] == 480, captured
    # The whole span is kept: nothing was shortened or trimmed away.
    assert captured["duration"] >= 59.0, captured
    # The source itself is unchanged.
    assert hashlib.sha256(source.read_bytes()).hexdigest() == digest_before
    # The temporary files of this run are cleaned.
    assert list((root / "input").iterdir()) == []
    assert list((root / "output").iterdir()) == []


def test_a_source_one_over_sixty_seconds_is_refused_without_a_copy_or_a_submit(tmp_path):
    """The smallest representable source over the bound changes nothing.

    The upload and the preview share the same 60 second bound, so the source
    is refused on the way in; either way no analysis copy is written and
    nothing is submitted to the engine.
    """
    root = make_root(tmp_path)
    comfy = FakeComfy(history=video_history())
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        clip = tmp_path / "over.mp4"
        if not make_video(clip, seconds=60.04):
            pytest.skip("ffmpeg is not available in this environment")
        with clip.open("rb") as stream:
            response = client.post("/api/v1/media", headers={"Idempotency-Key": "over"},
                                   files={"file": ("over.mp4", stream, "video/mp4")})
        if response.status_code == 201:
            media = response.json()["data"]
            created = submit_preview(client, media["id"]).json()["data"]
            data = wait_terminal(client, created["id"])
            assert data["phase"] == "failed"
            assert data["error"]["code"] == "MEDIA_LIMIT_EXCEEDED"
        else:
            assert response.status_code == 422
            assert response.json()["error"]["code"] == "MEDIA_LIMIT_EXCEEDED"
        # No copy was written and nothing was submitted.
        assert "submit" not in comfy.calls
        written = [path for path in (root / "input").rglob("*") if path.name == "analysis.mp4"]
        assert written == []


def test_the_analysis_frame_bound_is_four_hundred_and_eighty():
    proven = {"duration": 60.0, "fps": 8.0, "frames": 480, "width": 640, "height": 360}
    EnginePreviewService._require_proven_copy(proven)
    with pytest.raises(AppError):
        EnginePreviewService._require_proven_copy({**proven, "frames": 481})


# ---- correction 01: ownership, admission, submission and receipt ----------

def test_the_queue_is_read_again_before_the_single_submission(tmp_path, png_bytes):
    root = make_root(tmp_path)
    comfy = FakeComfy(history=image_history())
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload(client, png_bytes).json()["data"]
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
        assert data["phase"] == "succeeded"
        # The queue is read in the preflight and again right before the POST.
        assert comfy.calls.count("queue") >= 2
        assert comfy.calls.count("submit") == 1


def test_a_malformed_queue_is_never_read_as_idle(tmp_path, png_bytes):
    root = make_root(tmp_path)
    comfy = FakeComfy(history=image_history(), queue={})
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload(client, png_bytes).json()["data"]
        response = submit_preview(client, media["id"])
        assert response.status_code == 202
        data = wait_terminal(client, response.json()["data"]["id"])
        assert data["phase"] == "failed"
        assert data["error"]["code"] == "RESOURCE_BUSY"
        assert "submit" not in comfy.calls


def test_queue_is_busy_reads_a_missing_field_as_busy():
    assert queue_is_busy({"queue_running": [], "queue_pending": []}) == (False, None)
    assert queue_is_busy({"queue_running": [{"prompt_id": "x"}], "queue_pending": []})[0] is True
    assert queue_is_busy({})[1] == "QUEUE_UNVERIFIED"
    assert queue_is_busy({"queue_running": [], "queue_pending": None})[1] == "QUEUE_UNVERIFIED"
    assert queue_is_busy("not a queue")[1] == "QUEUE_UNVERIFIED"


def test_a_receipt_outside_the_run_directory_is_refused_and_never_deleted(tmp_path):
    root = make_root(tmp_path)
    foreign = root / "output" / "someone-else.png"
    foreign.write_bytes(b"not ours")
    answer = json.dumps({"shots": [{"start": 0, "end": 2, "description": "d",
                                     "video_prompt": "v"}]})

    def wrong_receipt(prompt_id, call):
        return {"status": {"status_str": "success"},
                "outputs": {"6": {"text": [answer]},
                            "9": {"images": [{"filename": "elsewhere.png", "subfolder": "other",
                                              "type": "output"}]}}}

    comfy = FakeComfy(history=wrong_receipt)
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload_video(client, tmp_path)
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
        assert data["phase"] == "failed"
        assert data["error"]["code"] == "CLEANUP_UNCONFIRMED"
        assert data["output_state"] == "unconfirmed"
        assert data["cleanup_state"] == "unknown"
        assert data["shots"] == []
        # Nothing outside the run directory was touched.
        assert foreign.read_bytes() == b"not ours"


def test_the_photo_path_never_touches_the_video_output_directory(tmp_path, png_bytes):
    root = make_root(tmp_path)
    foreign = root / "output" / "keep.png"
    foreign.write_bytes(b"keep")
    comfy = FakeComfy(history=image_history())
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload(client, png_bytes).json()["data"]
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
        assert data["phase"] == "succeeded"
        assert data["output_state"] == "not_applicable"
        assert foreign.read_bytes() == b"keep"
        assert list((root / "output").iterdir()) == [foreign]


def test_the_model_of_the_profile_cannot_be_overridden(tmp_path, png_bytes, monkeypatch):
    monkeypatch.setenv("LVW_COMFY_MODEL", "qwen3vl_32b_minimax_h3_int8_convrot_uncensored.safetensors")
    root = make_root(tmp_path)
    comfy = FakeComfy(history=image_history())
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload(client, png_bytes).json()["data"]
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
        assert data["phase"] == "succeeded"
        assert data["model"] == MODEL_FILE_NAME
        assert comfy.submissions[0]["3"]["inputs"]["clip_name"] == MODEL_FILE_NAME


def test_a_transient_history_failure_is_recovered_without_a_second_submission(tmp_path, png_bytes):
    root = make_root(tmp_path)
    comfy = FakeComfy()
    calls = {"history": 0}

    def flaky(prompt_id, call):
        calls["history"] += 1
        if calls["history"] == 1:
            raise AppError("ENGINE_UNAVAILABLE", "读取 Comfy 执行记录失败", status_code=503)
        return image_history()

    comfy.history_value = flaky
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload(client, png_bytes).json()["data"]
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
        assert data["phase"] == "succeeded"
        assert comfy.calls.count("submit") == 1
        assert calls["history"] >= 2


def test_a_prompt_id_that_is_not_an_identifier_is_not_accepted(tmp_path, png_bytes):
    root = make_root(tmp_path)
    comfy = FakeComfy(history=image_history())

    async def submit_with_bad_id(graph):
        comfy.calls.append("submit")
        comfy.submissions.append(graph)
        return {"prompt_id": "../escape"}

    comfy.submit = submit_with_bad_id
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload(client, png_bytes).json()["data"]
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
        assert data["phase"] == "failed"
        assert data["error"]["code"] == "SUBMISSION_UNKNOWN"
        assert data["execution_state"] == "unknown"
        assert data["cleanup_state"] == "unknown"
        assert len(list((root / "input").iterdir())) == 1
    assert valid_prompt_id("abc-123") == "abc-123"
    assert valid_prompt_id("../escape") is None
    assert valid_prompt_id(12) is None


def test_the_parser_refuses_incomplete_and_placeholder_content():
    with pytest.raises(AppError):
        parse_video_answer(json.dumps({"shots": [{"start": 0, "end": 1, "description": "",
                                                  "video_prompt": "v"}]}))
    with pytest.raises(AppError):
        parse_video_answer(json.dumps({"shots": [{"start": 0, "end": 1, "description": "d"}]}))
    with pytest.raises(AppError):
        parse_video_answer(json.dumps({"_raw": "original", "shots": [
            {"start": 0, "end": 1, "description": "d", "video_prompt": "v"}]}))
    with pytest.raises(AppError):
        parse_image_answer(json.dumps({"observations": ["x"], "camera": {}, "positive_prompt": "p",
                                          "negative_prompt": "n", "uncertainties": []}))
    with pytest.raises(AppError):
        parse_image_answer(json.dumps({"observations": [], "camera": {"shot": "中"},
                                          "positive_prompt": "p", "negative_prompt": "n",
                                          "uncertainties": []}))
    # An honest unknown text is content and stays allowed.
    cards, warnings = parse_video_answer(json.dumps({"shots": [
        {"start": 0, "end": 1, "description": "画面内容未知", "video_prompt": "未知"}]}))
    assert cards[0]["description"] == "画面内容未知"
    # A one sided time is published as unknown, never as a single value.
    cards, warnings = parse_video_answer(json.dumps({"shots": [
        {"start": 1.0, "description": "d", "video_prompt": "v"}]}), 4.0)
    assert cards[0]["start_seconds"] is None and cards[0]["end_seconds"] is None
    assert warnings


def test_the_analysis_copy_must_prove_its_own_bounds(tmp_path, monkeypatch):
    root = make_root(tmp_path)
    monkeypatch.setattr(engine_preview.EnginePreviewService, "_probe_video",
                        lambda self, ffprobe, path: {"duration": None, "fps": None, "frames": None,
                                                     "width": None, "height": None})
    comfy = FakeComfy(history=video_history())
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload_video(client, tmp_path)
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
        assert data["phase"] == "failed"
        assert data["error"]["code"] == "MEDIA_INVALID"
        assert "submit" not in comfy.calls


def test_a_malformed_request_body_uses_the_service_error_envelope(tmp_path):
    root = make_root(tmp_path)
    with client_for(tmp_path, FakeComfy(), comfy_root=root) as client:
        response = client.post("/api/v1/engine-previews", json={"media_id": 5})
        assert response.status_code == 422
        body = response.json()
        assert body["error"]["code"] == "INVALID_REQUEST"
        assert body["error"]["retryable"] is False
        assert body["request_id"]
        assert body["error"]["details"]["errors"]


def test_the_capabilities_expose_the_local_comfy_configuration(tmp_path):
    root = make_root(tmp_path)
    with client_for(tmp_path, FakeComfy(), comfy_root=root) as client:
        response = client.get("/api/v1/capabilities")
        body = response.json()
        # The launcher reads this value from data.comfy_config of the real
        # envelope, so the shape is asserted as it is served.
        assert set(body) == {"data", "request_id", "schema_version"}
        assert body["schema_version"] == "lvw.api/1"
        assert body["data"]["comfy_config"] == f"http://127.0.0.1:8188;{root}"
        assert ";" in body["data"]["comfy_config"]
        assert body["data"]["comfy_config"].split(";")[0] == "http://127.0.0.1:8188"


# ---- correction 02: field types, path chain and bounded values -----------

def test_the_image_parser_refuses_a_wrong_field_type(tmp_path):
    base = {"observations": ["一只方块"], "camera": {"shot": "中景"}, "positive_prompt": "一个方块",
            "negative_prompt": "模糊", "uncertainties": ["光源未知"]}
    with pytest.raises(AppError):
        parse_image_answer(json.dumps({**base, "camera": {"shot": []}}))
    with pytest.raises(AppError):
        parse_image_answer(json.dumps({**base, "negative_prompt": {}}))
    with pytest.raises(AppError):
        parse_image_answer(json.dumps({**base, "uncertainties": [False]}))
    with pytest.raises(AppError):
        parse_image_answer(json.dumps({**base, "negative_prompt": ""}))
    with pytest.raises(AppError):
        parse_image_answer(json.dumps({**base, "observations": [5]}))
    # An honest unknown text is a value and stays allowed.
    cards = parse_image_answer(json.dumps({**base, "uncertainties": ["unknown"]}))
    assert cards[0]["uncertainties"] == ["unknown"]
    cards = parse_image_answer(json.dumps({**base, "uncertainties": "焦段未知"}))
    assert cards[0]["uncertainties"] == ["焦段未知"]
    with pytest.raises(AppError):
        parse_image_answer(json.dumps({**base, "uncertainties": "  "}))
    assert cards[0]["camera"] == "shot: 中景"


def test_a_receipt_without_a_file_behind_it_is_not_a_verified_output(tmp_path):
    root = make_root(tmp_path)
    answer = json.dumps({"shots": [{"start": 0, "end": 2, "description": "d",
                                     "video_prompt": "v"}]})

    def receipt_without_file(prompt_id, call):
        token = comfy.submissions[0]["9"]["inputs"]["filename_prefix"].split("/")[0]
        return {"status": {"status_str": "success"},
                "outputs": {"6": {"text": [answer]},
                            "9": {"images": [{"filename": "keyframes_00001_.png",
                                              "subfolder": token, "type": "output"}]}}}

    comfy = FakeComfy(history=receipt_without_file)
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload_video(client, tmp_path)
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
        assert data["phase"] == "failed"
        assert data["output_state"] == "unconfirmed"
        assert data["cleanup_state"] == "unknown"
        assert data["shots"] == []


def test_a_receipt_name_outside_the_keyframe_output_is_refused(tmp_path):
    root = make_root(tmp_path)
    answer = json.dumps({"shots": [{"start": 0, "end": 2, "description": "d",
                                     "video_prompt": "v"}]})

    def receipt_with_other_name(prompt_id, call):
        token = comfy.submissions[0]["9"]["inputs"]["filename_prefix"].split("/")[0]
        owned = root / "output" / token
        owned.mkdir(parents=True, exist_ok=True)
        (owned / "other.png").write_bytes(b"not a keyframe")
        return {"status": {"status_str": "success"},
                "outputs": {"6": {"text": [answer]},
                            "9": {"images": [{"filename": "other.png", "subfolder": token,
                                              "type": "output"}]}}}

    comfy = FakeComfy(history=receipt_with_other_name)
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload_video(client, tmp_path)
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
        assert data["phase"] == "failed"
        assert data["output_state"] == "unconfirmed"
        # The file that could not be attributed is kept.
        token = comfy.submissions[0]["9"]["inputs"]["filename_prefix"].split("/")[0]
        assert (root / "output" / token / "other.png").exists()


def test_a_linked_output_root_is_never_deleted_through(tmp_path):
    root = make_root(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    (root / "output").rmdir()
    (root / "output").symlink_to(outside, target_is_directory=True)
    answer = json.dumps({"shots": [{"start": 0, "end": 2, "description": "d",
                                     "video_prompt": "v"}]})

    def receipt(prompt_id, call):
        token = comfy.submissions[0]["9"]["inputs"]["filename_prefix"].split("/")[0]
        owned = Path(outside) / token
        owned.mkdir(parents=True, exist_ok=True)
        (owned / "keyframes_00001_.png").write_bytes(b"keyframe")
        return {"status": {"status_str": "success"},
                "outputs": {"6": {"text": [answer]},
                            "9": {"images": [{"filename": "keyframes_00001_.png",
                                              "subfolder": token, "type": "output"}]}}}

    comfy = FakeComfy(history=receipt)
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload_video(client, tmp_path)
        # The owner refuses the linked parent before anything is written, so
        # nothing outside the boundary is created and nothing is deleted.
        response = submit_preview(client, media["id"])
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "COMFY_ROOT_UNAVAILABLE"
        assert list(outside.iterdir()) == []
        assert "submit" not in comfy.calls


def test_a_prompt_id_of_a_dot_path_segment_is_refused():
    assert valid_prompt_id("..") is None
    assert valid_prompt_id(".") is None
    assert valid_prompt_id("a..b") is None
    assert valid_prompt_id("abc-123") == "abc-123"


def test_the_analysis_copy_bound_is_not_widened():
    proven = {"duration": 3.0, "fps": 8.0, "frames": 24, "width": 320, "height": 240}
    engine_preview.EnginePreviewService._require_proven_copy(proven)
    with pytest.raises(AppError):
        engine_preview.EnginePreviewService._require_proven_copy({**proven, "fps": 8.05})
    with pytest.raises(AppError):
        engine_preview.EnginePreviewService._require_proven_copy({**proven, "frames": 481})
    with pytest.raises(AppError):
        engine_preview.EnginePreviewService._require_proven_copy({**proven, "width": 641})
    for unknown in ("duration", "fps", "frames", "width", "height"):
        with pytest.raises(AppError):
            engine_preview.EnginePreviewService._require_proven_copy({**proven, unknown: None})


def test_the_time_range_uses_the_documented_rounding_only():
    inside = json.dumps({"shots": [{"start": 0.0, "end": 4.0001, "description": "d",
                                    "video_prompt": "v"}]})
    cards, warnings = parse_video_answer(inside, 4.0)
    assert cards[0]["end_seconds"] == 4.0001
    assert warnings == []
    outside = json.dumps({"shots": [{"start": 0.0, "end": 4.05, "description": "d",
                                     "video_prompt": "v"}]})
    cards, warnings = parse_video_answer(outside, 4.0)
    assert cards[0]["end_seconds"] is None
    assert warnings


def test_a_dangling_token_link_is_not_a_proven_absence(tmp_path):
    """The token of this run is checked itself, not only its parent.

    A link at the token of the run is never a proven absence: the outcome
    stays unconfirmed, the cleanup stays unknown and the link is not touched.
    """
    import asyncio

    base = tmp_path / "comfy"
    (base / "input").mkdir(parents=True)
    (base / "output").mkdir(parents=True)
    token = "a" * 32
    path = base / "output" / token
    path.symlink_to(base / "missing-target", target_is_directory=True)
    service = EnginePreviewService(None, Settings(data_root=base / "data", comfy_root=str(base)))
    record = PreviewRecord(id="synthetic", media_id="synthetic", media_sha256="synthetic",
                           media_kind="video", profile_id="synthetic", model="synthetic",
                           workflow="video", workflow_sha256="synthetic", token=token,
                           execution_state="terminal")
    service._collect_outputs(record, {"outputs": {}})
    asyncio.run(service._cleanup(record))
    assert path.is_symlink()
    assert record.output_state == "unconfirmed"
    assert record.cleanup_state == "unknown"


# ---- correction 06: the observations of the real workflow answer --------

def test_the_real_image_answer_of_the_workflow_is_accepted():
    cards = parse_image_answer(REAL_IMAGE_RAW)
    assert len(cards) == 1
    card = cards[0]
    # The category mapping is rendered as "category: observation" in a stable
    # order and only uses the text of the answer.
    assert "主体：连绵起伏的沙丘" in card["description"]
    assert "服饰：无" in card["description"]
    assert card["positive_prompt"].startswith("沙漠景观")
    assert card["negative_prompt"]
    assert card["camera"].startswith("景别: ")
    assert card["uncertainties"]


def test_registered_workflows_use_native_comfy_prompt_route():
    workflow_dir = Path(engine_preview.__file__).resolve().parent / "workflows"
    image = json.loads((workflow_dir / "image.json").read_text(encoding="utf-8"))
    video = json.loads((workflow_dir / "video.json").read_text(encoding="utf-8"))

    image_prompt = image["4"]["inputs"]["prompt"]
    assert image_prompt.startswith("请用中文客观反推这张照片")
    assert 'positive_prompt（可直接用于生图的一段中文）' in image_prompt
    assert 'negative_prompt（为重建画面建议的约束，并非原图事实）' in image_prompt
    video_inputs = video["4"]["inputs"]
    assert "system_prompt" not in video_inputs
    assert "user_prompt_template" not in video_inputs
    assert video_inputs["reader_input_mode"] == "minimax_native_video"
    assert video_inputs["language"] == "en"
    assert video_inputs["min_shot_seconds"] == 0.24
    assert video_inputs["frames_per_shot"] == 3
    assert video_inputs["max_length"] == 1024
    assert video_inputs["temperature"] == 0.4


def test_the_primary_qwen35_profile_uses_the_timestamped_video_graph(tmp_path):
    root = make_root(tmp_path)
    comfy = FakeComfy(info=object_info(model=MODEL_FILE_NAME))
    comfy.history_value = video_history_for(comfy, root / "output")
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload_video(client, tmp_path)
        created = submit_preview(client, media["id"], key="primary-qwen35")
        assert created.status_code == 202, created.text
        result = wait_terminal(client, created.json()["data"]["id"])
    assert result["phase"] == "succeeded", result
    assert result["profile_id"] == PROFILE_ID
    submitted = comfy.submissions[0]
    assert submitted["3"]["inputs"]["clip_name"] == MODEL_FILE_NAME
    primary_inputs = submitted["4"]["inputs"]
    assert primary_inputs["reader_input_mode"] == "timestamped_images"
    assert primary_inputs["max_length"] == 2048
    assert primary_inputs["temperature"] == 0.2
    assert primary_inputs["language"] == "zh"
    assert primary_inputs["system_prompt"].startswith("你是视觉观察记录员")
    assert primary_inputs["user_prompt_template"].startswith("本镜头时长")
    assert result["workflow_sha256"] == engine_preview.workflow_digest("video", PROFILE_ID)


def test_the_retired_h3_profile_stays_bound_to_its_own_graph():
    # The retired profile is never the default and never an automatic
    # fallback, but it still resolves to its own graph so that an old receipt
    # stays explainable and the two profiles cannot be mixed.
    assert engine_preview.PROFILE_ID == "comfy-qwen35-9b-v1"
    assert engine_preview.LEGACY_PROFILE_ID == "comfy-minimax-h3-32b-v1"
    assert engine_preview.workflow_digest("image", engine_preview.PROFILE_ID) != \
        engine_preview.workflow_digest("image", engine_preview.LEGACY_PROFILE_ID)
    assert engine_preview.workflow_digest("video", engine_preview.PROFILE_ID) != \
        engine_preview.workflow_digest("video", engine_preview.LEGACY_PROFILE_ID)


def test_the_observations_list_is_still_accepted():
    cards = parse_image_answer(IMAGE_ANSWER)
    assert cards[0]["description"] == "画面中央是一只钴蓝色的立方体；背景是浅灰色墙面"


def _image_with_observations(observations) -> str:
    return json.dumps({"observations": observations, "camera": {"shot": "中景"},
                       "positive_prompt": "一个方块", "negative_prompt": "模糊",
                       "uncertainties": []}, ensure_ascii=False)


def test_the_observations_mapping_refuses_the_wrong_structures():
    for observations in (
        {"主体": {"细节": "更深"}},          # a nested object
        {"主体": ["更深"]},                # a nested list
        {"主体": 5},                        # a number
        {"主体": True},                     # a boolean
        {"主体": None},                     # a null
        {"": "更深"},                       # an empty key
        {"主体": ""},                       # an empty value
        {"主体": "   "},                    # a blank value
        {"主体": "更深。。。。。。"},          # repeated punctuation
        {"_raw": "更深"},                   # a fallback key
        {"_error": "更深"},                 # a fallback key
        {},                                 # an empty mapping
    ):
        with pytest.raises(AppError):
            parse_image_answer(_image_with_observations(observations))


def test_the_observations_mapping_refuses_a_punctuation_only_key():
    """A key that carries no readable text is refused like a value."""
    with pytest.raises(AppError):
        parse_image_answer(_image_with_observations({"？！": "更深"}))
    with pytest.raises(AppError):
        parse_image_answer(_image_with_observations({"---": "更深"}))


# ---- engine control: the registered locations and the session connection --

def test_the_locations_enumerate_only_the_registered_roots(tmp_path):
    root = make_root(tmp_path)
    with client_for(tmp_path, FakeComfy(), comfy_root=root) as client:
        body = client.get("/api/v1/engine-previews/locations").json()
        assert set(body) == {"data", "request_id", "schema_version"}
        data = body["data"]
        assert set(data) == {"locations", "current", "recommended_engine"}
        ids = [item["id"] for item in data["locations"]]
        assert "configured" in ids
        assert len(data["locations"]) <= 2
        for item in data["locations"]:
            assert set(item) == {"id", "label", "root", "available"}
        assert data["current"]["root_id"] == "configured"
        assert data["current"]["endpoint"] == "http://127.0.0.1:8188"
        assert data["current"]["enabled"] is True
        assert data["recommended_engine"] in {"comfy", "ollama"}


def test_the_connection_refuses_an_unknown_root_and_an_illegal_endpoint(tmp_path):
    root = make_root(tmp_path)
    with client_for(tmp_path, FakeComfy(), comfy_root=root) as client:
        for body in (
            {"root_id": "not-a-registered-root", "endpoint": "http://127.0.0.1:8188", "enabled": True},
            {"root_id": "configured", "endpoint": "http://example.com:8188", "enabled": True},
            {"root_id": "configured", "endpoint": "http://127.0.0.1:8188/api", "enabled": True},
            {"root_id": "configured", "endpoint": "http://user:pw@127.0.0.1:8188", "enabled": True},
            {"root_id": "configured", "endpoint": "http://127.0.0.1:8188?x=1", "enabled": True},
            {"root_id": "configured", "endpoint": "https://127.0.0.1:8188", "enabled": True},
        ):
            response = client.post("/api/v1/engine-previews/connection",
                                   headers={"X-LVW-Control": "local-ui"}, json=body)
            assert response.status_code == 422, body
            assert response.json()["error"]["code"] in {"INVALID_REQUEST", "ORIGIN_FORBIDDEN"}


def test_the_connection_needs_the_local_control_header(tmp_path):
    root = make_root(tmp_path)
    with client_for(tmp_path, FakeComfy(), comfy_root=root) as client:
        response = client.post("/api/v1/engine-previews/connection",
                               json={"root_id": "configured", "endpoint": "http://127.0.0.1:8188",
                                     "enabled": True})
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "RUNTIME_CONTROL_FORBIDDEN"


def test_a_connection_change_is_applied_for_this_session_only(tmp_path):
    root = make_root(tmp_path)
    with client_for(tmp_path, FakeComfy(), comfy_root=root) as client:
        first = client.post("/api/v1/engine-previews/connection",
                            headers={"X-LVW-Control": "local-ui"},
                            json={"root_id": "configured", "endpoint": "http://127.0.0.1:8189",
                                  "enabled": True}).json()["data"]
        assert first["current"]["endpoint"] == "http://127.0.0.1:8189"
        assert first["current"]["revision"] > 1
        assert first["status"]["endpoint"] == "http://127.0.0.1:8189"
        # The permanent configuration of the process is untouched.
        from app.config import Settings
        assert Settings.local(data_root=tmp_path).comfy_endpoint == "http://127.0.0.1:8188"


def test_a_disconnected_connection_is_reported_as_disabled(tmp_path):
    root = make_root(tmp_path)
    with client_for(tmp_path, FakeComfy(), comfy_root=root) as client:
        response = client.post("/api/v1/engine-previews/connection",
                               headers={"X-LVW-Control": "local-ui"},
                               json={"root_id": "configured", "endpoint": "http://127.0.0.1:8188",
                                     "enabled": False})
        data = response.json()["data"]
        assert data["current"]["enabled"] is False
        assert data["status"]["reason"] == "CONNECTION_DISABLED"
        assert data["status"]["service_state"] == "disabled"
        assert data["status"]["available"] is False


def test_a_connection_change_is_refused_while_a_preview_is_outstanding(tmp_path, png_bytes):
    root = make_root(tmp_path)
    comfy = FakeComfy()
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        client.app.state.engine_previews._admission = "prv_outstanding"
        response = client.post("/api/v1/engine-previews/connection",
                               headers={"X-LVW-Control": "local-ui"},
                               json={"root_id": "configured", "endpoint": "http://127.0.0.1:8188",
                                     "enabled": True})
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "RESOURCE_BUSY"
        client.app.state.engine_previews._admission = None


def test_the_status_separates_the_service_the_model_and_the_residency(tmp_path):
    root = make_root(tmp_path)
    with client_for(tmp_path, FakeComfy(), comfy_root=root) as client:
        data = client.get("/api/v1/engine-previews/status").json()["data"]
        assert data["service_state"] == "online"
        assert data["nodes_state"] == "complete"
        assert data["model_state"] == "registered"
        # A registered model is not a resident model: Comfy has no interface
        # for the residency of one named model.
        assert data["load_state"] == "on_demand"
        assert "未知" in data["load_note"]
        assert data["model_file_found"] in {True, False, None}
        assert data["state_source"] == "service"
        assert data["recommended_engine"] in {"comfy", "ollama"}


def test_a_delayed_status_carries_the_revision_of_its_snapshot(tmp_path):
    """One answer never mixes the states of two connections."""
    import asyncio

    root = make_root(tmp_path)
    entered = asyncio.Event()
    release = asyncio.Event()

    class SlowComfy(FakeComfy):
        async def object_info(self):
            self.calls.append("object_info")
            # Only the first read waits, so the change that follows can be
            # applied while that answer is still in flight.
            if len(self.calls) == 1:
                entered.set()
                await release.wait()
            return self.info

    async def scenario():
        comfy = SlowComfy()
        settings = Settings.local(data_root=tmp_path / "data", comfy_root=root)
        app = create_app(settings, provider=FakeProvider(), runtime=FakeRuntime(), comfy=comfy)
        async with async_client(app) as http:
            task = asyncio.create_task(http.get("/api/v1/engine-previews/status"))
            await entered.wait()
            changed = await http.post("/api/v1/engine-previews/connection",
                                      headers={"X-LVW-Control": "local-ui"},
                                      json={"root_id": "configured",
                                            "endpoint": "http://127.0.0.1:8189", "enabled": True})
            assert changed.status_code == 200
            release.set()
            data = (await task).json()["data"]
            # The answer was taken before the change, so it carries the older
            # revision and the older endpoint of its snapshot.
            assert data["connection"]["revision"] == 1
            assert data["connection"]["endpoint"] == "http://127.0.0.1:8188"
            assert data["endpoint"] == "http://127.0.0.1:8188"
            # The newer connection is the one that counts now.
            fresh = (await http.get("/api/v1/engine-previews/status")).json()["data"]
            assert fresh["connection"]["revision"] == 2
            assert fresh["connection"]["endpoint"] == "http://127.0.0.1:8189"

    asyncio.run(scenario())


def test_a_disconnected_connection_reports_an_unknown_residency(tmp_path):
    root = make_root(tmp_path)
    with client_for(tmp_path, FakeComfy(), comfy_root=root) as client:
        response = client.post("/api/v1/engine-previews/connection",
                               headers={"X-LVW-Control": "local-ui"},
                               json={"root_id": "configured", "endpoint": "http://127.0.0.1:8188",
                                     "enabled": False})
        data = response.json()["data"]["status"]
        # Disconnecting never unloads the shared Comfy service.
        assert data["load_state"] == "unknown"
        assert "没有被停止" in data["load_note"]
        assert data["service_state"] == "disabled"
        assert data["connection_state"] == "disabled"


def test_the_model_paths_name_the_known_location_of_the_fixed_file(tmp_path):
    root = make_root(tmp_path)
    with client_for(tmp_path, FakeComfy(), comfy_root=root) as client:
        data = client.get("/api/v1/engine-previews/status").json()["data"]
        assert f"models/text_encoders/{MODEL_FILE_NAME}" in data["model_relative_paths"]
        assert f"models/clip/{MODEL_FILE_NAME}" in data["model_relative_paths"]


# ---- UX1 independent findings: M1, M4 and the malformed port -------------

class ExplodingComfy:
    """A transport double that fails on any call, so a refusal is visible."""

    def __init__(self):
        self.calls: list[str] = []

    async def object_info(self):
        self.calls.append("object_info")
        raise AssertionError("no request may leave a disabled connection")

    async def queue(self):
        self.calls.append("queue")
        raise AssertionError("no request may leave a disabled connection")

    async def submit(self, graph):
        self.calls.append("submit")
        raise AssertionError("no request may leave a disabled connection")

    async def history(self, prompt_id, timeout_seconds=None):
        self.calls.append("history")
        raise AssertionError("no request may leave a disabled connection")


def test_a_disconnected_connection_refuses_the_preview_creation_before_any_request(tmp_path,
                                                                                 png_bytes):
    root = make_root(tmp_path)
    comfy = ExplodingComfy()
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload(client, png_bytes).json()["data"]
        disabled = client.post("/api/v1/engine-previews/connection",
                               headers={"X-LVW-Control": "local-ui"},
                               json={"root_id": "configured", "endpoint": "http://127.0.0.1:8188",
                                     "enabled": False})
        assert disabled.status_code == 200
        response = submit_preview(client, media["id"])
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "CONNECTION_DISABLED"
        # No metadata call, no preparation and no submission left the process.
        assert comfy.calls == []
        # The admission was given back, so enabling again does not leak it.
        client.app.state.engine_previews._client = FakeComfy()
        enabled = client.post("/api/v1/engine-previews/connection",
                              headers={"X-LVW-Control": "local-ui"},
                              json={"root_id": "configured", "endpoint": "http://127.0.0.1:8188",
                                    "enabled": True})
        assert enabled.status_code == 200
        assert client.app.state.engine_previews.busy() is False
        assert client.app.state.engine_previews._admission is None


def test_a_selected_root_without_an_input_directory_is_not_configured(tmp_path):
    root = make_root(tmp_path)
    (root / "input").rmdir()
    with client_for(tmp_path, FakeComfy(), comfy_root=root) as client:
        data = client.get("/api/v1/engine-previews/status").json()["data"]
        assert data["service_state"] == "online"
        assert data["path_state"] == "missing"
        assert data["available"] is False
        assert data["reason"] == "COMFY_ROOT_UNAVAILABLE"
        assert data["effective_readiness"]["image"] is False


def test_a_missing_directory_refuses_the_public_creation(tmp_path, png_bytes):
    root = make_root(tmp_path)
    (root / "input").rmdir()
    with client_for(tmp_path, FakeComfy(), comfy_root=root) as client:
        media = upload(client, png_bytes).json()["data"]
        response = submit_preview(client, media["id"])
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "COMFY_ROOT_UNAVAILABLE"


def test_a_malformed_port_is_a_stable_refusal(tmp_path):
    root = make_root(tmp_path)
    with client_for(tmp_path, FakeComfy(), comfy_root=root) as client:
        for endpoint in ("http://127.0.0.1:99999", "http://127.0.0.1:not-a-port",
                         "http://127.0.0.1:-1"):
            response = client.post("/api/v1/engine-previews/connection",
                                   headers={"X-LVW-Control": "local-ui"},
                                   json={"root_id": "configured", "endpoint": endpoint,
                                         "enabled": True})
            assert response.status_code == 422, endpoint
            assert response.json()["error"]["code"] == "INVALID_REQUEST"


# ---- UX1-M4: one trust contract for readiness, preflight and preparation --

def _linked_ancestor_root(tmp_path) -> Path:
    """A registered root that sits under a linked parent chain."""
    outside = tmp_path / "outside"
    (outside / "comfy" / "input").mkdir(parents=True)
    (outside / "comfy" / "output").mkdir(parents=True)
    link = tmp_path / "linked"
    link.symlink_to(outside, target_is_directory=True)
    return link / "comfy"


def test_a_registered_root_under_a_linked_ancestor_is_refused_before_any_request(tmp_path,
                                                                                 png_bytes):
    root = _linked_ancestor_root(tmp_path)
    with client_for(tmp_path, FakeComfy(), comfy_root=root) as client:
        media = upload(client, png_bytes).json()["data"]
        data = client.get("/api/v1/engine-previews/status").json()["data"]
        # The readiness uses the trust of the owner of the files.
        assert data["path_state"] == "missing"
        assert data["available"] is False
        assert data["effective_readiness"]["image"] is False
        assert data["reason"] == "COMFY_ROOT_UNAVAILABLE"
        # From here on every transport call fails, so a request that would
        # leave the process is visible.
        exploding = ExplodingComfy()
        client.app.state.engine_previews._client = exploding
        response = submit_preview(client, media["id"])
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "COMFY_ROOT_UNAVAILABLE"
        # No metadata call, no write and no submission left the process.
        assert exploding.calls == []
        assert client.app.state.engine_previews.busy() is False
        assert client.app.state.engine_previews._admission is None


def test_a_linked_input_or_output_directory_is_refused_before_any_request(tmp_path, png_bytes):
    for which in ("input", "output"):
        root = tmp_path / f"comfy-{which}"
        (root / "input").mkdir(parents=True)
        (root / "output").mkdir(parents=True)
        target = tmp_path / f"real-{which}"
        target.mkdir()
        (root / which).rmdir()
        (root / which).symlink_to(target, target_is_directory=True)
        with client_for(tmp_path, FakeComfy(), comfy_root=root) as client:
            media = upload(client, png_bytes).json()["data"]
            data = client.get("/api/v1/engine-previews/status").json()["data"]
            assert data["path_state"] == "missing", which
            assert data["available"] is False, which
            assert data["reason"] == "COMFY_ROOT_UNAVAILABLE", which
            exploding = ExplodingComfy()
            client.app.state.engine_previews._client = exploding
            response = submit_preview(client, media["id"])
            assert response.status_code == 503, which
            assert response.json()["error"]["code"] == "COMFY_ROOT_UNAVAILABLE", which
            assert exploding.calls == [], which
            assert client.app.state.engine_previews._admission is None, which


def test_an_ordinary_trusted_root_stays_available(tmp_path, png_bytes):
    root = make_root(tmp_path)
    with client_for(tmp_path, FakeComfy(history=image_history()), comfy_root=root) as client:
        media = upload(client, png_bytes).json()["data"]
        data = client.get("/api/v1/engine-previews/status").json()["data"]
        assert data["path_state"] == "configured"
        assert data["available"] is True
        assert data["effective_readiness"]["image"] is True
        created = submit_preview(client, media["id"]).json()["data"]
        assert wait_terminal(client, created["id"])["phase"] == "succeeded"


# ---- correction: the 60 second answer of the real run -------------------
# The raw answer of the real 60 second run, taken verbatim from the main
# package: reports/workflow-preview-60s/live-02/history-82cb44e7-64d4-4fc3-a8bf-ede677acca92.json
# (node 6, sha256 a7668d1d8308c73279bd9b4ca5075b36c29b5feed098594a47c801b9205129c1,
# prompt id 82cb44e7-64d4-4fc3-a8bf-ede677acca92). It is an offline
# regression fixture only: no production path reads it and it is not an
# answer that the product may produce.
REAL_VIDEO_60_RAW = "{\"format\": \"videomd-like\", \"subformat\": \"rea-video-comfyui-vlm\", \"reader\": \"native ComfyUI VLM text encoder (clip.tokenize -> generate -> decode); no clip_vision\", \"video\": {\"duration\": 60.0, \"fps\": 8.0, \"width\": 640, \"height\": 360, \"frames\": 480}, \"card\": {\"shots\": 4, \"duration\": 60.0, \"composition\": {\"live_action\": 0.66, \"screen_capture\": 0.34}}, \"shots\": [{\"index\": 0, \"start_frame\": 0, \"end_frame\": 73, \"start\": 0.0, \"end\": 9.125, \"duration\": 9.125, \"transition_in\": \"cut\", \"boundary_score\": 0.323, \"camera\": \"smooth_move\", \"pan_px_per_s\": 2.0, \"zoom_pct_per_s\": 0.31, \"description\": \"A close-up shot focuses on a person's hands holding a white smartphone, with the screen displaying the 'clouds' app interface. The user's thumb taps on the green button labeled 'Review / Send My Cloud Observations'. The background is a soft-focus outdoor scene with natural lighting and green tones. Text overlay in the upper right corner reads 'Open the app and choose Clouds.'\", \"made_of\": \"live_action\", \"made_of_reason\": \"The subtle skin texture, natural hand movements, and depth of field indicate real-world filming rather than digital animation.\", \"shot_size\": \"close_up\", \"camera_move\": \"Fixed frame with very slight handheld drift\", \"subject_motion\": \"The user's thumb presses down on the green button on the phone screen, causing a visual press effect.\", \"lighting\": \"Natural daylight with soft shadows\", \"style\": \"Clean, instructional commercial style with a shallow depth of field\", \"video_prompt\": \"Close-up shot of a person's hands holding a white smartphone outdoors in natural light, the screen displays the clouds app interface, the user's thumb taps the green Review button, text overlay reads Open the app and choose Clouds\"}, {\"index\": 1, \"start_frame\": 73, \"end_frame\": 107, \"start\": 9.125, \"end\": 13.375, \"duration\": 4.25, \"transition_in\": \"cut\", \"boundary_score\": 0.857, \"camera\": \"smooth_move\", \"pan_px_per_s\": 1.5, \"zoom_pct_per_s\": 0.46, \"description\": \"\u7279\u5199\u955c\u5934\u5c55\u793a\u4e00\u53ea\u624b\u63e1\u6301\u4e00\u90e8\u767d\u8272\u667a\u80fd\u624b\u673a\uff0c\u5c4f\u5e55\u4e0a\u663e\u793a\u7740\u4e00\u4e2a\u5e26\u6709\u8f93\u5165\u6846\u548c\u6309\u94ae\u7684\u5e94\u7528\u7a0b\u5e8f\u754c\u9762\u3002\u80cc\u666f\u662f\u6a21\u7cca\u7684\u6237\u5916\u7eff\u8272\u8349\u5730\uff0c\u5149\u7ebf\u67d4\u548c\u81ea\u7136\u3002\u5c4f\u5e55\u4e0a\u7684\u6587\u5b57\u6e05\u6670\u53ef\u89c1\uff0c\u5305\u62ec\u65e5\u671f\u3001\u65f6\u95f4\u548c\u5750\u6807\u8f93\u5165\u5b57\u6bb5\u3002\", \"made_of\": \"live_action\", \"made_of_reason\": \"\u624b\u6307\u5728\u5c4f\u5e55\u4e0a\u7684\u7ec6\u5fae\u79fb\u52a8\u548c\u81ea\u7136\u7684\u666f\u6df1\u865a\u5316\u6548\u679c\u8868\u660e\u8fd9\u662f\u771f\u5b9e\u76f8\u673a\u62cd\u6444\u7684\u753b\u9762\u3002\", \"shot_size\": \"close_up\", \"camera_move\": \"\u56fa\u5b9a\uff0c\u8f7b\u5fae\u63a8\u8fd1\", \"subject_motion\": \"\u624b\u6307\u5728\u5c4f\u5e55\u4e0b\u65b9\u533a\u57df\u8fdb\u884c\u5fae\u5c0f\u7684\u6ed1\u52a8\u64cd\u4f5c\uff0c\u624b\u673a\u672c\u8eab\u4fdd\u6301\u76f8\u5bf9\u7a33\u5b9a\u3002\", \"lighting\": \"\u67d4\u548c\u7684\u81ea\u7136\u5149\uff0c\u65e0\u660e\u663e\u9634\u5f71\uff0c\u9002\u5408\u6237\u5916\u573a\u666f\u3002\", \"style\": \"\u5199\u5b9e\u98ce\u683c\uff0c\u8272\u5f69\u81ea\u7136\uff0c\u7126\u70b9\u96c6\u4e2d\u5728\u624b\u673a\u5c4f\u5e55\u5185\u5bb9\u4e0a\u3002\", \"video_prompt\": \"A close-up shot of a hand holding a white smartphone outdoors with soft natural lighting. The screen displays an app interface with input fields for date, time, and coordinates. A finger gently slides on the lower part of the screen while the background remains a blurred green grassy field.\"}, {\"index\": 2, \"start_frame\": 107, \"end_frame\": 317, \"start\": 13.375, \"end\": 39.625, \"duration\": 26.25, \"transition_in\": \"cut\", \"boundary_score\": 0.855, \"camera\": \"smooth_move\", \"pan_px_per_s\": 1.7, \"zoom_pct_per_s\": -0.84, \"description\": \"\u4e00\u4f4d\u5377\u53d1\u5973\u6027\u8eab\u7a7f\u9ed1\u8272\u8fde\u5e3d\u5916\u5957\uff0c\u4f4e\u5934\u6ce8\u89c6\u624b\u4e2d\u7684\u767d\u8272\u624b\u673a\u5c4f\u5e55\u3002\u80cc\u666f\u4e3a\u865a\u5316\u7684\u6237\u5916\u6811\u6797\uff0c\u9633\u5149\u900f\u8fc7\u6811\u53f6\u6d12\u4e0b\u6591\u9a73\u5149\u5f71\u3002\u753b\u9762\u53f3\u4e0a\u89d2\u51fa\u73b0\u767d\u8272\u6587\u5b57\u201cVerify the time\u201d\u3002\u6574\u4f53\u8272\u8c03\u81ea\u7136\u6e29\u6696\uff0c\u98ce\u683c\u5199\u5b9e\u3002\", \"made_of\": \"live_action\", \"made_of_reason\": \"\u4eba\u7269\u76ae\u80a4\u7eb9\u7406\u3001\u8863\u7269\u8936\u76b1\u53ca\u80cc\u666f\u666f\u6df1\u5747\u5448\u73b0\u771f\u5b9e\u76f8\u673a\u62cd\u6444\u7279\u5f81\uff0c\u65e0\u5408\u6210\u6216\u52a8\u753b\u75d5\u8ff9\u3002\", \"shot_size\": \"close_up\", \"camera_move\": \"\u7f13\u6162\u53f3\u6447\u5e76\u8f7b\u5fae\u63a8\u8fd1\uff0c\u901f\u5ea6\u5e73\u7a33\uff0c\u6a21\u62df\u624b\u6301\u8ddf\u968f\u611f\u3002\", \"subject_motion\": \"\u5973\u6027\u5934\u90e8\u5fae\u503e\uff0c\u76ee\u5149\u805a\u7126\u4e8e\u624b\u673a\uff0c\u624b\u6307\u8f7b\u89e6\u5c4f\u5e55\uff0c\u52a8\u4f5c\u7ec6\u817b\u81ea\u7136\u3002\", \"lighting\": \"\u81ea\u7136\u65e5\u5149\uff0c\u67d4\u548c\u4fa7\u5149\uff0c\u9762\u90e8\u53d7\u5149\u5747\u5300\uff0c\u80cc\u666f\u6709\u6811\u5f71\u6591\u9a73\u3002\", \"style\": \"\u7eaa\u5b9e\u98ce\u683c\uff0c\u8272\u5f69\u771f\u5b9e\uff0c\u5bf9\u6bd4\u9002\u4e2d\uff0c\u7a81\u51fa\u4eba\u7269\u4e13\u6ce8\u795e\u60c5\u3002\", \"video_prompt\": \"A close-up shot of a woman with curly hair wearing a black hoodie, outdoors in a sunlit forest, gently looking down at her white smartphone as she verifies the time, with soft natural lighting and shallow depth of field blurring the trees behind her, camera slowly panning right and slightly zooming in while following her subtle hand movements.\"}, {\"index\": 3, \"start_frame\": 317, \"end_frame\": 480, \"start\": 39.625, \"end\": 60.0, \"duration\": 20.375, \"transition_in\": \"cut\", \"boundary_score\": 0.0, \"camera\": \"smooth_move\", \"pan_px_per_s\": 4.3, \"zoom_pct_per_s\": 0.28, \"description\": \"\u7279\u5199\u955c\u5934\u5c55\u793a\u4e86\u4e00\u53cc\u624b\u6301\u7740\u4e00\u90e8\u667a\u80fd\u624b\u673a\uff0c\u5c4f\u5e55\u4e0a\u663e\u793a\u7740\u4e00\u4e2a\u5730\u56fe\u5e94\u7528\u754c\u9762\u3002\u624b\u6307\u5728\u5c4f\u5e55\u4e0a\u6ed1\u52a8\u548c\u70b9\u51fb\uff0c\u64cd\u4f5c\u7740\u5e94\u7528\u7a0b\u5e8f\u3002\u80cc\u666f\u6a21\u7cca\uff0c\u7a81\u51fa\u4e86\u624b\u673a\u5c4f\u5e55\u4e0a\u7684\u5185\u5bb9\u3002\u53f3\u4e0a\u89d2\u6709\u6587\u5b57\u201cVerify the time and location.\u201d\uff0c\u63d0\u793a\u7528\u6237\u9a8c\u8bc1\u65f6\u95f4\u548c\u4f4d\u7f6e\u3002\", \"made_of\": \"screen_capture\", \"made_of_reason\": \"\u753b\u9762\u4e3b\u8981\u805a\u7126\u4e8e\u624b\u673a\u5c4f\u5e55\u4e0a\u7684\u5e94\u7528\u754c\u9762\uff0c\u624b\u6307\u7684\u4ea4\u4e92\u52a8\u4f5c\u6e05\u6670\u53ef\u89c1\uff0c\u7b26\u5408\u5c4f\u5e55\u5f55\u5236\u7684\u7279\u5f81\u3002\", \"shot_size\": \"close_up\", \"camera_move\": \"\u56fa\u5b9a\uff0c\u8f7b\u5fae\u63a8\u8fd1\", \"subject_motion\": \"\u624b\u6307\u5728\u5c4f\u5e55\u4e0a\u6ed1\u52a8\u548c\u70b9\u51fb\uff0c\u64cd\u4f5c\u5730\u56fe\u5e94\u7528\", \"lighting\": \"\u81ea\u7136\u5149\uff0c\u67d4\u548c\u5747\u5300\", \"style\": \"\u73b0\u4ee3\u3001\u7b80\u6d01\u3001\u5b9e\u7528\", \"video_prompt\": \"\u7279\u5199\u955c\u5934\uff0c\u624b\u6301\u667a\u80fd\u624b\u673a\uff0c\u5c4f\u5e55\u4e0a\u663e\u793a\u5730\u56fe\u5e94\u7528\uff0c\u624b\u6307\u5728\u5c4f\u5e55\u4e0a\u6ed1\u52a8\u548c\u70b9\u51fb\uff0c\u64cd\u4f5c\u5e94\u7528\u7a0b\u5e8f\uff0c\u80cc\u666f\u6a21\u7cca\uff0c\u53f3\u4e0a\u89d2\u6709\u6587\u5b57\u201cVerify the time and location.\u201d\uff0c\u81ea\u7136\u5149\uff0c\u73b0\u4ee3\u7b80\u6d01\u98ce\u683c\"}]}"


def test_the_real_sixty_second_answer_is_parsed_into_its_shots():
    cards, warnings = parse_video_answer(REAL_VIDEO_60_RAW, 60.0)
    assert len(cards) == 4
    assert [card["index"] for card in cards] == [0, 1, 2, 3]
    assert cards[0]["start_seconds"] == 0.0
    assert cards[-1]["end_seconds"] == 60.0
    assert "smartphone" in cards[0]["description"]
    assert cards[0]["video_prompt"]
    assert all(card["source"].endswith("ReaVideoBreakdown") for card in cards)


def test_a_long_answer_with_repeated_keys_is_not_a_degeneration():
    """A valid long answer with repeated structural keys must pass."""
    answer = json.dumps({
        "format": "videomd-like", "subformat": "rea-video-comfyui-vlm",
        "reader": "native ComfyUI VLM text encoder",
        "video": {"duration": 60.0, "fps": 8.0, "width": 640, "height": 360, "frames": 480},
        "shots": [{"index": index, "start": index * 15.0, "end": (index + 1) * 15.0,
                   "description": "A person walks through a bright office and opens a laptop "
                                  "on the desk while the camera follows from the side.",
                   "video_prompt": "A person walks through a bright office and opens a laptop "
                                   "on the desk while the camera follows from the side."}
                  for index in range(4)],
    }, ensure_ascii=False)
    assert garbage_reason(answer) is None
    cards, warnings = parse_video_answer(answer, 60.0)
    assert len(cards) == 4
    assert cards[-1]["end_seconds"] == 60.0


def test_a_degenerated_field_is_still_refused():
    with pytest.raises(AppError):
        parse_video_answer(json.dumps({"shots": [{"start": 0, "end": 1,
            "description": "的的的的的的的的的的的的的", "video_prompt": "好的"}]}), 4.0)
    with pytest.raises(AppError):
        parse_video_answer(json.dumps({"shots": [{"start": 0, "end": 1,
            "description": "画面", "video_prompt": "scene scene scene scene scene scene scene scene"}]}), 4.0)
    # The exact counterexamples of the review: a repeated phrase and a
    # repeated word group are degenerated answers.
    assert garbage_reason("人物正在走路" * 40) == "repetitive_text"
    assert garbage_reason("a person walking outdoors " * 40) == "repetitive_text"
    # A sentence length unit is detected as well, whatever its length.
    assert garbage_reason("A woman walks through the park holding a phone. " * 20) == "repetitive_text"
    assert garbage_reason("画面里的一位女性手拿白色手机沿着公园的树木旁缓慢行走并低头查看屏幕。" * 20) == "repetitive_text"
    long_unit = ("A person walks through a bright office, opens a laptop on the desk "
                 "and looks at the screen. ") * 20
    assert garbage_reason(long_unit) == "repetitive_text"
    # The exact counterexamples of the closure: a repeated prefix with a short
    # unmatched ending still covers far more than ninety percent.
    assert garbage_reason("人物正在走路" * 40 + "，镜头结束。") == "repetitive_text"
    assert garbage_reason("a person walking outdoors " * 40 + "Fade to black.") == "repetitive_text"
    assert garbage_reason("A woman walks through the park holding a phone. " * 20
                          + "The clip ends.") == "repetitive_text"
    with pytest.raises(AppError):
        parse_video_answer(json.dumps({"shots": [{"start": 0, "end": 1,
            "description": "人物正在走路" * 40 + "，镜头结束。", "video_prompt": "画面"}]}), 4.0)
    with pytest.raises(AppError):
        parse_video_answer(json.dumps({"shots": [{"start": 0, "end": 1,
            "description": "画面",
            "video_prompt": "a person walking outdoors " * 40 + "Fade to black."}]}), 4.0)
    with pytest.raises(AppError):
        parse_video_answer(json.dumps({"shots": [{"start": 0, "end": 1,
            "description": "A woman walks through the park holding a phone. " * 20
                           + "The clip ends.", "video_prompt": "画面"}]}), 4.0)


def test_the_frozen_repetition_threshold_is_explicit():
    """Eight copies over ninety percent are refused, just below are not.

    The unit is diverse enough that the character, word and refusal gates do
    not confound the repetition check.
    """
    unit = "alpha bravo charlie delta echo foxtrot golf hotel india juliet kilo lima "
    tail = ("zulu yankee xray whiskey victor uniform tango sierra romeo quebec papa "
            "oscar nemo ") * 2
    exact = unit * 9 + tail[:len(unit)]
    below = unit * 9 + tail[:len(unit) + 1]
    assert len(unit * 9) / len(exact) == pytest.approx(0.9, abs=1e-6)
    assert len(unit * 9) / len(below) < 0.9
    assert garbage_reason(exact) == "repetitive_text"
    assert garbage_reason(below) is None
    # Seven copies are not the frozen eight.
    assert garbage_reason(unit * 7 + "a different ending here.") is None
    with pytest.raises(AppError):
        parse_video_answer(json.dumps({"shots": [{"start": 0, "end": 1,
            "description": "A woman walks through the park holding a phone. " * 20,
            "video_prompt": "画面"}]}), 4.0)
    with pytest.raises(AppError):
        parse_video_answer(json.dumps({"shots": [{"start": 0, "end": 1,
            "description": "人物正在走路" * 40, "video_prompt": "画面"}]}), 4.0)
    with pytest.raises(AppError):
        parse_video_answer(json.dumps({"shots": [{"start": 0, "end": 1,
            "description": "画面", "video_prompt": "a person walking outdoors " * 40}]}), 4.0)


def test_the_public_owner_ingests_the_real_sixty_second_answer(tmp_path):
    root = make_root(tmp_path)
    comfy = FakeComfy(history={"status": {"status_str": "success"},
                                "outputs": {"6": {"text": [REAL_VIDEO_60_RAW]}}})
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload_video(client, tmp_path, name="minute.mp4", seconds=60.0, key="real60")
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
    assert data["phase"] == "succeeded", data
    assert len(data["shots"]) == 4
    assert data["shots"][0]["start_seconds"] == 0.0
    assert data["shots"][-1]["end_seconds"] == 60.0


def test_a_container_with_a_longer_audio_track_discloses_the_mismatch(tmp_path):
    """The admitted container and the analysed visual copy differ.

    The preparation must say both measured durations and must not claim that
    the analysis covers the whole container.
    """
    root = make_root(tmp_path)
    comfy = FakeComfy()
    comfy.history_value = video_history_for(comfy, root / "output")
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        clip = tmp_path / "audio60.mp4"
        if not make_audio_video(clip, video_seconds=58.0, audio_seconds=60.0):
            pytest.skip("ffmpeg is not available in this environment")
        with clip.open("rb") as stream:
            response = client.post("/api/v1/media", headers={"Idempotency-Key": "audio60"},
                                   files={"file": ("audio60.mp4", stream, "video/mp4")})
        assert response.status_code == 201, response.text
        media = response.json()["data"]
        assert media["duration_seconds"] == pytest.approx(60.0, abs=0.2)
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
    assert data["phase"] == "succeeded", data
    warnings = " ".join(data["warnings"])
    # The whole span is not claimed any more.
    assert "覆盖整段时长" not in warnings
    # Both measured facts are stated and the uncovered range is named.
    assert "源容器时长 60" in warnings
    assert "分析副本时长 58" in warnings
    assert "并未覆盖或证明完整" in warnings
    assert "音频没有被分析" in warnings


# ---- WF-QUALITY-01: the fidelity of the original workflow output ----------

FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures"


def archived_fixture() -> dict:
    """The offline archived answer of the real sixty second run.

    It is a fixture of a known source, never a fresh inference and never a
    production fallback.
    """
    return json.loads((FIXTURE_DIR / "nasa-60s-archived-raw.json").read_text(encoding="utf-8"))


def test_the_archived_answer_keeps_its_visual_language_verbatim():
    fixture = archived_fixture()
    cards, warnings = parse_video_answer(fixture["raw"], 60.0)
    assert len(cards) == 4
    original = json.loads(fixture["raw"])["shots"][0]
    card = cards[0]
    for name in ("shot_size", "camera_move", "subject_motion", "lighting", "style"):
        assert card[name] == original[name], name
    # The readonly motion estimate comes from the workflow itself.
    measurements = card["workflow_measurements"]
    assert measurements["camera_label"] == original["camera"]
    assert measurements["pan_px_per_s"] == original["pan_px_per_s"]
    assert measurements["zoom_pct_per_s"] == original["zoom_pct_per_s"]
    assert measurements["source"] == "workflow_reported_global_motion_estimate"
    assert measurements["verified"] is False


def test_the_public_preview_dto_publishes_the_visual_language_verbatim(tmp_path):
    fixture = archived_fixture()
    root = make_root(tmp_path)
    comfy = FakeComfy(history={"status": {"status_str": "success"},
                                "outputs": {"6": {"text": [fixture["raw"]]},
                                             "5": {"text": ["# original video md"]},
                                             "7": {"text": ["original prompts"]},
                                             "8": {"text": ["original summary"]}}})
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload_video(client, tmp_path, name="minute.mp4", seconds=60.0, key="quality")
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
    assert data["phase"] == "succeeded", data
    original = json.loads(fixture["raw"])["shots"][0]
    published = data["shots"][0]
    for name in ("shot_size", "camera_move", "subject_motion", "lighting", "style"):
        assert published[name] == original[name], name
    assert published["workflow_measurements"]["camera_label"] == original["camera"]
    # The original reports of this exact prompt are published with the result.
    reports = data["workflow_reports"]
    assert reports["video_md"] == "# original video md"
    assert reports["prompts"] == "original prompts"
    assert reports["summary"] == "original summary"
    assert reports["source"]["prompt_id"] == data["prompt_id"]
    assert reports["source"]["output_nodes"] == {"video_md": "5", "prompts": "7", "summary": "8"}
    # The original answer itself is untouched.
    assert data["raw"] == fixture["raw"]


def test_a_missing_or_unusable_visual_field_stays_unknown():
    answer = json.dumps({"shots": [{"index": 0, "start": 0.0, "end": 1.0, "description": "画面",
                                    "video_prompt": "提示词", "shot_size": "", "camera_move": 5,
                                    "lighting": None, "style": []}]})
    cards, warnings = parse_video_answer(answer, 4.0)
    card = cards[0]
    assert card["shot_size"] is None
    assert card["camera_move"] is None
    assert card["lighting"] is None
    assert card["style"] is None
    # The required answer stays usable and the unknown fields are named.
    assert card["description"] == "画面"
    assert card["video_prompt"] == "提示词"
    assert len(card["uncertainties"]) == 5
    assert any("景别" in note for note in card["uncertainties"])
    assert any("运镜" in note for note in card["uncertainties"])


def test_the_workflow_reports_are_not_published_without_a_successful_result(tmp_path):
    root = make_root(tmp_path)
    comfy = FakeComfy(history={"status": {"status_str": "error"},
                                "outputs": {"6": {"text": ["not a terminal answer"]},
                                             "5": {"text": ["# original video md"]}}})
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload_video(client, tmp_path, name="minute.mp4", seconds=60.0, key="failed")
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
    assert data["phase"] == "failed"
    # A failed run publishes no report at all.
    assert data["workflow_reports"] is None


def test_the_image_path_has_no_visual_language_fields(tmp_path, png_bytes):
    root = make_root(tmp_path)
    with client_for(tmp_path, FakeComfy(history=image_history()), comfy_root=root) as client:
        media = upload(client, png_bytes).json()["data"]
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
    assert data["phase"] == "succeeded"
    assert data["workflow"] == "image"
    assert data["workflow_reports"] is None
    assert "shot_size" not in data["shots"][0]


def test_the_generated_field_map_and_export_fixture_are_produced_by_the_owner(tmp_path):
    """The field map and the export fixture are generated, not handwritten.

    The public owner runs with the archived answer and the fake Comfy
    transport, and the artifacts it produces are archived next to the source
    fixture with their digests.
    """
    fixture = archived_fixture()
    root = make_root(tmp_path)
    reports = fixture["workflow_reports"]
    comfy = FakeComfy(history={"status": {"status_str": "success"},
                                "outputs": {"6": {"text": [fixture["raw"]]},
                                             "5": {"text": reports["video_md"]},
                                             "7": {"text": reports["prompts"]},
                                             "8": {"text": reports["summary"]}}})
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload_video(client, tmp_path, name="minute.mp4", seconds=60.0, key="generated")
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
    assert data["phase"] == "succeeded"

    original = json.loads(fixture["raw"])["shots"][0]
    field_map = {}
    for name in ("shot_size", "camera_move", "subject_motion", "lighting", "style"):
        field_map[name] = {
            "raw_path": f"shots[].{name}",
            "dto_path": f"shots[].{name}",
            "published": data["shots"][0][name],
            "expected_from_raw": original.get(name),
            "provenance": "model_output_unverified" if name != "camera_move" else "model_estimate",
            "ui": "镜头卡的可编辑字段与来源标记",
            "export": f"shots[].{name} 与 shots[].provenance.{name}",
        }
        assert field_map[name]["published"] == original.get(name), name
    generated = {
        "kind": "GENERATED_BY_THE_PUBLIC_OWNER_WITH_FAKE_COMFY_TRANSPORT",
        "source_fixture": "nasa-60s-archived-raw.json",
        "archived_source_prompt_id": fixture["source"]["archived_prompt_id"],
        "transport_run_prompt_id": data["prompt_id"],
        "field_map": field_map,
        "workflow_measurements": data["shots"][0]["workflow_measurements"],
        "workflow_reports": data["workflow_reports"],
        "export_versions": {"image": "lvw.engine.preview/1", "video": "lvw.engine.preview/2"},
    }
    target = FIXTURE_DIR / "generated-preview-field-map.json"
    target.write_text(json.dumps(generated, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    assert json.loads(target.read_text(encoding="utf-8"))["field_map"]["shot_size"]["published"] == \
        original["shot_size"]


def test_a_number_that_cannot_be_converted_is_unknown_and_not_a_crash():
    """A scalar that overflows a float is unknown; the answer stays usable."""
    answer = json.dumps({"shots": [{"index": 0, "start": 0.0, "end": 1.0, "description": "画面",
        "video_prompt": "提示词", "pan_px_per_s": 10 ** 1000, "zoom_pct_per_s": -2.5,
        "shot_size": "close_up"}]})
    cards, warnings = parse_video_answer(answer, 4.0)
    card = cards[0]
    assert card["workflow_measurements"]["pan_px_per_s"] is None
    # A negative number and a zero stay valid values.
    assert card["workflow_measurements"]["zoom_pct_per_s"] == -2.5
    # The rest of the answer is unaffected.
    assert card["description"] == "画面"
    assert card["video_prompt"] == "提示词"
    assert card["shot_size"] == "close_up"


def test_a_malformed_report_is_unavailable_instead_of_a_coerced_string(tmp_path):
    root = make_root(tmp_path)
    comfy = FakeComfy(history={"status": {"status_str": "success"},
                                "outputs": {"6": {"text": [json.dumps({"shots": [
                                    {"index": 0, "start": 0.0, "end": 1.0, "description": "画面",
                                     "video_prompt": "提示词"}]})]},
                                             "5": {"text": [{"not": "text"}]},
                                             "7": {"text": [False]},
                                             "8": {"text": ["   "]}}})
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload_video(client, tmp_path, name="minute.mp4", seconds=60.0, key="malformed")
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
    assert data["phase"] == "succeeded"
    reports = data["workflow_reports"]
    # A malformed or empty report is unavailable; nothing is coerced into text.
    assert reports["video_md"] is None
    assert reports["prompts"] is None
    assert reports["summary"] is None
    assert reports["source"]["prompt_id"] == data["prompt_id"]


def test_a_report_of_several_text_chunks_keeps_its_content(tmp_path):
    root = make_root(tmp_path)
    comfy = FakeComfy(history={"status": {"status_str": "success"},
                                "outputs": {"6": {"text": [json.dumps({"shots": [
                                    {"index": 0, "start": 0.0, "end": 1.0, "description": "画面",
                                     "video_prompt": "提示词"}]})]},
                                             "5": {"text": ["first line", "second line"]},
                                             "7": {"text": "one text"},
                                             "8": {"text": ["summary text"]}}})
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload_video(client, tmp_path, name="minute.mp4", seconds=60.0, key="chunks")
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
    reports = data["workflow_reports"]
    assert reports["video_md"] == "first line\nsecond line"
    assert reports["prompts"] == "one text"
    assert reports["summary"] == "summary text"


def _unpublishable(value) -> bool:
    """Whether a published value holds a text that cannot be encoded as UTF-8."""
    if isinstance(value, str):
        try:
            value.encode("utf-8")
        except UnicodeEncodeError:
            return True
        return False
    if isinstance(value, dict):
        return any(_unpublishable(item) for item in value.values())
    if isinstance(value, list):
        return any(_unpublishable(item) for item in value)
    return False


def test_a_malformed_optional_value_does_not_break_the_answer(tmp_path):
    """An optional value that cannot be published is unknown, not a crash.

    The raw answer keeps its escaped form, the result stays readable and the
    valid values are published verbatim.
    """
    root = make_root(tmp_path)
    answer = json.dumps({"shots": [{"index": 0, "start": 0.0, "end": 1.0,
        "description": "画面", "video_prompt": "提示词",
        "style": "\ud800", "camera": "\ud800",
        "shot_size": "近景  特写", "lighting": "自然光 \u2600 \ud83c\udf19"}]},
        ensure_ascii=True)
    assert "\\ud800" in answer  # the answer keeps the escaped form
    comfy = FakeComfy(history={"status": {"status_str": "success"},
                                "outputs": {"6": {"text": [answer]},
                                             "5": {"text": ["\ud800 report"]},
                                             "7": {"text": ["第一段", "\ud800"]},
                                             "8": {"text": ["summary"]}}})
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload_video(client, tmp_path, name="minute.mp4", seconds=60.0, key="surrogate")
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
        # The answer of the service is readable.
        again = client.get(f"/api/v1/engine-previews/{created['id']}")
    assert data["phase"] == "succeeded"
    assert again.status_code == 200
    card = data["shots"][0]
    # The malformed optional values are unknown and named.
    assert card["style"] is None
    assert card["workflow_measurements"]["camera_label"] is None
    assert any("视觉风格" in note for note in card["uncertainties"])
    # The valid values are published verbatim, including the spacing.
    assert card["shot_size"] == "近景  特写"
    assert card["lighting"] == "自然光 ☀ 🌙"
    # The required fields of the answer are untouched.
    assert card["description"] == "画面"
    assert card["video_prompt"] == "提示词"
    # A malformed report chunk makes that report unavailable.
    reports = data["workflow_reports"]
    assert reports["video_md"] is None
    assert reports["prompts"] is None
    assert reports["summary"] == "summary"
    # The raw answer keeps its escaped form.
    assert "\\ud800" in data["raw"]
    # Nothing that cannot be published as UTF-8 reaches the answer.
    assert not _unpublishable(again.json())


# ---- A06: the shared Comfy contract -------------------------------------
# The approved scope of CHANGE-A06-SHARED-COMFY-01
# (reports/plan-change-a06-shared-comfy-2026-12-08/a06-scope-overlay-01.json)
# holds four obligations: a literal loopback endpoint only, a history and a
# published result bound to the prompt id of this run, a visible busy or
# unverifiable queue that is never controlled globally, and a cleanup that only
# touches what this run owns.
#
# The doubles of this module answer every call, so a guarantee that lives only
# in a double is never observed: a test that injected a double would still
# pass if the production guarantee behind it were removed. The tests below
# therefore drive the production connector itself over an in-process transport
# that records every request it makes.

@contextlib.contextmanager
def recording_transport(monkeypatch, handler):
    """Route the production connector to an in-process handler.

    The real ``ComfyClient`` is used and only its transport is replaced, so
    the method, the URL and the selection of the answer are the ones of the
    product. No socket is opened and no host is contacted.
    """
    original = engine_preview.httpx.AsyncClient

    def factory(**kwargs):
        kwargs.pop("transport", None)
        return original(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(engine_preview.httpx, "AsyncClient", factory)
    yield


def connected_settings(tmp_path, root, endpoint="http://127.0.0.1:8188") -> Settings:
    """The server side configuration of a local Comfy service."""
    return Settings(data_root=tmp_path / "data", comfy_root=str(root),
                    comfy_endpoint=endpoint)


def test_the_connector_accepts_only_a_literal_loopback_endpoint():
    """A literal loopback address, or no address at all.

    A name that resolves to the local host is not a literal loopback address
    and is refused, and so is a remote host, a path, a credential, a query and
    a fragment. A malformed port is a refusal and not a crash.
    """
    for endpoint in ("http://127.0.0.1:8188", "http://127.0.0.1:8188/",
                     "http://[::1]:8188"):
        assert validate_loopback_endpoint(endpoint) == endpoint
    for endpoint in ("http://example.com:8188", "https://example.com:8188",
                     "http://localhost:8188", "http://10.0.0.5:8188",
                     "http://2130706433:8188", "http://127.0.0.1:8188/api",
                     "http://user:pw@127.0.0.1:8188", "http://127.0.0.1:8188?x=1",
                     "http://127.0.0.1:8188#fragment", "ftp://127.0.0.1:8188",
                     "http://127.0.0.1", "", "   "):
        with pytest.raises(AppError) as error:
            validate_loopback_endpoint(endpoint)
        assert error.value.code == "ORIGIN_FORBIDDEN", endpoint
    for endpoint in ("http://127.0.0.1:99999", "http://127.0.0.1:not-a-port"):
        with pytest.raises(AppError) as error:
            validate_loopback_endpoint(endpoint)
        assert error.value.code == "INVALID_REQUEST", endpoint


@pytest.mark.parametrize("endpoint,code", [
    ("http://example.com:8188", "ORIGIN_FORBIDDEN"),
    ("http://localhost:8188", "ORIGIN_FORBIDDEN"),
    ("http://127.0.0.1:8188/api", "ORIGIN_FORBIDDEN"),
    ("http://127.0.0.1:not-a-port", "INVALID_REQUEST"),
])
def test_a_configured_endpoint_that_is_not_a_literal_loopback_is_refused_before_any_request(
        tmp_path, png_bytes, monkeypatch, endpoint, code):
    """The configured endpoint is the one the product talks to.

    A remote or a malformed endpoint must fail before a single request leaves
    this process, and the refusal must give the admission back so that the
    next request is not blocked by a leaked reservation.
    """
    built = []

    def forbidden(**kwargs):
        built.append(kwargs)
        raise AssertionError("no request may leave a refused endpoint")

    monkeypatch.setattr(engine_preview.httpx, "AsyncClient", forbidden)
    root = make_root(tmp_path)
    settings = connected_settings(tmp_path, root, endpoint=endpoint)
    app = create_app(settings, provider=FakeProvider(), runtime=FakeRuntime())
    with TestClient(app) as client:
        status = client.get("/api/v1/engine-previews/status").json()["data"]
        assert status["reason"] == code
        assert status["available"] is False
        media = upload(client, png_bytes).json()["data"]
        response = submit_preview(client, media["id"])
        assert response.status_code == 422
        assert response.json()["error"]["code"] == code
        # The refusal gave the admission back.
        assert client.app.state.engine_previews.busy() is False
    # The endpoint was refused before a transport was ever built.
    assert built == []


def test_the_production_client_reads_only_the_entry_of_the_requested_prompt_id(monkeypatch):
    """The history of a run is the entry of its own prompt id.

    A shared service answers with the entries of more than one run. The
    connector asks for one identifier and must select the entry of exactly
    that identifier; an identifier it did not ask for is never returned and
    never published.
    """
    requested = []

    def handler(request):
        requested.append((request.method, request.url.path))
        return httpx.Response(200, json={
            "prompt-a": {"status": {"status_str": "success"}},
            "prompt-b": {"status": {"status_str": "error"}},
        })

    with recording_transport(monkeypatch, handler):
        client = ComfyClient("http://127.0.0.1:8188")
        entry = asyncio.run(client.history("prompt-a"))
        missing = asyncio.run(client.history("prompt-c"))
    assert entry["status"]["status_str"] == "success"
    assert missing is None
    assert requested == [("GET", "/history/prompt-a"), ("GET", "/history/prompt-c")]


def test_the_production_connector_does_not_follow_a_redirect_to_another_host(monkeypatch):
    """A configured local service cannot be swapped for another host.

    The transport reads no environment proxy and follows no redirect, so a
    local answer cannot move the traffic to a remote host.
    """
    requested = []

    def handler(request):
        requested.append(str(request.url))
        return httpx.Response(307, headers={"location": "http://example.com:8188/object_info"})

    with recording_transport(monkeypatch, handler):
        client = ComfyClient("http://127.0.0.1:8188")
        with pytest.raises(AppError):
            asyncio.run(client.object_info())
    # The redirect was not followed and the other host was never requested.
    assert requested == ["http://127.0.0.1:8188/object_info"]


class PromptBoundComfy(FakeComfy):
    """A double that serves a history entry by its own prompt id.

    It models the selection of the production client, so a run can only
    receive the answer of the identifier it asked for. The identifiers it was
    asked for are recorded, so a test can see which one was used.
    """

    def __init__(self, entries, submit_prompt_id="prompt-test-1", **kwargs):
        super().__init__(**kwargs)
        self.entries = entries
        self.submit_prompt_id = submit_prompt_id
        self.history_prompt_ids = []

    async def submit(self, graph):
        self.calls.append("submit")
        self.submissions.append(graph)
        return {"prompt_id": self.submit_prompt_id}

    async def history(self, prompt_id, timeout_seconds=None):
        self.calls.append("history")
        self.history_calls += 1
        self.history_prompt_ids.append(prompt_id)
        return self.entries.get(prompt_id)


FOREIGN_ANSWER = json.dumps({
    "observations": ["画面中央是另一处场景里的另一只立方体"],
    "camera": {"shot": "中景", "angle": "平视"},
    "positive_prompt": "另一只方块",
    "negative_prompt": "blur, watermark",
    "uncertainties": [],
}, ensure_ascii=False)


def test_the_history_of_a_run_is_read_for_its_own_prompt_id(tmp_path, png_bytes):
    """The identifier of the submission is the identifier of the history.

    The published answer is the one of that identifier and of no other one.
    """
    root = make_root(tmp_path)
    comfy = PromptBoundComfy(entries={"prompt-test-1": image_history()})
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload(client, png_bytes).json()["data"]
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
    assert data["phase"] == "succeeded", data
    assert data["prompt_id"] == "prompt-test-1"
    # The history was read for exactly the identifier of this submission.
    assert comfy.history_prompt_ids
    assert set(comfy.history_prompt_ids) == {"prompt-test-1"}
    # The published answer is the one that was served for that identifier.
    assert "钴蓝色" in data["shots"][0]["description"]
    assert "另一处场景" not in data["shots"][0]["description"]


def test_the_answer_of_another_run_is_never_published(tmp_path, png_bytes, monkeypatch):
    """A history entry of somebody else is not the result of this run.

    The entry of another identifier is never requested and never published,
    and the run of this LVW stays unknown instead of borrowing a result.
    """
    monkeypatch.setattr(engine_preview, "PREVIEW_TIMEOUT_SECONDS", 0.5)
    monkeypatch.setattr(engine_preview, "POLL_INTERVAL_SECONDS", 0.01)
    root = make_root(tmp_path)
    comfy = PromptBoundComfy(entries={"other-run-id": image_history(FOREIGN_ANSWER)})
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload(client, png_bytes).json()["data"]
        created = submit_preview(client, media["id"]).json()["data"]
        data = wait_terminal(client, created["id"])
    assert data["phase"] == "failed"
    assert data["error"]["code"] == "ENGINE_TIMEOUT"
    assert data["shots"] == []
    assert data["raw"] is None
    # The identifier of the other run was never requested.
    assert "other-run-id" not in comfy.history_prompt_ids
    assert set(comfy.history_prompt_ids) == {"prompt-test-1"}


def test_a_busy_or_an_unverifiable_queue_is_surfaced_by_the_public_status(tmp_path):
    """A busy or an unverifiable queue is visible, and nothing is submitted.

    A malformed queue is never read as an idle queue, so the state of the
    shared service is reported as unknown instead of as free.
    """
    root = make_root(tmp_path)
    busy = FakeComfy(history=image_history(),
                     queue={"queue_running": [{"prompt_id": "external"}], "queue_pending": []})
    with client_for(tmp_path, busy, comfy_root=root) as client:
        data = client.get("/api/v1/engine-previews/status").json()["data"]
        assert data["queue_busy"] is True
        assert data["reason"] == "QUEUE_BUSY"
        assert "队列" in data["message"]
        assert "submit" not in busy.calls
    malformed = FakeComfy(history=image_history(), queue={})
    with client_for(tmp_path, malformed, comfy_root=root) as client:
        data = client.get("/api/v1/engine-previews/status").json()["data"]
        assert data["queue_busy"] is True
        assert data["reason"] == "QUEUE_UNVERIFIED"
        assert data["available"] is False
        assert "队列" in data["message"]
        assert "submit" not in malformed.calls


def test_the_production_connector_uses_no_global_control_of_the_shared_service(
        tmp_path, png_bytes, monkeypatch):
    """The shared service is read and used, never controlled.

    LVW reads the metadata and the queue of the shared service, submits one
    graph and reads the history of that graph. It never clears the queue and
    never interrupts, frees, unloads or stops anything, and every request
    stays on the configured loopback address.
    """
    requests = []

    def handler(request):
        requests.append((request.method, request.url.path, str(request.url)))
        path = request.url.path
        if path == "/object_info":
            return httpx.Response(200, json=object_info())
        if path == "/queue":
            return httpx.Response(200, json={"queue_running": [], "queue_pending": []})
        if path == "/prompt":
            return httpx.Response(200, json={"prompt_id": "prompt-test-1"})
        if path == "/history/prompt-test-1":
            return httpx.Response(200, json={"prompt-test-1": image_history()})
        return httpx.Response(404, json={})

    root = make_root(tmp_path)
    with recording_transport(monkeypatch, handler):
        settings = connected_settings(tmp_path, root)
        app = create_app(settings, provider=FakeProvider(), runtime=FakeRuntime(),
                         comfy_model_digest_expectations=model_fixture_digests(root))
        with TestClient(app) as client:
            media = upload(client, png_bytes).json()["data"]
            created = submit_preview(client, media["id"]).json()["data"]
            data = wait_terminal(client, created["id"])
    assert data["phase"] == "succeeded", data
    assert data["prompt_id"] == "prompt-test-1"
    assert data["shots"] and "钴蓝色" in data["shots"][0]["description"]
    # The whole exchange is the four endpoints of the connector and nothing else.
    assert {(method, path) for method, path, _ in requests} == {
        ("GET", "/object_info"), ("GET", "/queue"), ("POST", "/prompt"),
        ("GET", "/history/prompt-test-1")}
    # Every request stayed on the configured loopback service.
    assert all(url.startswith("http://127.0.0.1:8188/") for _, _, url in requests)
    # The graph was submitted once and its history was read for its own id.
    assert sum(1 for method, path, _ in requests if path == "/prompt") == 1
