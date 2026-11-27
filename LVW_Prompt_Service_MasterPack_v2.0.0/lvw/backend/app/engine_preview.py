"""Optional Comfy/Qwen workflow preview bridge.

This module is the only place in LVW that knows the external engine. It owns

* the two fixed workflow graphs (``lvw/backend/app/workflows/*.json``),
* the fixed model identity of the preview profile,
* a loopback-only HTTP client (no environment proxy, no redirect),
* the bounded CPU preparation of a video analysis copy,
* the whitelist parser of the model answer,
* the per run temporary files and their scoped cleanup.

The bridge never loads a model, never starts a service and never stops work
that belongs to somebody else. Cancelling a preview withdraws the publication
intent; it is never a claim that the remote inference stopped.

The graphs are a copy of the verified local skill assets
(``comfy-media-prompt-reverse``). No runtime path depends on that personal
skill directory.
"""
from __future__ import annotations

import asyncio
import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote, urlsplit

import httpx

from pydantic import Field

from .config import Settings
from .errors import AppError
from .media import MediaStore
from .models import StrictModel

PROFILE_ID = "comfy-qwen35-9b-v1"
MODEL_LOGICAL_NAME = "Qwen3.5-9B-abliterated_int8_convrot"
MODEL_FILE_NAME = "Qwen3.5-9B-abliterated_int8_convrot.safetensors"
MODEL_SHA256 = "e7ba909fd9d9e2557eb566e00ffb34226706f3e7425dc3f187246382edc282f6"
CLIP_TYPE = "minimax"
CLIENT_ID = "lvw-engine-preview"

IMAGE = "image"
VIDEO = "video"

WORKFLOW_DIR = Path(__file__).resolve().parent / "workflows"
REQUIRED_NODES = {
    IMAGE: ("LoadImage", "CLIPLoader", "TextGenerateV2", "ShowText|pysssss"),
    VIDEO: ("LoadVideo", "GetVideoComponents", "CLIPLoader", "ReaVideoBreakdown",
            "ShowText|pysssss", "SaveImage"),
}
# Node that carries the machine answer of each fixed graph.
JSON_NODE = {IMAGE: "5", VIDEO: "6"}
KEYFRAME_NODE = {IMAGE: None, VIDEO: "9"}

IMAGE_REQUIRED_FIELDS = ("observations", "camera", "positive_prompt",
                         "negative_prompt", "uncertainties")

VIDEO_MAX_SECONDS = 10.0
VIDEO_MAX_BYTES = 256 * 1024 * 1024
VIDEO_LONG_EDGE = 640
VIDEO_FPS = 8
VIDEO_MAX_FRAMES = 80
HTTP_TIMEOUT_SECONDS = 90
PREVIEW_TIMEOUT_SECONDS = 900
POLL_INTERVAL_SECONDS = 2.0

WINDOWS_DRIVE = re.compile(r"^([A-Za-z]):[\\/](.*)$")
WSL_DRIVE = re.compile(r"^/mnt/([A-Za-z])/(.*)$")


class EnginePreviewRequest(StrictModel):
    """The only accepted request. No client URL, model path, graph or file."""

    media_id: str = Field(min_length=1, max_length=128)
    profile_id: str = Field(min_length=1, max_length=128)


def resolve_host_path(value) -> Path:
    """Resolve a configured path on this host.

    The shared Comfy root is one configuration value that may be written for
    the other operating system of the same machine. A Windows path is mapped
    to its WSL mount on POSIX and a WSL mount is mapped back to its drive
    letter on Windows, so the same configuration means the same directory.
    """
    text = str(value)
    if os.name == "nt":
        wsl = WSL_DRIVE.match(text)
        if wsl:
            return Path(f"{wsl.group(1).upper()}:\\{wsl.group(2).replace('/', chr(92))}")
        return Path(text)
    windows = WINDOWS_DRIVE.match(text)
    if windows:
        rest = windows.group(2).replace("\\", "/")
        return Path("/mnt/" + windows.group(1).lower() + "/" + rest)
    return Path(text)


def _parse_rate(value) -> float:
    if not isinstance(value, str) or "/" not in value:
        return 0.0
    numerator, denominator = value.split("/", 1)
    try:
        denominator_value = float(denominator)
        return float(numerator) / denominator_value if denominator_value else 0.0
    except ValueError:
        return 0.0


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


class ComfyClient:
    """Loopback-only ComfyUI client.

    The endpoint is a server side configuration. The transport never reads an
    environment proxy and never follows a redirect, so a configured local
    service cannot be swapped for another host.
    """

    def __init__(self, endpoint: str, timeout_seconds: int = HTTP_TIMEOUT_SECONDS):
        parsed = urlsplit(endpoint)
        if not (parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "::1"}
                and parsed.port is not None and parsed.path in {"", "/"}
                and not parsed.query and not parsed.fragment and not parsed.username):
            raise AppError("ORIGIN_FORBIDDEN", "Comfy 只能使用本机 loopback 地址", status_code=503)
        self.endpoint = endpoint.rstrip("/")
        self.timeout_seconds = timeout_seconds

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=self.timeout_seconds, trust_env=False,
                                 follow_redirects=False)

    async def object_info(self) -> dict:
        try:
            async with self._client() as client:
                response = await client.get(self.endpoint + "/object_info")
                response.raise_for_status()
                value = response.json()
        except httpx.TimeoutException as exc:
            raise AppError("ENGINE_UNAVAILABLE", "本机 Comfy 服务响应超时", status_code=503,
                           retryable=True) from exc
        except httpx.HTTPError as exc:
            raise AppError("ENGINE_UNAVAILABLE", "无法连接本机 Comfy 服务", status_code=503,
                           retryable=True) from exc
        except ValueError as exc:
            raise AppError("ENGINE_PROTOCOL", "Comfy 节点元数据不是 JSON", status_code=503) from exc
        if not isinstance(value, dict):
            raise AppError("ENGINE_PROTOCOL", "Comfy 节点元数据格式无效", status_code=503)
        return value

    async def queue(self) -> dict:
        try:
            async with self._client() as client:
                response = await client.get(self.endpoint + "/queue")
                response.raise_for_status()
                value = response.json()
        except httpx.TimeoutException as exc:
            raise AppError("ENGINE_UNAVAILABLE", "本机 Comfy 队列响应超时", status_code=503,
                           retryable=True) from exc
        except httpx.HTTPError as exc:
            raise AppError("ENGINE_UNAVAILABLE", "无法读取本机 Comfy 队列", status_code=503,
                           retryable=True) from exc
        except ValueError as exc:
            raise AppError("ENGINE_PROTOCOL", "Comfy 队列不是 JSON", status_code=503) from exc
        if not isinstance(value, dict):
            raise AppError("ENGINE_PROTOCOL", "Comfy 队列格式无效", status_code=503)
        return value

    async def submit(self, graph: dict) -> dict:
        """Submit one fixed graph.

        A transport failure after the request left the host is *not* a proven
        rejection: the caller must treat it as an unknown execution and must
        never submit the same run again.
        """
        payload = {"prompt": graph, "client_id": CLIENT_ID}
        try:
            async with self._client() as client:
                response = await client.post(self.endpoint + "/prompt", json=payload)
        except httpx.TimeoutException as exc:
            raise AppError("SUBMISSION_UNKNOWN", "提交结果未知：Comfy 未在时限内确认", status_code=503) from exc
        except httpx.HTTPError as exc:
            raise AppError("SUBMISSION_UNKNOWN", "提交结果未知：无法确认 Comfy 是否已接收",
                           status_code=503) from exc
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            # A 4xx answer is a proven rejection of this graph. Anything else
            # leaves the execution of this run unknown.
            if 400 <= exc.response.status_code < 500:
                raise AppError("ENGINE_REJECTED", "Comfy 拒绝了本次工作流", status_code=502,
                               details={"status_code": exc.response.status_code}) from exc
            raise AppError("SUBMISSION_UNKNOWN", "提交结果未知：Comfy 回包不是成功确认",
                           status_code=503) from exc
        try:
            value = response.json()
        except ValueError as exc:
            raise AppError("SUBMISSION_UNKNOWN", "提交结果未知：Comfy 回包不是 JSON",
                           status_code=503) from exc
        if not isinstance(value, dict):
            raise AppError("SUBMISSION_UNKNOWN", "提交结果未知：Comfy 回包格式无效",
                           status_code=503)
        return value

    async def history(self, prompt_id: str) -> dict | None:
        try:
            async with self._client() as client:
                response = await client.get(self.endpoint + "/history/" + quote(prompt_id, safe=""))
                response.raise_for_status()
                value = response.json()
        except httpx.TimeoutException as exc:
            raise AppError("ENGINE_UNAVAILABLE", "读取 Comfy 执行记录超时", status_code=503,
                           retryable=True) from exc
        except httpx.HTTPError as exc:
            raise AppError("ENGINE_UNAVAILABLE", "无法读取 Comfy 执行记录", status_code=503,
                           retryable=True) from exc
        except ValueError as exc:
            raise AppError("ENGINE_PROTOCOL", "Comfy 执行记录不是 JSON", status_code=503) from exc
        if not isinstance(value, dict):
            raise AppError("ENGINE_PROTOCOL", "Comfy 执行记录格式无效", status_code=503)
        entry = value.get(prompt_id)
        return entry if isinstance(entry, dict) else None


def model_options(info: dict) -> list[str]:
    """The registered CLIP model names of the running service."""
    loader = info.get("CLIPLoader")
    if not isinstance(loader, dict):
        return []
    spec = loader.get("input", {}).get("required", {}).get("clip_name")
    if not isinstance(spec, list) or not spec:
        return []
    first = spec[0]
    if isinstance(first, list):
        return [str(item) for item in first]
    if len(spec) > 1 and isinstance(spec[1], dict):
        return [str(item) for item in spec[1].get("options", [])]
    return []


REFUSAL_MARKERS = ("i cannot", "i can't", "i'm unable", "i am unable", "unable to assist",
                   "cannot assist", "as an ai", "sorry, i", "i am sorry", "i'm sorry",
                   "无法分析", "不能分析", "无法协助", "不能协助", "抱歉")
REPLACEMENT = "�"
REPEATED_PUNCTUATION = re.compile(r"([，。！？、,.;:!?~～\-_=*#|/\\])\1{4,}")
CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def garbage_reason(text: str) -> str | None:
    """Return why a model answer is unusable, or None when it looks usable.

    The check is intentionally conservative: it rejects empty answers, broken
    decodes, long punctuation runs and degenerate repetitions. It never
    rewrites the answer and never decides that an answer is visually correct.
    """
    if not isinstance(text, str):
        return "not_text"
    value = text.strip()
    if not value:
        return "empty"
    if REPLACEMENT in value:
        return "replacement_character"
    if CONTROL_CHARACTERS.search(value):
        return "control_characters"
    if REPEATED_PUNCTUATION.search(value):
        return "repeated_punctuation"
    if len(value) >= 24 and len(set(value)) / len(value) < 0.08:
        return "repetitive_text"
    lowered = " ".join(value.lower().split())
    for marker in REFUSAL_MARKERS:
        if marker in lowered:
            return "refusal"
    return None


def extract_json(raw: str) -> dict:
    text = raw.split("</think>")[-1].strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text).strip()
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start < 0 or end <= start:
            raise AppError("PARSE_PARTIAL", "模型回答不是 JSON 对象", status_code=503)
        try:
            value = json.loads(text[start:end + 1])
        except json.JSONDecodeError as exc:
            raise AppError("PARSE_PARTIAL", "模型回答不是 JSON 对象", status_code=503) from exc
    if not isinstance(value, dict):
        raise AppError("PARSE_PARTIAL", "模型回答不是 JSON 对象", status_code=503)
    return value


def _render_text(value) -> str:
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (int, float)):
        return str(value)
    return ""


def _render_list(value) -> list[str]:
    if isinstance(value, list):
        return [item.strip() for item in value if isinstance(item, str) and item.strip()]
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    return []


def _render_mapping(value) -> str:
    if isinstance(value, dict):
        parts = []
        for key in sorted(value):
            rendered = _render_text(value[key])
            if rendered:
                parts.append(f"{key}: {rendered}")
        return "\n".join(parts)
    return _render_text(value)


def node_text(history: dict, node_id: str) -> str:
    outputs = history.get("outputs")
    node = outputs.get(node_id) if isinstance(outputs, dict) else None
    text = node.get("text") if isinstance(node, dict) else None
    if isinstance(text, list):
        return "\n".join(str(item) for item in text)
    if isinstance(text, str):
        return text
    return ""


def history_status(entry) -> str | None:
    """The terminal status of a history entry, or None when it is not terminal.

    A history record that merely exists is not a terminal state. Only the
    status string of the service proves that this prompt reached its end.
    """
    status = entry.get("status") if isinstance(entry, dict) else None
    if not isinstance(status, dict):
        return None
    value = status.get("status_str")
    return value if isinstance(value, str) and value in {"success", "error"} else None


def _checked_text(value: str, label: str) -> str:
    reason = garbage_reason(value)
    if reason:
        raise AppError("PARSE_PARTIAL", f"{label} 不可用（{reason}）", status_code=503)
    return value.strip()


def parse_image_answer(raw: str) -> list[dict]:
    """Normalize the fixed photo workflow answer into one shot card."""
    reason = garbage_reason(raw)
    if reason:
        raise AppError("PARSE_PARTIAL", f"模型回答不可用（{reason}）", status_code=503)
    payload = extract_json(raw)
    missing = [name for name in IMAGE_REQUIRED_FIELDS if name not in payload]
    if missing:
        raise AppError("PARSE_PARTIAL", "模型回答缺少字段：" + "、".join(missing), status_code=503)
    positive = payload.get("positive_prompt")
    if not isinstance(positive, str) or not positive.strip():
        raise AppError("PARSE_PARTIAL", "模型回答缺少正向提示词", status_code=503)
    observations = _render_list(payload.get("observations"))
    description = "；".join(observations)
    if not description.strip():
        raise AppError("PARSE_PARTIAL", "模型回答没有可用的画面描述", status_code=503)
    return [{
        "index": 0,
        "description": _checked_text(description, "画面描述"),
        "positive_prompt": _checked_text(positive, "正向提示词"),
        "negative_prompt": _render_text(payload.get("negative_prompt")),
        "camera": _render_mapping(payload.get("camera")),
        "uncertainties": _render_list(payload.get("uncertainties")),
        "start_seconds": None,
        "end_seconds": None,
        "source": f"comfy-workflow/{PROFILE_ID}/TextGenerateV2",
    }]


def parse_video_answer(raw: str, duration_seconds: float | None = None) -> tuple[list[dict], list[str]]:
    """Whitelist read the fixed video workflow answer.

    Only index, start, end, description and video_prompt are read. A fallback
    placeholder, an error field or an incomplete shot is a failure, and the
    original answer stays available as the failure diagnostic.
    """
    warnings: list[str] = []
    reason = garbage_reason(raw)
    if reason:
        raise AppError("PARSE_PARTIAL", f"模型回答不可用（{reason}）", status_code=503)
    payload = extract_json(raw)
    errors = payload.get("errors")
    if errors:
        raise AppError("PARSE_PARTIAL", "工作流返回了错误：" + str(errors)[:200], status_code=503)
    shots = payload.get("shots")
    if not isinstance(shots, list) or not shots:
        raise AppError("PARSE_PARTIAL", "工作流没有返回镜头", status_code=503)
    limit = (duration_seconds + 1.0) if duration_seconds else None
    cards: list[dict] = []
    for index, item in enumerate(shots):
        if not isinstance(item, dict):
            raise AppError("PARSE_PARTIAL", f"第{index + 1}个镜头结构无效", status_code=503)
        if "_error" in item or "_raw" in item:
            raise AppError("PARSE_PARTIAL", f"第{index + 1}个镜头是回退占位内容", status_code=503)
        video_prompt = item.get("video_prompt")
        if not isinstance(video_prompt, str) or not video_prompt.strip():
            raise AppError("PARSE_PARTIAL", f"第{index + 1}个镜头缺少视频提示词", status_code=503)
        description = item.get("description")
        description = description.strip() if isinstance(description, str) else ""
        if not description:
            warnings.append(f"第{index + 1}个镜头没有描述字段，只保留视频提示词。")
        start = _trusted_seconds(item.get("start"))
        end = _trusted_seconds(item.get("end"))
        if start is not None and end is not None and end < start:
            start, end = None, None
        if limit is not None and end is not None and end > limit:
            warnings.append(f"第{index + 1}个镜头时间超出本次分析副本时长，已忽略该时间。")
            start, end = None, None
        cards.append({
            "index": index,
            "description": _checked_text(description, f"第{index + 1}个镜头描述") if description else "",
            "video_prompt": _checked_text(video_prompt, f"第{index + 1}个镜头视频提示词"),
            "positive_prompt": "",
            "negative_prompt": "",
            "camera": "",
            "uncertainties": [],
            "start_seconds": start,
            "end_seconds": end,
            "source": f"comfy-workflow/{PROFILE_ID}/ReaVideoBreakdown",
        })
    return cards, warnings


def _trusted_seconds(value) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    if number < 0 or number != number or number in (float("inf"), float("-inf")):
        return None
    return round(number, 4)


@dataclass
class PreviewRecord:
    id: str
    media_id: str
    media_sha256: str
    media_kind: str
    profile_id: str
    model: str
    workflow: str
    token: str
    phase: str = "queued"
    execution_state: str = "not_started"
    prompt_id: str | None = None
    shots: list = field(default_factory=list)
    raw: str | None = None
    warnings: list = field(default_factory=list)
    error: dict | None = None
    cleanup_state: str = "not_started"
    input_copy_sha256: str | None = None
    keyframes: list = field(default_factory=list)
    created_at: float = 0.0
    updated_at: float = 0.0
    cancel_requested: bool = False
    scoped_paths: list = field(default_factory=list)
    analysis_duration: float | None = None


def preview_dto(record: PreviewRecord) -> dict:
    return {
        "id": record.id,
        "media_id": record.media_id,
        "media_sha256": record.media_sha256,
        "input_copy_sha256": record.input_copy_sha256,
        "profile_id": record.profile_id,
        "model": record.model,
        "workflow": record.workflow,
        "phase": record.phase,
        "execution_state": record.execution_state,
        "prompt_id": record.prompt_id,
        "shots": record.shots,
        "raw": record.raw,
        "warnings": record.warnings,
        "error": record.error,
        "cleanup_state": record.cleanup_state,
        "keyframes": record.keyframes,
        "created_at": record.created_at,
        "updated_at": record.updated_at,
    }


class EnginePreviewService:
    """One serialized preview owner with explicit cleanup and late answers."""

    def __init__(self, media: MediaStore, settings: Settings, client=None,
                 conflict_probe=None, client_factory=ComfyClient):
        self.media = media
        self.settings = settings
        self.previews: dict[str, PreviewRecord] = {}
        self._client = client
        self._client_factory = client_factory
        self.conflict_probe = conflict_probe
        self._admission: str | None = None
        self._admission_note: str | None = None
        self._tasks: set[asyncio.Task] = set()
        self._assets: dict[str, dict] = {}

    # ---- shared roots -------------------------------------------------
    def roots(self) -> tuple[Path | None, Path | None]:
        if self.settings.comfy_root is None:
            return None, None
        base = resolve_host_path(self.settings.comfy_root)
        return base / "input", base / "output"

    def _client_instance(self) -> ComfyClient:
        if self._client is not None:
            return self._client
        return self._client_factory(self.settings.comfy_endpoint,
                                    self.settings.comfy_timeout_seconds)

    def _asset(self, workflow: str) -> dict:
        if workflow not in self._assets:
            path = WORKFLOW_DIR / f"{workflow}.json"
            self._assets[workflow] = json.loads(path.read_text(encoding="utf-8"))
        return copy.deepcopy(self._assets[workflow])

    # ---- status -------------------------------------------------------
    async def status(self) -> dict:
        result = {
            "profile_id": PROFILE_ID,
            "model": self.settings.comfy_model,
            "model_logical_name": MODEL_LOGICAL_NAME,
            "model_sha256": MODEL_SHA256,
            "available": False,
            "reason": None,
            "message": None,
            "required_nodes": list(REQUIRED_NODES[IMAGE]) + list(REQUIRED_NODES[VIDEO]),
            "workflows": {name: list(nodes) for name, nodes in REQUIRED_NODES.items()},
            "queue_busy": None,
            "comfy_root_configured": self.settings.comfy_root is not None,
            "endpoint": self.settings.comfy_endpoint,
            "admission_blocked": self._admission is not None,
            "admission_note": self._admission_note,
            "capability_note": "服务可达只说明节点与模型已登记，不等于视觉质量；真实能力需要一次真实推理确认。",
        }
        if self.settings.comfy_root is None:
            result["reason"] = "COMFY_ROOT_NOT_CONFIGURED"
            result["message"] = "未配置本机 Comfy 根目录，工作流预览不可用。"
            return result
        input_root, _ = self.roots()
        if input_root is None or not input_root.is_dir():
            result["reason"] = "COMFY_ROOT_UNAVAILABLE"
            result["message"] = "配置的 Comfy 根目录没有可用的 input 目录。"
            return result
        try:
            client = self._client_instance()
            info = await client.object_info()
        except AppError as error:
            result["reason"] = error.code
            result["message"] = error.message
            return result
        missing = [node for node in REQUIRED_NODES[IMAGE] + REQUIRED_NODES[VIDEO]
                   if node not in info]
        if missing:
            result["reason"] = "REQUIRED_NODES_MISSING"
            result["message"] = "缺少工作流节点：" + "、".join(missing)
            result["missing_nodes"] = missing
            return result
        options = model_options(info)
        if not options:
            result["reason"] = "MODEL_REGISTRY_UNREADABLE"
            result["message"] = "无法读取 CLIPLoader 的模型登记信息。"
            return result
        if self.settings.comfy_model not in options:
            result["reason"] = "MODEL_NOT_INSTALLED"
            result["message"] = "本机没有登记指定模型：" + self.settings.comfy_model
            result["available_models"] = options[:50]
            return result
        try:
            queue = await self._client_instance().queue()
            result["queue_busy"] = bool(queue.get("queue_running") or queue.get("queue_pending"))
        except AppError:
            result["queue_busy"] = None
        result["available"] = True
        return result

    # ---- submission ----------------------------------------------------
    def busy(self) -> bool:
        return self._admission is not None

    def assert_idle(self) -> None:
        if self._admission is not None:
            raise AppError("RESOURCE_BUSY", self._admission_note or
                           "工作流预览正在执行，请先等待其终态或取消", status_code=409)

    def _reserve(self) -> None:
        """Take the admission before the first await.

        The reservation is synchronous, so two overlapping requests can never
        both pass the idle check. It is only given back when the request was
        refused before it owned an execution.
        """
        if self._admission is not None:
            raise AppError("RESOURCE_BUSY", self._admission_note or
                           "工作流预览正在执行，请先等待其终态或取消", status_code=409)
        self._admission = "reserved"
        self._admission_note = None

    async def submit(self, media_id: str, profile_id: str) -> dict:
        if profile_id != PROFILE_ID:
            raise AppError("INVALID_REQUEST", "未知的工作流预览 profile", status_code=422)
        self._reserve()
        try:
            if self.conflict_probe is not None:
                reason = self.conflict_probe()
                if reason:
                    raise AppError("RESOURCE_BUSY", f"当前不能启动工作流预览：{reason}", status_code=409)
            media, path = self.media.get(media_id)
            # The preflight happens before the request is accepted, so a busy
            # queue, a missing node or a missing model is an explicit refusal
            # and never a silent later failure.
            await self._preflight(media.kind)
            # The legacy owner may have taken the machine while the preflight
            # was awaited. The check is repeated before this run owns it.
            if self.conflict_probe is not None:
                reason = self.conflict_probe()
                if reason:
                    raise AppError("RESOURCE_BUSY", f"当前不能启动工作流预览：{reason}", status_code=409)
        except BaseException:
            if self._admission == "reserved":
                self._admission = None
                self._admission_note = None
            raise
        now = time.time()
        record = PreviewRecord(
            id="prv_" + uuid.uuid4().hex, media_id=media.id, media_sha256=media.sha256,
            media_kind=media.kind, profile_id=profile_id, model=self.settings.comfy_model,
            workflow=IMAGE if media.kind == "image" else VIDEO, token=uuid.uuid4().hex,
            created_at=now, updated_at=now)
        self.previews[record.id] = record
        self._admission = record.id
        task = asyncio.create_task(self._execute(record, path))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return preview_dto(record)

    async def _preflight(self, kind: str) -> None:
        input_root, _ = self.roots()
        if input_root is None:
            raise AppError("COMFY_ROOT_NOT_CONFIGURED", "未配置本机 Comfy 根目录，工作流预览不可用",
                           status_code=503)
        if not input_root.is_dir():
            raise AppError("COMFY_ROOT_UNAVAILABLE", "配置的 Comfy input 目录不存在", status_code=503)
        client = self._client_instance()
        info = await client.object_info()
        missing = [node for node in REQUIRED_NODES[kind] if node not in info]
        if missing:
            raise AppError("REQUIRED_NODES_MISSING", "缺少工作流节点：" + "、".join(missing),
                           status_code=503, details={"missing_nodes": missing})
        options = model_options(info)
        if self.settings.comfy_model not in options:
            raise AppError("MODEL_NOT_INSTALLED", "本机没有登记指定模型：" + self.settings.comfy_model,
                           status_code=503)
        queue = await client.queue()
        if queue.get("queue_running") or queue.get("queue_pending"):
            raise AppError("RESOURCE_BUSY", "Comfy 队列正在忙，本轮没有提交", status_code=409)

    def get(self, preview_id: str) -> dict:
        record = self.previews.get(preview_id)
        if record is None:
            raise AppError("PREVIEW_NOT_FOUND", "找不到工作流预览", status_code=404)
        return preview_dto(record)

    def cancel(self, preview_id: str) -> dict:
        record = self.previews.get(preview_id)
        if record is None:
            raise AppError("PREVIEW_NOT_FOUND", "找不到工作流预览", status_code=404)
        if record.phase in {"succeeded", "failed", "cancelled"}:
            return preview_dto(record)
        record.cancel_requested = True
        record.phase = "cancelled"
        record.updated_at = time.time()
        record.warnings.append("已撤销本次结果发布；这不代表远端推理已经停止。")
        return preview_dto(record)

    async def close(self) -> None:
        for record in self.previews.values():
            if record.phase not in {"succeeded", "failed", "cancelled"}:
                record.cancel_requested = True
                record.phase = "cancelled"
                record.warnings.append("工作台关闭，撤销了未完成预览的发布；远端推理状态未知。")
        pending = [task for task in self._tasks if task is not asyncio.current_task()]
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)

    # ---- execution -----------------------------------------------------
    async def _execute(self, record: PreviewRecord, path: Path) -> None:
        try:
            await self._run(record, path)
        except AppError as error:
            if record.phase != "cancelled":
                record.phase = "failed"
            record.error = {"code": error.code, "message": error.message,
                            "retryable": error.retryable, "details": error.details}
            if error.code == "SUBMISSION_UNKNOWN":
                record.execution_state = "unknown"
            elif record.execution_state == "running":
                record.execution_state = "unknown"
        except Exception:
            if record.phase != "cancelled":
                record.phase = "failed"
            record.error = {"code": "ENGINE_UNAVAILABLE", "message": "工作流预览未能完成",
                            "retryable": False, "details": {}}
            if record.execution_state == "running":
                record.execution_state = "unknown"
        finally:
            await self._cleanup(record)
            record.updated_at = time.time()
            # The admission is only given back when this exact request reached
            # a terminal state and its scoped files are gone. An unknown
            # execution keeps every heavy path blocked.
            if self._admission == record.id and self._settled(record):
                self._admission = None
                self._admission_note = None
            elif self._admission == record.id:
                self._admission_note = (
                    f"上一轮预览（{record.id}）的推理终态或清理未确认，本轮不启动新的重负载。")

    @staticmethod
    def _settled(record: PreviewRecord) -> bool:
        return (record.execution_state in {"not_started", "terminal"}
                and record.cleanup_state == "released")

    async def _run(self, record: PreviewRecord, path: Path) -> None:
        if record.cancel_requested:
            record.phase = "cancelled"
            return
        client = self._client_instance()
        record.phase = "running"
        record.updated_at = time.time()

        info = await client.object_info()
        missing = [node for node in REQUIRED_NODES[record.workflow] if node not in info]
        if missing:
            raise AppError("REQUIRED_NODES_MISSING", "缺少工作流节点：" + "、".join(missing),
                           status_code=503, details={"missing_nodes": missing})
        options = model_options(info)
        if self.settings.comfy_model not in options:
            raise AppError("MODEL_NOT_INSTALLED", "本机没有登记指定模型：" + self.settings.comfy_model,
                           status_code=503)

        queue = await client.queue()
        if queue.get("queue_running") or queue.get("queue_pending"):
            raise AppError("RESOURCE_BUSY", "Comfy 队列正在忙，本轮没有提交", status_code=409)

        input_name = await self._prepare_input(record, path)
        if record.cancel_requested:
            record.phase = "cancelled"
            return

        graph = self._build_graph(record, input_name)
        response = await client.submit(graph)
        prompt_id = response.get("prompt_id")
        node_errors = response.get("node_errors")
        if not prompt_id:
            # A 2xx without a usable prompt id is not a proven rejection. The
            # execution of this run is unknown and its files are kept.
            record.execution_state = "unknown"
            raise AppError("SUBMISSION_UNKNOWN", "Comfy 没有返回可用的 prompt_id；本轮终态未知",
                           status_code=503)
        record.prompt_id = str(prompt_id)
        record.execution_state = "running"
        record.updated_at = time.time()

        history = await self._await_history(record, client)
        if history is None:
            record.execution_state = "unknown"
            raise AppError("ENGINE_TIMEOUT", "工作流未在时限内返回终态", status_code=503)
        record.execution_state = "terminal"
        if node_errors:
            # A partial graph validation can still queue a valid part. The
            # result is refused, but the request itself was owned and is now
            # terminal, so its scoped files may be cleaned.
            raise AppError("ENGINE_REJECTED", "工作流被部分拒绝，本轮结果不发布", status_code=502,
                           details={"node_errors": node_errors})
        status = history.get("status") if isinstance(history.get("status"), dict) else {}
        if status.get("status_str") != "success":
            raise AppError("ENGINE_EXECUTION_FAILED", "工作流执行未成功", status_code=502,
                           details={"status": status})
        record.keyframes = self._keyframes_of(history, record.workflow)
        raw = node_text(history, JSON_NODE[record.workflow])
        if record.cancel_requested:
            record.phase = "cancelled"
            record.warnings.append("执行终态已观察，但结果按取消意图没有发布。")
            return
        record.raw = raw
        if record.workflow == IMAGE:
            cards = parse_image_answer(raw)
            warnings: list[str] = []
        else:
            cards, warnings = parse_video_answer(raw, record.analysis_duration)
        record.warnings.extend(warnings)
        record.warnings.append("工作流采样是近似分镜与近似时间，未验证完整动作覆盖；不生成正式时间线。")
        await self._cleanup(record)
        if record.cleanup_state != "released":
            raise AppError("CLEANUP_UNCONFIRMED", "本轮临时文件清理未确认，结果没有发布", status_code=503)
        if record.cancel_requested:
            record.phase = "cancelled"
            return
        record.shots = cards
        record.phase = "succeeded"

    # ---- input preparation ---------------------------------------------
    async def _await_history(self, record: PreviewRecord, client) -> dict | None:
        """Wait for the terminal history of this exact prompt id.

        A history record that exists but carries no terminal status is not a
        terminal state. The run stays unknown when the deadline passes.
        """
        deadline = time.monotonic() + PREVIEW_TIMEOUT_SECONDS
        while True:
            entry = await client.history(record.prompt_id)
            if entry is not None and history_status(entry) is not None:
                return entry
            if time.monotonic() > deadline:
                return None
            await asyncio.sleep(POLL_INTERVAL_SECONDS)

    async def _prepare_input(self, record: PreviewRecord, path: Path) -> str:
        input_root, output_root = self.roots()
        if input_root is None:
            raise AppError("COMFY_ROOT_NOT_CONFIGURED", "未配置本机 Comfy 根目录", status_code=503)
        if not input_root.is_dir():
            raise AppError("COMFY_ROOT_UNAVAILABLE", "配置的 Comfy input 目录不存在", status_code=503)
        target = input_root / record.token
        try:
            target.mkdir(parents=False, exist_ok=False)
        except OSError as exc:
            raise AppError("ENGINE_UNAVAILABLE", "无法创建本轮独立的 Comfy 临时目录", status_code=503) from exc
        record.scoped_paths.append(target)
        if output_root is not None:
            record.scoped_paths.append(output_root / record.token)
        if record.workflow == IMAGE:
            destination = target / "input.png"
            shutil.copyfile(path, destination)
            name = f"{record.token}/input.png"
        else:
            name = await self._prepare_video(record, path, target)
        record.input_copy_sha256 = file_sha256(input_root / name)
        return name

    async def _prepare_video(self, record: PreviewRecord, path: Path, target: Path) -> str:
        size = path.stat().st_size
        if size > VIDEO_MAX_BYTES:
            raise AppError("MEDIA_LIMIT_EXCEEDED", "视频超过256 MiB 预览上限", status_code=422)
        ffmpeg = getattr(self.media.video, "ffmpeg", None)
        ffprobe = getattr(self.media.video, "ffprobe", None)
        if not ffmpeg or not ffprobe:
            raise AppError("MODEL_UNAVAILABLE", "本地 FFmpeg/ffprobe 未就绪；不会自动下载", status_code=503)
        source = await asyncio.to_thread(self._probe_video, ffprobe, path)
        if source["duration"] > VIDEO_MAX_SECONDS + 0.05:
            raise AppError("MEDIA_LIMIT_EXCEEDED",
                           f"视频时长 {source['duration']:.2f} 秒超过 {VIDEO_MAX_SECONDS:.0f} 秒预览上限；不会静默截短",
                           status_code=422, details={"duration_seconds": source["duration"]})
        destination = target / "analysis.mp4"
        args = [ffmpeg, "-nostdin", "-v", "error", "-n", "-i", str(path), "-map", "0:v:0", "-an",
                "-vf", f"fps={VIDEO_FPS},scale={VIDEO_LONG_EDGE}:{VIDEO_LONG_EDGE}"
                       ":force_original_aspect_ratio=decrease:force_divisible_by=2",
                "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", str(destination)]
        code = await asyncio.to_thread(self._run_ffmpeg, args)
        if code != 0:
            raise AppError("MEDIA_INVALID", "视频分析副本生成失败", status_code=422)
        analysis = await asyncio.to_thread(self._probe_video, ffprobe, destination)
        if analysis["frames"] > VIDEO_MAX_FRAMES:
            raise AppError("MEDIA_LIMIT_EXCEEDED",
                           f"分析副本 {analysis['frames']} 帧超过 {VIDEO_MAX_FRAMES} 帧上限",
                           status_code=422, details={"frames": analysis["frames"]})
        if analysis["fps"] > VIDEO_FPS + 0.01:
            raise AppError("MEDIA_LIMIT_EXCEEDED", "分析副本帧率超过预览上限", status_code=422)
        if max(analysis["width"], analysis["height"]) > VIDEO_LONG_EDGE:
            raise AppError("MEDIA_LIMIT_EXCEEDED", "分析副本长边超过预览上限", status_code=422)
        record.analysis_duration = analysis["duration"]
        record.warnings.append(
            f"视频以 {VIDEO_FPS}fps、最长边 {VIDEO_LONG_EDGE}、{analysis['frames']} 帧的分析副本运行；"
            "帧率与时长是副本事实，不是原片事实。")
        return f"{record.token}/analysis.mp4"

    def _run_ffmpeg(self, args: list[str]) -> int:
        try:
            result = subprocess.run(args, check=False, capture_output=True, timeout=180)
        except (OSError, subprocess.SubprocessError) as exc:
            raise AppError("MEDIA_INVALID", "视频分析副本生成失败", status_code=422) from exc
        return result.returncode

    def _probe_video(self, ffprobe: str, path: Path) -> dict:
        args = [ffprobe, "-v", "error", "-select_streams", "v:0", "-count_frames",
                "-show_entries", "stream=width,height,avg_frame_rate,nb_read_frames,duration:format=duration",
                "-of", "json", str(path)]
        try:
            raw = subprocess.run(args, check=True, capture_output=True, text=True, timeout=90).stdout
            value = json.loads(raw)
        except (OSError, subprocess.SubprocessError, ValueError) as exc:
            raise AppError("MEDIA_INVALID", "视频元数据无法读取", status_code=422) from exc
        streams = value.get("streams") if isinstance(value, dict) else None
        if not isinstance(streams, list) or not streams:
            raise AppError("MEDIA_INVALID", "视频没有可读的视频流", status_code=422)
        stream = streams[0]
        duration = stream.get("duration")
        if duration is None:
            duration = (value.get("format") or {}).get("duration")
        try:
            frames = int(stream.get("nb_read_frames") or 0)
        except (TypeError, ValueError):
            frames = 0
        return {"duration": float(duration or 0.0), "fps": _parse_rate(stream.get("avg_frame_rate")),
                "frames": frames, "width": int(stream.get("width") or 0),
                "height": int(stream.get("height") or 0)}

    # ---- graph ----------------------------------------------------------
    def _keyframes_of(self, history: dict, workflow: str) -> list[str]:
        node = KEYFRAME_NODE[workflow]
        if node is None:
            return []
        outputs = history.get("outputs")
        entry = outputs.get(node) if isinstance(outputs, dict) else None
        images = entry.get("images") if isinstance(entry, dict) else None
        if not isinstance(images, list):
            return []
        return [str(item.get("filename")) for item in images
                if isinstance(item, dict) and item.get("filename")]

    def _build_graph(self, record: PreviewRecord, input_name: str) -> dict:
        graph = self._asset(record.workflow)
        if record.workflow == IMAGE:
            graph["1"]["inputs"]["image"] = input_name
        else:
            graph["1"]["inputs"]["file"] = input_name
            graph["9"]["inputs"]["filename_prefix"] = f"{record.token}/keyframes"
        graph["3"]["inputs"]["clip_name"] = self.settings.comfy_model
        graph["3"]["inputs"]["type"] = CLIP_TYPE
        return graph

    # ---- cleanup --------------------------------------------------------
    async def _cleanup(self, record: PreviewRecord) -> None:
        if record.cleanup_state == "released":
            return
        if record.execution_state not in {"not_started", "terminal"}:
            record.cleanup_state = "unknown"
            record.warnings.append("本轮推理终态未确认，输入副本保留，等待人工协调清理。")
            return
        input_root, output_root = self.roots()
        allowed = {root for root in (input_root, output_root) if root is not None}
        retained: list[str] = []
        for path in record.scoped_paths:
            if not self._remove_scoped(path, record.token, allowed):
                retained.append(str(path))
        if retained:
            record.cleanup_state = "unknown"
            record.warnings.append("以下本轮临时路径未能确认清理：" + "、".join(retained))
        else:
            record.cleanup_state = "released"

    def _remove_scoped(self, path: Path, token: str, allowed: set[Path]) -> bool:
        try:
            if path.name != token:
                return False
            if path.parent not in allowed:
                return False
            if path.is_symlink():
                return False
            if not path.exists():
                return True
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
            return not path.exists()
        except OSError:
            return False
