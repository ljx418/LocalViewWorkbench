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
from collections import Counter
import hashlib
import json
import math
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

# The V0-LU primary profile is the user-approved Qwen3.5-9B local Comfy route.
# Its two fixed graphs live in the ``legacy_qwen35`` directory because that is
# where the verified local 9B graphs were first kept; the directory name is
# historical, the profile it serves is now the primary one.
PROFILE_ID = "comfy-qwen35-9b-v1"
# The retired H3 profile stays bound and auditable, but it is never the default
# and it is never used as an automatic fallback: the three local H3 weights
# cannot generate text under the installed ComfyUI.
LEGACY_PROFILE_ID = "comfy-minimax-h3-32b-v1"
MODEL_LOGICAL_NAME = "Qwen3.5-9B-abliterated_int8_convrot"
MODEL_FILE_NAME = "Qwen3.5-9B-abliterated_int8_convrot.safetensors"
# The expected digest of the pinned model file. It is the expectation of the
# fixed profile, never a claim about a file that this package did not read.
# The actual digest of the installed file is bound by the real run.
EXPECTED_MODEL_SHA256 = "e7ba909fd9d9e2557eb566e00ffb34226706f3e7425dc3f187246382edc282f6"
LEGACY_MODEL_LOGICAL_NAME = "qwen3vl_32b_heretic_minimax_h3_nvfp4"
LEGACY_MODEL_FILE_NAME = "qwen3vl_32b_heretic_minimax_h3_nvfp4.safetensors"
LEGACY_EXPECTED_MODEL_SHA256 = "a166c7bbbe66a22065159e478335fee4a633c4a3e3bb34c8e8ac4cc91bf4996f"
MODEL_PROFILES = {
    PROFILE_ID: {"model": MODEL_FILE_NAME, "logical_name": MODEL_LOGICAL_NAME,
                 "expected_sha256": EXPECTED_MODEL_SHA256, "workflow_dir": "legacy_qwen35"},
    LEGACY_PROFILE_ID: {"model": LEGACY_MODEL_FILE_NAME,
                        "logical_name": LEGACY_MODEL_LOGICAL_NAME,
                        "expected_sha256": LEGACY_EXPECTED_MODEL_SHA256,
                        "workflow_dir": None},
}
CLIP_TYPE = "minimax"
CLIENT_ID = "lvw-engine-preview"

IMAGE = "image"
VIDEO = "video"

WORKFLOW_DIR = Path(__file__).resolve().parent / "workflows"
# The registered local scope of the product. Only the root that Settings
# configured and the local path the user named are registered. No other
# directory is scanned or guessed.
KNOWN_LOCATION_ID = "local-comfy"
KNOWN_LOCATION_LABEL = "本机 ComfyUI 安装目录"
KNOWN_LOCATION_ROOT = r"C:\ComfyUI-aki-v2\ComfyUI"
REQUIRED_NODES = {
    IMAGE: ("LoadImage", "CLIPLoader", "TextGenerateV2", "ShowText|pysssss"),
    VIDEO: ("LoadVideo", "GetVideoComponents", "CLIPLoader", "ReaVideoBreakdown",
            "ShowText|pysssss", "SaveImage"),
}
# Node that carries the machine answer of each fixed graph.
JSON_NODE = {IMAGE: "5", VIDEO: "6"}
KEYFRAME_NODE = {IMAGE: None, VIDEO: "9"}

# The two optional prompt inputs the fixed video graph now carries. The plugin
# only accepts them after the local patch of the plugin is installed; a plugin
# without them would take the graph, ignore the prompts and answer with its
# built-in ones, so the capability is read from the live object info before
# anything is submitted. The image path does not use this node and is not
# affected.
VIDEO_PROMPT_INPUTS = ("system_prompt", "user_prompt_template")
PROMPT_INPUT_SUPPORTED = "supported"
PROMPT_INPUT_UNSUPPORTED_STATE = "unsupported"
PROMPT_INPUT_UNKNOWN = "unknown"
PROMPT_INPUT_UNSUPPORTED = "PROMPT_INPUT_UNSUPPORTED"
PROMPT_INPUT_UNREADABLE = "PROMPT_INPUT_UNREADABLE"
# The two messages of the video only capability gate. The same wording is
# used by the status, by the preflight and by the worker, so a reader never
# sees two different explanations of one blocker.
PROMPT_INPUT_UNSUPPORTED_MESSAGE = (
    "本机 Comfy 的 ReaVideoBreakdown 插件没有提示词输入（system_prompt、user_prompt_template），"
    "需要先安装补丁并重载 ComfyUI；视频预览本轮不可用，以免静默使用旧提示词。")
PROMPT_INPUT_UNREADABLE_MESSAGE = (
    "无法确认本机 Comfy 的 ReaVideoBreakdown 插件是否支持提示词输入（object_info 结构异常）；"
    "视频预览本轮不可用。")

IMAGE_REQUIRED_FIELDS = ("observations", "camera", "positive_prompt",
                         "negative_prompt", "uncertainties")

# The bounds of the preview profile. A source longer than the seconds bound
# is refused, never silently shortened, and the analysis copy keeps the whole
# span of the source at the frame rate and the long edge below.
VIDEO_MAX_SECONDS = 60.0
VIDEO_MAX_BYTES = 256 * 1024 * 1024
VIDEO_LONG_EDGE = 640
VIDEO_FPS = 8
VIDEO_MAX_FRAMES = 480
HTTP_TIMEOUT_SECONDS = 90
PREVIEW_TIMEOUT_SECONDS = 900
PREFLIGHT_TIMEOUT_SECONDS = 120
OBJECT_INFO_CACHE_SECONDS = 3.0
QUEUE_CACHE_SECONDS = 0.5
POLL_INTERVAL_SECONDS = 2.0
# The shot times and the analysis duration are both rounded to four decimals.
# The tolerance of the range check is exactly the sum of these two roundings
# and nothing more; it is not a wider free margin.
TIME_ROUNDING = 0.0001
TIME_EPSILON = 2 * TIME_ROUNDING

WINDOWS_DRIVE = re.compile(r"^([A-Za-z]):[\\/](.*)$")
WSL_DRIVE = re.compile(r"^/mnt/([A-Za-z])/(.*)$")


class EngineConnectionRequest(StrictModel):
    """The only accepted change of the local connection.

    A directory is named by its registered id, never by a path that the
    browser chose.
    """

    root_id: str = Field(min_length=1, max_length=128)
    endpoint: str = Field(min_length=1, max_length=256)
    enabled: bool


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


def _positive_float(value) -> float | None:
    """A finite positive number, or None when the value is unknown."""
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number) or number <= 0:
        return None
    return number


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def is_link(path: Path) -> bool:
    """Whether a path is a link or a junction substitute.

    A junction is not a symbolic link, so the platform specific check is
    used as well. The identity of a link is never resolved away.
    """
    try:
        if path.is_symlink():
            return True
        isjunction = getattr(os.path, "isjunction", None)
        return bool(isjunction is not None and isjunction(path))
    except OSError:
        return True


def link_free_chain(path: Path, stop: Path) -> bool:
    """Whether no component between path and stop is a link.

    The check walks the configured names, it never resolves them, so a link
    stays visible as a link.
    """
    try:
        current = path
        while True:
            if is_link(current):
                return False
            if current == stop:
                return True
            if current.parent == current:
                return False
            current = current.parent
    except OSError:
        return False


def trusted_base(base: Path) -> bool:
    """Whether the configured root and its existing ancestors are real.

    The root itself is part of the trust boundary, not only its input and
    output directories.
    """
    try:
        chain = []
        current = base
        while True:
            chain.append(current)
            if current.parent == current:
                break
            current = current.parent
        for item in reversed(chain):
            if is_link(item):
                return False
            if not item.exists():
                continue
            if not item.is_dir():
                return False
        return True
    except OSError:
        return False


def _workflow_path(workflow: str, profile_id: str = PROFILE_ID) -> Path:
    config = MODEL_PROFILES.get(profile_id)
    if config is None:
        raise ValueError("unknown Comfy workflow profile")
    directory = config["workflow_dir"]
    return (WORKFLOW_DIR / directory / f"{workflow}.json") if directory else (WORKFLOW_DIR / f"{workflow}.json")


def workflow_digest(workflow: str, profile_id: str = PROFILE_ID) -> str:
    """The digest of one allowlisted profile's fixed graph asset."""
    return file_sha256(_workflow_path(workflow, profile_id))


PROMPT_ID_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")
# The name of a SaveImage output of the keyframes prefix of this run.
KEYFRAME_NAME = re.compile(r"^keyframes_\d+_.*\.png$")


def valid_prompt_id(value) -> str | None:
    """Only a real identifier is accepted as the identity of a submission.

    A dot path segment is never an identifier: it could name a directory of
    the shared tree.
    """
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not PROMPT_ID_PATTERN.match(text):
        return None
    if text in {".", ".."}:
        return None
    if any(segment == "" for segment in text.split(".")):
        # A dot path segment could name a directory of the shared tree.
        return None
    return text


def queue_is_busy(queue) -> tuple[bool, str | None]:
    """Whether the Comfy queue holds work.

    A malformed queue is never read as an idle queue: an unknown queue is
    treated as busy, because the service offers no atomic queue lease here.
    """
    if not isinstance(queue, dict):
        return True, "QUEUE_UNVERIFIED"
    running = queue.get("queue_running")
    pending = queue.get("queue_pending")
    if not isinstance(running, list) or not isinstance(pending, list):
        return True, "QUEUE_UNVERIFIED"
    if running or pending:
        return True, "QUEUE_BUSY"
    return False, None


def validate_loopback_endpoint(value) -> str:
    """A literal loopback endpoint, without credentials, query or path.

    The same rule is used by the client and by the connection change, so a
    configuration can never widen the reach of the service.
    """
    if not isinstance(value, str) or not value.strip():
        raise AppError("ORIGIN_FORBIDDEN", "Comfy 连接地址必须是本机 loopback 地址", status_code=422)
    text = value.strip()
    try:
        parsed = urlsplit(text)
        port = parsed.port
    except ValueError as exc:
        # A malformed or out of range port is a refusal, not a crash.
        raise AppError("INVALID_REQUEST", "连接地址的端口无效", status_code=422) from exc
    if not (parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "::1"}
            and port is not None and port >= 1 and parsed.path in {"", "/"}
            and not parsed.query and not parsed.fragment
            and not parsed.username and not parsed.password):
        raise AppError("ORIGIN_FORBIDDEN", "Comfy 连接地址必须是本机 loopback 地址", status_code=422)
    return text


class ComfyClient:
    """Loopback-only ComfyUI client.

    The endpoint is a server side configuration. The transport never reads an
    environment proxy and never follows a redirect, so a configured local
    service cannot be swapped for another host.
    """

    def __init__(self, endpoint: str, timeout_seconds: int = HTTP_TIMEOUT_SECONDS):
        endpoint = validate_loopback_endpoint(endpoint)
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

    async def history(self, prompt_id: str, timeout_seconds: float | None = None) -> dict | None:
        timeout = self.timeout_seconds if timeout_seconds is None else max(1.0, timeout_seconds)
        try:
            async with httpx.AsyncClient(timeout=timeout, trust_env=False,
                                         follow_redirects=False) as client:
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


# The input mode of the reader of the Rea node. The retired H3 graph asks for the
# MiniMax-native video mode. A plugin that does not know it refuses the run
# instead of falling back to a different input representation.
READER_INPUT_MODE_INPUT = "reader_input_mode"
READER_MODE_SUPPORTED = "supported"
READER_MODE_UNSUPPORTED = "unsupported"
READER_MODE_UNKNOWN = "unknown"
READER_MODE_LEGACY = "legacy"


def reader_input_mode_state(info: dict, mode: str) -> tuple[str, list[str]]:
    """Whether the installed plugin can read the frames in the wanted mode.

    "supported" means the node declares the input and the mode is one of its
    options, "unsupported" means the node is registered and does not know the
    mode, and "unknown" means the metadata cannot be read. The legacy mode
    is always supported: it is the default of the node.
    """
    if mode == READER_MODE_LEGACY:
        return READER_MODE_SUPPORTED, []
    node = info.get("ReaVideoBreakdown")
    if not isinstance(node, dict):
        return READER_MODE_UNKNOWN, []
    container = node.get("input")
    if not isinstance(container, dict):
        return READER_MODE_UNKNOWN, []
    optional = container.get("optional", {})
    if not isinstance(optional, dict):
        return READER_MODE_UNKNOWN, []
    spec = optional.get(READER_INPUT_MODE_INPUT)
    if spec is None:
        # The node does not declare the input at all: it does not know the
        # mode, and that is a refusal and not an unknown.
        return READER_MODE_UNSUPPORTED, [mode]
    options = spec[0] if isinstance(spec, (list, tuple)) and spec else None
    if not isinstance(options, list):
        return READER_MODE_UNKNOWN, []
    if mode not in options:
        return READER_MODE_UNSUPPORTED, [mode]
    return READER_MODE_SUPPORTED, []


def workflow_uses_prompt_inputs(graph: dict) -> bool:
    """Return whether this workflow sends non-empty prompt overrides.

    Comfy's ReaVideoBreakdown node has native prompt defaults. Its optional
    prompt fields are a runtime requirement only when this graph includes
    those inputs; omitting them lets the installed node use its own defaults.
    """
    if not isinstance(graph, dict):
        return False
    for node in graph.values():
        if not isinstance(node, dict) or node.get("class_type") != "ReaVideoBreakdown":
            continue
        inputs = node.get("inputs")
        if not isinstance(inputs, dict):
            return True
        if any(name in inputs for name in VIDEO_PROMPT_INPUTS):
            return True
    return False


def prompt_input_state(info: dict) -> tuple[str, list[str]]:
    """The prompt input capability of the installed plugin.

    "supported" means the node declares both optional inputs as STRING,
    "unsupported" means the node is registered and does not declare them, and
    "unknown" means the registered metadata cannot be read at all. A
    malformed container is never a crash and never a claim in either
    direction.

    When a workflow sends prompt overrides, a plugin that does not
    know them could silently ignore them, so the capability is read from live
    object info before submission. The native-default workflow does not
    require these optional inputs. The image path does not use this node.
    """
    node = info.get("ReaVideoBreakdown")
    if not isinstance(node, dict):
        return PROMPT_INPUT_UNKNOWN, []
    container = node.get("input")
    if not isinstance(container, dict):
        return PROMPT_INPUT_UNKNOWN, []
    optional = container.get("optional", {})
    if not isinstance(optional, dict):
        return PROMPT_INPUT_UNKNOWN, []
    missing = []
    for name in VIDEO_PROMPT_INPUTS:
        spec = optional.get(name)
        kind = spec[0] if isinstance(spec, (list, tuple)) and spec else None
        if kind != "STRING":
            missing.append(name)
    if missing:
        return PROMPT_INPUT_UNSUPPORTED_STATE, missing
    return PROMPT_INPUT_SUPPORTED, []


REFUSAL_MARKERS = ("i cannot", "i can't", "i'm unable", "i am unable", "unable to assist",
                   "cannot assist", "as an ai", "sorry, i", "i am sorry", "i'm sorry",
                   "无法分析", "不能分析", "无法协助", "不能协助", "抱歉")
REPLACEMENT = "�"
REPEATED_PUNCTUATION = re.compile(r"([，。！？、,.;:!?~～\-_=*#|/\\])\1{4,}")
CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def periodic_repetition_reason(text: str) -> str | None:
    """A text that is materially one repeated span is degenerated.

    A valid long answer is not periodic, not even when it repeats structural
    keys. A phrase or a word group that is copied over and over is.
    """
    value = text.strip()
    length = len(value)
    if length < 24:
        return None
    # The prefix table is evaluated over the prefixes that may dominate the
    # field, so a repeated prefix with a short unmatched ending is detected as
    # well. The scan stays linear in the length of the field.
    prefix = [0] * length
    matched = 0
    for index in range(1, length):
        while matched and value[index] != value[matched]:
            matched = prefix[matched - 1]
        if value[index] == value[matched]:
            matched += 1
        prefix[index] = matched
    for size in range(math.ceil(length * 0.9), length + 1):
        period = size - prefix[size - 1]
        if period <= 0:
            continue
        copies = size // period
        if copies >= 8 and copies * period >= length * 0.9:
            return "repetitive_text"
    return None


def repetition_reason(text: str) -> str | None:
    """Length safe detection of a degenerated text.

    The unique character ratio of a whole answer is length biased: a valid
    long JSON with repeated keys and a valid long English or Chinese answer
    have few distinct characters. A text is degenerated when one character or
    one word dominates it and almost nothing else is present.
    """
    value = text.strip()
    if len(value) < 12:
        return None
    characters = Counter(value)
    if len(characters) <= 3 and characters.most_common(1)[0][1] / len(value) >= 0.5:
        return "repetitive_text"
    words = re.findall(r"[A-Za-z]{2,}", value)
    if len(words) >= 8:
        counts = Counter(words)
        if len(counts) <= 3 and counts.most_common(1)[0][1] / len(words) >= 0.5:
            return "repetitive_text"
    periodic = periodic_repetition_reason(value)
    if periodic:
        return periodic
    return None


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
    repetition = repetition_reason(value)
    if repetition:
        return repetition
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


def _is_structurally_empty(value) -> bool:
    """Whether a value carries no usable content at all.

    An honest "unknown" text is content: only a missing value, an empty
    collection, an empty string or a string of pure punctuation is empty.
    """
    if value is None:
        return True
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return True
        return not any(character.isalnum() for character in text)
    if isinstance(value, (list, tuple, dict, set)):
        return not value
    return False


def _required_text(value, label: str) -> str:
    if _is_structurally_empty(value):
        raise AppError("PARSE_PARTIAL", f"{label}没有可用内容", status_code=503)
    if not isinstance(value, str):
        raise AppError("PARSE_PARTIAL", f"{label}不是文本", status_code=503)
    return _checked_text(value, label)


def _camera_text(value) -> str:
    """The camera field of the photo workflow.

    The workflow asks for a shot scale, a viewpoint and a composition. The
    answer is a mapping of readable values or one text. A mapping with a
    value that is not a text is a wrong structure and never a success.
    """
    if isinstance(value, str):
        return _required_text(value, "镜头信息")
    if not isinstance(value, dict) or not value:
        raise AppError("PARSE_PARTIAL", "模型回答的镜头信息结构无效", status_code=503)
    parts = []
    for key in sorted(value):
        item = value[key]
        if not isinstance(item, str):
            raise AppError("PARSE_PARTIAL", f"模型回答的镜头信息「{key}」不是文本", status_code=503)
        rendered = item.strip()
        if not rendered:
            raise AppError("PARSE_PARTIAL", f"模型回答的镜头信息「{key}」没有内容", status_code=503)
        parts.append(f"{key}: {rendered}")
    return "\n".join(parts)


def _uncertainty_list(value) -> list[str]:
    """Normalize readable uncertainty text returned by the photo workflow."""
    if isinstance(value, str):
        if not value.strip():
            raise AppError("PARSE_PARTIAL", "模型回答的不确定项结构无效", status_code=503)
        return [value.strip()]
    if not isinstance(value, list):
        raise AppError("PARSE_PARTIAL", "模型回答的不确定项结构无效", status_code=503)
    result = []
    for item in value:
        if not isinstance(item, str):
            raise AppError("PARSE_PARTIAL", "模型回答的不确定项不是文本", status_code=503)
        if item.strip():
            result.append(item.strip())
    return result


def _observation_text(value) -> str:
    """The observations of the photo workflow.

    The workflow allows a list of observations or a mapping of categories to
    observations. A mapping is rendered in a stable order as "category:
    observation" and only uses the text of the answer; no missing fact is
    filled in. A nested object or list, a number, a boolean, a null, an empty
    key or value, a fallback key and repeated punctuation are refused.
    """
    if isinstance(value, list):
        if not value:
            raise AppError("PARSE_PARTIAL", "模型回答没有可用的画面描述", status_code=503)
        parts = []
        for item in value:
            if not isinstance(item, str):
                raise AppError("PARSE_PARTIAL", "模型回答的画面描述不是文本", status_code=503)
            reason = garbage_reason(item)
            if reason or _is_structurally_empty(item):
                raise AppError("PARSE_PARTIAL", "模型回答的画面描述有空占位或不是文本",
                               status_code=503)
            parts.append(item.strip())
        return "；".join(parts)
    if isinstance(value, dict):
        if not value:
            raise AppError("PARSE_PARTIAL", "模型回答没有可用的画面描述", status_code=503)
        parts = []
        for key, item in value.items():
            if not isinstance(key, str) or not key.strip():
                raise AppError("PARSE_PARTIAL", "模型回答的画面描述有空类别", status_code=503)
            if key.strip() in {"_raw", "_error"}:
                raise AppError("PARSE_PARTIAL", "模型回答包含回退占位内容", status_code=503)
            # The key carries the same conditions as a value: it must be
            # readable text, not only free of a repeated punctuation run.
            reason = garbage_reason(key)
            if reason or _is_structurally_empty(key):
                raise AppError("PARSE_PARTIAL", "模型回答的画面描述类别不可用", status_code=503)
            if not isinstance(item, str):
                raise AppError("PARSE_PARTIAL", "模型回答的画面描述不是文本", status_code=503)
            item_reason = garbage_reason(item)
            if item_reason or _is_structurally_empty(item):
                raise AppError("PARSE_PARTIAL", "模型回答的画面描述有空占位或不是文本",
                               status_code=503)
            parts.append(f"{key.strip()}：{item.strip()}")
        return "；".join(parts)
    raise AppError("PARSE_PARTIAL", "模型回答的画面描述结构无效", status_code=503)


def parse_image_answer(raw: str, profile_id: str = PROFILE_ID) -> list[dict]:
    """Normalize the fixed photo workflow answer into one shot card."""
    reason = garbage_reason(raw)
    if reason:
        raise AppError("PARSE_PARTIAL", f"模型回答不可用（{reason}）", status_code=503)
    payload = extract_json(raw)
    if "_raw" in payload or "_error" in payload:
        raise AppError("PARSE_PARTIAL", "模型回答包含回退占位内容", status_code=503)
    missing = [name for name in IMAGE_REQUIRED_FIELDS if name not in payload]
    if missing:
        raise AppError("PARSE_PARTIAL", "模型回答缺少字段：" + "、".join(missing), status_code=503)
    description = _observation_text(payload.get("observations"))
    camera = _camera_text(payload.get("camera"))
    positive = _required_text(payload.get("positive_prompt"), "正向提示词")
    negative = _required_text(payload.get("negative_prompt"), "负向约束")
    uncertainties = _uncertainty_list(payload.get("uncertainties"))
    return [{
        "index": 0,
        "description": _checked_text(description, "画面描述"),
        "positive_prompt": positive,
        "negative_prompt": negative,
        "camera": camera,
        "uncertainties": uncertainties,
        "start_seconds": None,
        "end_seconds": None,
        "source": f"comfy-workflow/{profile_id}/TextGenerateV2",
    }]


OPTIONAL_VIDEO_FIELDS = ("shot_size", "camera_move", "subject_motion", "lighting", "style")
OPTIONAL_VIDEO_FIELD_LABELS = {
    "shot_size": "景别", "camera_move": "运镜", "subject_motion": "主体动作",
    "lighting": "光线", "style": "视觉风格",
}
WORKFLOW_REPORT_NODES = {"video_md": "5", "prompts": "7", "summary": "8"}


def _utf8_representable(value: str) -> bool:
    """Whether a text can be published as UTF-8.

    A lone surrogate cannot be encoded, so publishing it would break the
    answer of the service instead of describing it.
    """
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _optional_text(value) -> str | None:
    """A valid nonempty text is kept verbatim, anything else is unknown.

    A text that cannot be represented as UTF-8 is unknown as well: it is
    never rewritten and never normalised.
    """
    if not isinstance(value, str) or not value.strip():
        return None
    if not _utf8_representable(value):
        return None
    return value


def _optional_number(value) -> float | None:
    """A finite number, never a boolean and never a malformed value.

    A scalar that cannot be converted into a finite float is unknown; it never
    breaks the otherwise valid answer.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        number = float(value)
    except (OverflowError, TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _node_raw_text(history: dict, node_id: str):
    """The raw text value of an output node, without any coercion."""
    outputs = history.get("outputs")
    entry = outputs.get(node_id) if isinstance(outputs, dict) else None
    return entry.get("text") if isinstance(entry, dict) else None


def _report_text(value) -> str | None:
    """A report text is a string or a list of strings, nothing else.

    A malformed or mixed list makes that report unavailable instead of
    turning its items into a readable string.
    """
    if isinstance(value, str):
        text = value
    elif isinstance(value, list) and all(isinstance(item, str) for item in value):
        text = "\n".join(value)
    else:
        return None
    if not text.strip() or not _utf8_representable(text):
        return None
    return text


def collect_workflow_reports(history: dict, prompt_id: str | None) -> dict:
    """The original reports of this exact prompt, read from its own history.

    Only the output nodes of the fixed graph of this run are read. A missing,
    empty or wrongly typed text stays unavailable; no report is synthesised.
    """
    values = {name: _report_text(_node_raw_text(history, node))
              for name, node in WORKFLOW_REPORT_NODES.items()}
    return {
        "video_md": values["video_md"],
        "prompts": values["prompts"],
        "summary": values["summary"],
        "source": {"prompt_id": prompt_id, "output_nodes": dict(WORKFLOW_REPORT_NODES)},
    }


FALLBACK_TEXT_LIMIT = 2000


def _fallback_shot_text(item: dict) -> str:
    """The verbatim text of a shot that the workflow marked as a fallback.

    Only text is taken and it is taken verbatim. A value that is not text, for
    example a boolean marker, is not a text and is never turned into one.
    """
    for name in ("_raw", "raw", "description", "video_prompt"):
        value = item.get(name)
        if isinstance(value, str) and value.strip():
            text = value.strip()
            if len(text) > FALLBACK_TEXT_LIMIT:
                # The text is cut at the limit and the cut is said out loud,
                # so the page never presents a silent truncation as the
                # complete original answer.
                return text[:FALLBACK_TEXT_LIMIT] + "…（原文超过上限，此处为截断）"
            return text
    return ""


def _recover_shot_fields(text: str) -> dict | None:
    """The structured answer of the model, recovered from the model's own text.

    The text is parsed as it is. Nothing is completed, guessed or rewritten,
    and a text that does not parse stays unknown.
    """
    stripped = text.strip()
    if not stripped.startswith("{"):
        return None
    try:
        value = json.loads(stripped)
    except json.JSONDecodeError:
        return None
    if not isinstance(value, dict):
        return None
    if not (isinstance(value.get("description"), str) or isinstance(value.get("video_prompt"), str)):
        return None
    return value


def _recovered_fields_are_usable(recovered: dict) -> bool:
    """Whether a recovered object can stand as a structured shot.

    Both the description and the video prompt have to be usable text, because
    the structured path requires both. An object that misses one of them is
    treated as not structured rather than failing the whole preview.
    """
    for name in ("description", "video_prompt"):
        value = recovered.get(name)
        if not isinstance(value, str) or not value.strip():
            return False
        try:
            _required_text(value, "恢复的字段")
        except AppError:
            return False
    return True


def parse_video_answer(raw: str, duration_seconds: float | None = None,
                       profile_id: str = PROFILE_ID) -> tuple[list[dict], list[str]]:
    """Whitelist read the fixed video workflow answer.

    Only index, start, end, description and video_prompt are read. A fallback
    placeholder, an error field or an incomplete shot is a failure, and the
    original answer stays available as the failure diagnostic. A time is only
    published as a finite pair inside the verified analysis span; otherwise
    both ends stay unknown.
    """
    warnings: list[str] = []
    reason = garbage_reason(raw)
    if reason:
        raise AppError("PARSE_PARTIAL", f"模型回答不可用（{reason}）", status_code=503)
    payload = extract_json(raw)
    if "_raw" in payload or "_error" in payload:
        raise AppError("PARSE_PARTIAL", "模型回答包含回退占位内容", status_code=503)
    errors = payload.get("errors")
    if errors:
        raise AppError("PARSE_PARTIAL", "工作流返回了错误：" + str(errors)[:200], status_code=503)
    shots = payload.get("shots")
    if not isinstance(shots, list) or not shots:
        raise AppError("PARSE_PARTIAL", "工作流没有返回镜头", status_code=503)
    limit = (duration_seconds + TIME_EPSILON) if duration_seconds else None
    cards: list[dict] = []
    for index, item in enumerate(shots):
        if not isinstance(item, dict):
            raise AppError("PARSE_PARTIAL", f"第{index + 1}个镜头结构无效", status_code=503)
        start = _trusted_seconds(item.get("start"))
        end = _trusted_seconds(item.get("end"))
        if (start is None) != (end is None):
            warnings.append(f"第{index + 1}个镜头的时间不成对，已标为未知。")
            start, end = None, None
        if start is not None and end is not None and end < start:
            warnings.append(f"第{index + 1}个镜头的时间区间无效，已标为未知。")
            start, end = None, None
        if limit is not None and end is not None and end > limit:
            warnings.append(f"第{index + 1}个镜头时间超出本次分析副本时长，已标为未知。")
            start, end = None, None
        if "_error" in item or "_raw" in item:
            # The workflow marked this shot as a fallback, so its answer is not
            # a structured one. The text of the model is kept verbatim and the
            # shot is shown as an unstructured one. No field is written, no
            # value is completed, and a shot without any text is left out
            # instead of being faked. A preview that has no structured shot at
            # all is still a failure.
            text = _fallback_shot_text(item)
            recovered = _recover_shot_fields(text)
            if recovered is not None and not _recovered_fields_are_usable(recovered):
                # A recovered object that does not carry both required fields
                # is not a structured answer. It falls back to the
                # unstructured treatment instead of failing the whole preview.
                recovered = None
            if recovered is None:
                if not text:
                    warnings.append(f"第{index + 1}个镜头没有可用文字，已略过。")
                    continue
                warnings.append(f"第{index + 1}个镜头只返回了原始文字，已按未结构化显示，没有补写任何字段。")
                cards.append({
                    "index": index,
                    "description": text,
                    "video_prompt": "",
                    "positive_prompt": "",
                    "negative_prompt": "",
                    "camera": "",
                    "uncertainties": ["本次该镜头没有结构化回答，只保留了模型返回的原始文字。"],
                    "start_seconds": start,
                    "end_seconds": end,
                    "source": f"comfy-workflow/{profile_id}/ReaVideoBreakdown",
                    "structured": False,
                })
                continue
            warnings.append(f"第{index + 1}个镜头的结构已从它自己的原始文字恢复。")
            item = dict(recovered)
            if item.get("start") is None and item.get("end") is None:
                # The recovered text carries no time of its own, so the time
                # the workflow reported for this shot is kept.
                item["start"] = start
                item["end"] = end
        video_prompt = _required_text(item.get("video_prompt"), f"第{index + 1}个镜头视频提示词")
        description = _required_text(item.get("description"), f"第{index + 1}个镜头描述")
        card = {
            "index": index,
            "description": description,
            "video_prompt": video_prompt,
            "positive_prompt": "",
            "negative_prompt": "",
            "camera": "",
            "uncertainties": [],
            "start_seconds": start,
            "end_seconds": end,
            "source": f"comfy-workflow/{profile_id}/ReaVideoBreakdown",
            "structured": True,
        }
        # The visual language of the original workflow is kept verbatim when it
        # is there, and it stays honestly unknown when it is not. No value is
        # invented and the original answer is untouched.
        for name in OPTIONAL_VIDEO_FIELDS:
            value = _optional_text(item.get(name))
            card[name] = value
            if value is None:
                card["uncertainties"].append(
                    f"{OPTIONAL_VIDEO_FIELD_LABELS[name]}（{name}）未知：原回答没有给出可用文本。")
        card["workflow_measurements"] = {
            "camera_label": _optional_text(item.get("camera")),
            "pan_px_per_s": _optional_number(item.get("pan_px_per_s")),
            "zoom_pct_per_s": _optional_number(item.get("zoom_pct_per_s")),
            "source": "workflow_reported_global_motion_estimate",
            "verified": False,
        }
        cards.append(card)
    if not cards:
        raise AppError("PARSE_PARTIAL", "工作流没有返回可用的镜头", status_code=503)
    if not any(card.get("structured") for card in cards):
        raise AppError("PARSE_PARTIAL", "工作流没有返回可用的镜头", status_code=503)
    return cards, warnings


def _trusted_seconds(value) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    if number < 0 or number != number or number in (float("inf"), float("-inf")):
        return None
    return round(number, 4)


@dataclass(frozen=True)
class EngineConnection:
    """The connection of this session towards the local Comfy service."""

    root_id: str | None
    endpoint: str
    enabled: bool
    revision: int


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
    campaign_sample_id: str | None = None
    campaign_endpoint: str | None = None
    workflow_template: dict | None = None
    workflow_sha256: str = ""
    model_sha256: str = ""
    phase: str = "queued"
    execution_state: str = "not_started"
    submission_state: str = "not_sent"
    prompt_id: str | None = None
    shots: list = field(default_factory=list)
    raw: str | None = None
    warnings: list = field(default_factory=list)
    error: dict | None = None
    cleanup_state: str = "not_started"
    output_state: str = "not_applicable"
    input_copy_sha256: str | None = None
    keyframes: list = field(default_factory=list)
    created_at: float = 0.0
    updated_at: float = 0.0
    cancel_requested: bool = False
    created_files: list = field(default_factory=list)
    created_dirs: list = field(default_factory=list)
    output_files: list = field(default_factory=list)
    analysis_duration: float | None = None
    workflow_reports: dict | None = None
    submitted_graph_sha256: str = ""
    generation_config: dict = field(default_factory=dict)
    timings_ms: dict = field(default_factory=dict)


def preview_dto(record: PreviewRecord) -> dict:
    return {
        "id": record.id,
        "media_id": record.media_id,
        "media_sha256": record.media_sha256,
        "input_copy_sha256": record.input_copy_sha256,
        "profile_id": record.profile_id,
        "model": record.model,
        "model_sha256": record.model_sha256,
        "workflow": record.workflow,
        "workflow_sha256": record.workflow_sha256,
        "phase": record.phase,
        "execution_state": record.execution_state,
        "submission_state": record.submission_state,
        "prompt_id": record.prompt_id,
        "shots": record.shots,
        "raw": record.raw,
        "warnings": record.warnings,
        "error": record.error,
        "cleanup_state": record.cleanup_state,
        "output_state": record.output_state,
        "keyframes": record.keyframes,
        "workflow_reports": record.workflow_reports,
        "timings_ms": record.timings_ms,
        "created_at": record.created_at,
        "updated_at": record.updated_at,
    }


class EnginePreviewService:
    """One serialized preview owner with explicit cleanup and late answers."""

    def __init__(self, media: MediaStore, settings: Settings, client=None,
                 conflict_probe=None, client_factory=ComfyClient, campaign_debit=None,
                 campaign_validate=None, expected_model_digests: dict[str, str] | None = None):
        self.media = media
        self.settings = settings
        self.previews: dict[str, PreviewRecord] = {}
        # Submission idempotency is scoped to this live LVW process. It lets a
        # caller recover the same accepted request after an HTTP timeout while
        # the model digest is being checked. It deliberately does not claim
        # recovery across an LVW restart; an absent key after restart is
        # ambiguous and callers must fail closed rather than resubmit.
        self._submission_requests: dict[str, dict] = {}
        self._client = client
        self._client_factory = client_factory
        self.conflict_probe = conflict_probe
        self.campaign_debit = campaign_debit
        self.campaign_validate = campaign_validate
        self.expected_model_digests = expected_model_digests or {
            profile_id: profile["expected_sha256"]
            for profile_id, profile in MODEL_PROFILES.items()}
        self._admission: str | None = None
        self._admission_note: str | None = None
        self._tasks: set[asyncio.Task] = set()
        self._metadata_locks: dict[tuple[str, str], asyncio.Lock] = {}
        self._metadata_cache: dict[tuple[str, str], tuple[float, object, AppError | None]] = {}
        self._assets: dict[tuple[str, str], dict] = {}
        # Cache only a digest tied to the file identity. Each request stats the
        # path again; replacing/editing the weight invalidates this cache.
        self._model_digest_cache: dict[tuple[str, tuple[int, int, int, int]], str] = {}
        self._last_model_sha_cache_hit: bool | None = None
        # The connection of this session. It is never written to a permanent
        # configuration and it is replaced atomically.
        self._connection = EngineConnection(
            root_id="configured" if settings.comfy_root else None,
            endpoint=settings.comfy_endpoint, enabled=True, revision=1)

    # ---- registered local locations -------------------------------------
    def locations(self) -> list[dict]:
        """The local roots this product knows.

        Only the root that Settings configured and the local path the user
        named are registered. No other directory is scanned or guessed.
        """
        entries: list[dict] = []
        configured = self.settings.comfy_root
        if configured:
            root = resolve_host_path(configured)
            entries.append({"id": "configured", "label": "已配置的本机 Comfy 根",
                            "root": str(root),
                            "available": (root / "input").is_dir()})
        known = resolve_host_path(KNOWN_LOCATION_ROOT)
        if not any(item["root"] == str(known) for item in entries):
            entries.append({"id": KNOWN_LOCATION_ID, "label": KNOWN_LOCATION_LABEL,
                            "root": str(known),
                            "available": (known / "input").is_dir()})
        return entries

    def location(self, root_id: str | None) -> dict | None:
        for item in self.locations():
            if item["id"] == root_id:
                return item
        return None

    def recommended_engine(self) -> str:
        """Which engine the page should start with."""
        for item in self.locations():
            if item["available"]:
                return "comfy"
        return "ollama"

    def connection_state(self) -> dict:
        return {"root_id": self._connection.root_id,
                "endpoint": self._connection.endpoint,
                "enabled": self._connection.enabled,
                "revision": self._connection.revision}

    def locations_payload(self) -> dict:
        return {"locations": self.locations(), "current": self.connection_state(),
                "recommended_engine": self.recommended_engine()}

    def apply_connection(self, root_id: str, endpoint: str, enabled: bool) -> dict:
        """Change the connection of this session.

        The change is refused while anything is outstanding, and the mutation
        itself has no await between the last check and the write.
        """
        if not isinstance(root_id, str) or root_id not in {item["id"] for item in self.locations()}:
            raise AppError("INVALID_REQUEST", "未知的本机目录标识", status_code=422)
        endpoint_value = validate_loopback_endpoint(endpoint)
        if not isinstance(enabled, bool):
            raise AppError("INVALID_REQUEST", "enabled 必须是布尔值", status_code=422)
        reason = self._connection_conflict()
        if reason:
            raise AppError("RESOURCE_BUSY", f"当前不能更改引擎连接：{reason}", status_code=409)
        # The last check sits directly in front of the mutation.
        reason = self._connection_conflict()
        if reason:
            raise AppError("RESOURCE_BUSY", f"当前不能更改引擎连接：{reason}", status_code=409)
        self._connection = EngineConnection(
            root_id=root_id, endpoint=endpoint_value, enabled=enabled,
            revision=self._connection.revision + 1)
        return self.connection_state()

    def _trusted_input(self) -> Path | None:
        """The input root of this run when the owner of the files trusts it.

        This is the one trust contract of the product: the configured base,
        its existing ancestors and both roots of the run must be real
        directories and never a link. The status snapshot, the public
        preflight and the actual preparation all use it, so a path that the
        owner would refuse is never advertised as ready.
        """
        input_root, _ = self.trusted_roots()
        if input_root is None or not input_root.is_dir():
            return None
        return input_root

    def _input_root_problem(self) -> str | None:
        """Why the input root may not be used, if it may not."""
        if self.base() is None:
            return "COMFY_ROOT_NOT_CONFIGURED"
        return None if self._trusted_input() is not None else "COMFY_ROOT_UNAVAILABLE"

    def _connection_conflict(self) -> str | None:
        """Why the connection of this session may not change right now."""
        if self._admission is not None:
            return "已有工作流预览在执行或终态未确认"
        if self.conflict_probe is not None:
            return self.conflict_probe()
        return None

    # ---- shared roots -------------------------------------------------
    def base(self) -> Path | None:
        """The root of the effective connection of this session."""
        location = self.location(self._connection.root_id)
        if location is None:
            return None
        return resolve_host_path(location["root"])

    def roots(self) -> tuple[Path | None, Path | None]:
        base = self.base()
        if base is None:
            return None, None
        return base / "input", base / "output"

    def trusted_roots(self) -> tuple[Path | None, Path | None]:
        """The roots of this run, only when the configured base is trusted.

        The base itself and its existing ancestors must be real directories.
        A link anywhere in that chain is refused before anything is written,
        collected or deleted.
        """
        base = self.base()
        if base is None or not trusted_base(base):
            return None, None
        input_root, output_root = self.roots()
        if input_root is None or output_root is None:
            return None, None
        if is_link(input_root) or is_link(output_root):
            return None, None
        return input_root, output_root

    def _client_instance(self, endpoint: str | None = None) -> ComfyClient:
        if self._client is not None:
            return self._client
        return self._client_factory(endpoint or self._connection.endpoint,
                                    self.settings.comfy_timeout_seconds)

    def _asset(self, workflow: str, profile_id: str = PROFILE_ID) -> dict:
        key = (profile_id, workflow)
        if key not in self._assets:
            path = _workflow_path(workflow, profile_id)
            self._assets[key] = json.loads(path.read_text(encoding="utf-8"))
        return copy.deepcopy(self._assets[key])

    def connection(self) -> dict:
        """The applied connection of this session.

        The lifecycle owner of the local service reads its configuration from
        here. It is the connection the user applied, never a value a request
        carries.
        """
        return {"root_id": self._connection.root_id, "endpoint": self._connection.endpoint,
                "enabled": self._connection.enabled, "revision": self._connection.revision}

    async def queue_busy(self) -> bool | None:
        """The queue of the local service: busy, idle or unknown.

        A queue that cannot be read is unknown, and an unknown queue never
        releases a stop or a restart.
        """
        try:
            client = self._client_instance()
            queue = await client.queue()
        except AppError:
            return None
        busy, _reason = queue_is_busy(queue)
        return busy

    async def reachable(self) -> bool:
        """Whether the configured endpoint answers right now.

        A reachable service is not a service of this product. The two facts
        are never the same one.
        """
        try:
            client = self._client_instance()
            await client.object_info()
            return True
        except AppError:
            return False

    def config_signature(self) -> str:
        """A plain signature of the local Comfy configuration.

        The Windows launcher compares it before it reuses an already running
        instance, so an instance that does not carry the requested Comfy
        configuration is never reused and never stopped.
        """
        root = str(resolve_host_path(self.settings.comfy_root)) \
            if self.settings.comfy_root is not None else ""
        return f"{self.settings.comfy_endpoint};{root}"

    # ---- status -------------------------------------------------------
    async def status(self) -> dict:
        # The connection, the root and the client are read once, before the
        # first await. One answer can therefore never combine the object info
        # of one endpoint with the queue of another one, and it carries the
        # revision of the snapshot it was taken from.
        connection = self._connection
        base = self.base()
        try:
            client = self._client_instance()
        except AppError as error:
            client = None
            client_error = error
        else:
            client_error = None
        result = {
            "profile_id": PROFILE_ID,
            "model": MODEL_FILE_NAME,
            "model_logical_name": MODEL_LOGICAL_NAME,
            "expected_model_sha256": EXPECTED_MODEL_SHA256,
            "actual_model_sha256": None,
            "available": False,
            "available_by_kind": {IMAGE: False, VIDEO: False},
            "reason": None,
            "message": None,
            "required_nodes": list(REQUIRED_NODES[IMAGE]) + list(REQUIRED_NODES[VIDEO]),
            "workflows": {name: list(nodes) for name, nodes in REQUIRED_NODES.items()},
            "workflow_sha256": {name: workflow_digest(name) for name in REQUIRED_NODES},
            "queue_busy": None,
            "comfy_root_configured": base is not None,
            "comfy_root_resolved": str(base) if base is not None else None,
            "endpoint": connection.endpoint,
            "admission_blocked": self._admission is not None,
            "admission_note": self._admission_note,
            "capability_note": "服务可达只说明节点与模型已登记，不等于视觉质量；真实能力需要一次真实推理确认。",
            "preview_bounds_note": (f"预览准入：短视频不超过 {VIDEO_MAX_SECONDS:.0f} 秒、"
                                    f"{VIDEO_MAX_BYTES // (1024 * 1024)} MiB，分析副本 "
                                    f"{VIDEO_FPS}fps、最长边 {VIDEO_LONG_EDGE}、最多 {VIDEO_MAX_FRAMES} 帧。"),
            # The separated states of this service.
            "connection": {"root_id": connection.root_id, "endpoint": connection.endpoint,
                           "enabled": connection.enabled, "revision": connection.revision},
            "connection_state": "enabled",
            "recommended_engine": self.recommended_engine(),
            "service_state": "unknown",
            "nodes_state": "unknown",
            "model_state": "unknown",
            # Comfy has no reliable interface for the residency of one named
            # model, so the residency stays unknown and the load is on demand.
            "load_state": "on_demand",
            "load_note": "本机 Comfy 没有按模型查询显存驻留的接口；权重是否已在显存中未知，推理时按需加载。",
            "path_state": "configured" if base is not None else "missing",
            "state_source": "service",
            "model_relative_paths": [f"models/text_encoders/{MODEL_FILE_NAME}",
                                     f"models/clip/{MODEL_FILE_NAME}",
                                     f"models/{MODEL_FILE_NAME}"],
            "model_file_found": None,
        # Whether the installed plugin accepts optional prompt overrides.
        # The fixed video graph uses the node's native defaults, so the
        # inputs are not required by that route.
            "prompt_input_state": "unknown",
            "prompt_input_missing": [],
            "prompt_inputs_required": False,
        }
        if not connection.enabled:
            result["reason"] = "CONNECTION_DISABLED"
            result["message"] = "本项目与本机 Comfy 的连接已断开；共享的 Comfy 服务没有被停止。"
            result["service_state"] = "disabled"
            result["connection_state"] = "disabled"
            # Disconnecting never unloads the shared Comfy service, so the
            # residency of the model stays unknown.
            result["load_state"] = "unknown"
            result["load_note"] = ("本项目已断开连接；共享的 Comfy 服务没有被停止，"
                                   "权重是否仍在显存中未知。")
            return result
        # The readiness of the path is the trust of the owner of the files,
        # not a weaker check of this snapshot.
        trusted_input = self._trusted_input()
        path_ready = trusted_input is not None
        result["path_state"] = "configured" if path_ready else "missing"
        if trusted_input is not None:
            found = any((trusted_input.parent / relative).is_file()
                        for relative in result["model_relative_paths"])
            result["model_file_found"] = found if found else None
        if client_error is not None:
            error = client_error
            result["reason"] = error.code
            result["message"] = error.message
            result["service_state"] = "offline"
            result["nodes_state"] = "unknown"
            result["model_state"] = "unknown"
            return result
        try:
            info = await self._metadata(client, "object_info", OBJECT_INFO_CACHE_SECONDS)
        except AppError as error:
            result["reason"] = error.code
            result["message"] = error.message
            result["service_state"] = "offline"
            result["nodes_state"] = "unknown"
            result["model_state"] = "unknown"
            if base is None:
                # A missing path never means that the service is not running.
                result["message"] = (f"{error.message}；本机 Comfy 目录尚未选择，"
                                     "目录缺失与服务状态是分开的两件事。")
            return result
        result["service_state"] = "online"
        missing = {kind: [node for node in REQUIRED_NODES[kind] if node not in info]
                   for kind in REQUIRED_NODES}
        for kind, nodes in missing.items():
            if nodes:
                result.setdefault("missing_nodes", {}).setdefault(kind, nodes)
        result["nodes_state"] = "complete" if not any(missing.values()) else "incomplete"
        video_graph = self._asset(VIDEO)
        prompt_required = workflow_uses_prompt_inputs(video_graph)
        prompt_state, missing_inputs = prompt_input_state(info)
        result["prompt_input_state"] = prompt_state
        result["prompt_input_missing"] = missing_inputs
        result["prompt_inputs_required"] = prompt_required
        options = model_options(info)
        if not options:
            result["model_state"] = "unknown"
        elif MODEL_FILE_NAME in options:
            result["model_state"] = "registered"
        else:
            result["model_state"] = "not_registered"
        try:
            queue = await self._metadata(client, "queue", QUEUE_CACHE_SECONDS)
            busy, reason = queue_is_busy(queue)
            result["queue_busy"] = busy
            if reason == "QUEUE_UNVERIFIED":
                result["reason"] = "QUEUE_UNVERIFIED"
                result["message"] = "无法确认 Comfy 队列状态，本轮不提交。"
                return result
        except AppError:
            result["queue_busy"] = None
        result["available_by_kind"] = {kind: not missing.get(kind) for kind in REQUIRED_NODES}
        # The optional prompt inputs are required only when the selected
        # workflow includes overrides. Native defaults remain usable
        # on stock plugins that do not expose those optional fields.
        if prompt_required and prompt_state != PROMPT_INPUT_SUPPORTED:
            result["available_by_kind"][VIDEO] = False
        # The input mode of the fixed video graph is a capability of the
        # plugin as well. A plugin without it refuses the run, so the video
        # kind is not advertised as available either.
        reader_mode = self._reader_mode(VIDEO)
        reader_state, reader_missing = reader_input_mode_state(info, reader_mode)
        if reader_state != READER_MODE_SUPPORTED:
            result["available_by_kind"][VIDEO] = False
        # The effective readiness of one media kind: the path is usable, the
        # nodes of that kind are there, the model is registered, the queue is
        # verifiably idle and the machine is not held by an unknown run.
        result["effective_readiness"] = {
            kind: bool(result["available_by_kind"].get(kind)
                       and result["model_state"] == "registered"
                       and path_ready
                       and result["queue_busy"] is False
                       and not result["admission_blocked"])
            for kind in REQUIRED_NODES}
        result["available"] = (all(result["available_by_kind"].values())
                               and result["model_state"] == "registered"
                               and path_ready)
        if base is None:
            result["reason"] = "COMFY_ROOT_NOT_CONFIGURED"
            result["message"] = "未选择本机 Comfy 目录；服务在线状态见上方，与目录缺失分开显示。"
        elif not path_ready:
            result["reason"] = "COMFY_ROOT_UNAVAILABLE"
            result["message"] = "选择的本机 Comfy 目录没有可用的 input 目录，无法创建工作流预览。"
        elif any(missing.get(kind) for kind in REQUIRED_NODES):
            result["reason"] = "REQUIRED_NODES_MISSING"
            result["message"] = "缺少工作流节点：" + "、".join(
                node for nodes in result.get("missing_nodes", {}).values() for node in nodes)
        elif prompt_required and prompt_state == PROMPT_INPUT_UNSUPPORTED_STATE:
            result["reason"] = PROMPT_INPUT_UNSUPPORTED
            result["message"] = PROMPT_INPUT_UNSUPPORTED_MESSAGE
        elif prompt_required and prompt_state == PROMPT_INPUT_UNKNOWN:
            result["reason"] = PROMPT_INPUT_UNREADABLE
            result["message"] = PROMPT_INPUT_UNREADABLE_MESSAGE
        elif reader_state == READER_MODE_UNSUPPORTED:
            result["reason"] = "COMFY_READER_MODE_UNSUPPORTED"
            result["message"] = "本机 Comfy 的 ReaVideoBreakdown 插件不支持输入模式：" + reader_mode
        elif reader_state == READER_MODE_UNKNOWN:
            result["reason"] = "COMFY_READER_MODE_UNREADABLE"
            result["message"] = "无法确认本机 Comfy 的输入模式能力：" + reader_mode
        elif result["model_state"] != "registered":
            result["reason"] = "MODEL_NOT_INSTALLED"
            result["message"] = "本机没有登记固定模型：" + MODEL_FILE_NAME
        elif result["queue_busy"]:
            result["reason"] = "QUEUE_BUSY"
            result["message"] = "Comfy 队列正在忙，本轮不会提交。"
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

    async def submit(self, media_id: str, profile_id: str, *, campaign_sample_id: str | None = None,
                     idempotency_key: str | None = None) -> dict:
        if self.campaign_debit is not None and idempotency_key is None:
            raise AppError("CAMPAIGN_IDEMPOTENCY_REQUIRED",
                           "验收预览必须绑定稳定请求身份", status_code=422)
        if idempotency_key is None:
            return await self._submit_new(media_id, profile_id,
                                          campaign_sample_id=campaign_sample_id)
        if (not isinstance(idempotency_key, str)
                or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._:-]{0,127}', idempotency_key)):
            raise AppError("INVALID_REQUEST", "预览幂等键格式无效", status_code=422)
        fingerprint = hashlib.sha256(json.dumps({
            "media_id": media_id,
            "profile_id": profile_id,
            "campaign_sample_id": campaign_sample_id,
        }, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        existing = self._submission_requests.get(idempotency_key)
        if existing is not None:
            if existing["fingerprint"] != fingerprint:
                raise AppError("IDEMPOTENCY_KEY_REUSED",
                               "该预览幂等键已绑定另一组输入", status_code=409)
            task = existing["task"]
        else:
            task = asyncio.create_task(self._submit_new(
                media_id, profile_id, campaign_sample_id=campaign_sample_id))
            self._submission_requests[idempotency_key] = {
                "fingerprint": fingerprint, "task": task,
                "created_at": time.time(),
            }
            # Consume an exception if the HTTP caller disconnected while the
            # shielded owner task was still doing its bounded preflight.
            task.add_done_callback(lambda done: done.exception()
                                   if not done.cancelled() else None)
        return await asyncio.shield(task)

    def get_submission_request(self, idempotency_key: str) -> dict:
        if (not isinstance(idempotency_key, str)
                or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._:-]{0,127}', idempotency_key)):
            raise AppError("INVALID_REQUEST", "预览请求身份格式无效", status_code=422)
        entry = self._submission_requests.get(idempotency_key)
        if entry is None:
            raise AppError("NOT_FOUND", "找不到仍在本次服务会话内的预览请求身份",
                           status_code=404)
        task = entry["task"]
        if not task.done():
            return {"request_id": idempotency_key, "state": "preparing",
                    "elapsed_ms": max(0, round((time.time() - entry["created_at"]) * 1000))}
        try:
            preview = task.result()
        except asyncio.CancelledError:
            return {"request_id": idempotency_key, "state": "failed",
                    "error": {"code": "REQUEST_INTERRUPTED",
                              "message": "请求执行被中断；不得重发该样本"}}
        except AppError as error:
            return {"request_id": idempotency_key, "state": "failed",
                    "error": {"code": error.code, "message": error.message,
                              "retryable": error.retryable}}
        except Exception:
            return {"request_id": idempotency_key, "state": "failed",
                    "error": {"code": "INTERNAL_ERROR",
                              "message": "预览请求失败；不得使用同一请求重新提交"}}
        return {"request_id": idempotency_key, "state": "accepted",
                "preview_id": preview["id"], "preview": preview}

    async def _submit_new(self, media_id: str, profile_id: str, *,
                          campaign_sample_id: str | None = None) -> dict:
        if profile_id not in MODEL_PROFILES:
            raise AppError("INVALID_REQUEST", "未知的工作流预览 profile", status_code=422)
        if self.campaign_debit is not None:
            if (not isinstance(campaign_sample_id, str)
                    or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,79}', campaign_sample_id)):
                raise AppError("CAMPAIGN_SAMPLE_REQUIRED", "本次验收请求缺少有效样本编号", status_code=422)
        elif campaign_sample_id is not None:
            raise AppError("CAMPAIGN_NOT_ACTIVE", "当前服务未启用验收 campaign", status_code=409)
        # A disconnected connection refuses the creation before any request
        # leaves this process: no metadata call, no preparation, no submission.
        if not self._connection.enabled:
            raise AppError("CONNECTION_DISABLED", "本项目与本机 Comfy 的连接已断开，无法创建工作流预览",
                           status_code=409)
        validate_loopback_endpoint(self._connection.endpoint)
        problem = self._input_root_problem()
        if problem == "COMFY_ROOT_NOT_CONFIGURED":
            raise AppError("COMFY_ROOT_NOT_CONFIGURED", "未配置本机 Comfy 根目录，工作流预览不可用",
                           status_code=503)
        if problem:
            raise AppError("COMFY_ROOT_UNAVAILABLE",
                           "配置的 Comfy 根目录不在可信边界内或没有可用的 input 目录",
                           status_code=503)
        self._reserve()
        try:
            if self.conflict_probe is not None:
                reason = self.conflict_probe()
                if reason:
                    raise AppError("RESOURCE_BUSY", f"当前不能启动工作流预览：{reason}", status_code=409)
            media, path = self.media.get(media_id)
            workflow = IMAGE if media.kind == "image" else VIDEO
            campaign_endpoint = self._connection.endpoint
            # Snapshot the exact graph bytes once for both the digest and the
            # graph that will be preflighted/submitted. The ordinary preview
            # path must not hash disk while submitting a stale cached graph.
            workflow_template, campaign_workflow_hash = self._read_workflow_asset(workflow, profile_id)
            model_sha_started = time.monotonic()
            model_sha256 = await asyncio.to_thread(self._verified_model_sha256, profile_id)
            model_sha_validation_ms = max(0, round(
                (time.monotonic() - model_sha_started) * 1000))
            if self.campaign_debit is not None:
                if self.campaign_validate is None:
                    raise AppError("CAMPAIGN_VALIDATOR_MISSING",
                                   "验收预算没有绑定本地预检校验器", status_code=503)
                campaign_client = self._client_instance(campaign_endpoint)
                actual_endpoint = getattr(campaign_client, "endpoint", None)
                if (not isinstance(actual_endpoint, str)
                        or actual_endpoint.rstrip("/") != campaign_endpoint.rstrip("/")):
                    raise AppError("CAMPAIGN_ENDPOINT_MISMATCH",
                                   "实际 Comfy 客户端地址与已授权地址不一致；未访问 Comfy",
                                   status_code=409)
            # The legacy owner may have taken the machine while the preflight
            # was preparing. The check is repeated before this run owns it.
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
        workflow = IMAGE if media.kind == "image" else VIDEO
        record = PreviewRecord(
            id="prv_" + uuid.uuid4().hex, media_id=media.id, media_sha256=media.sha256,
            media_kind=media.kind, profile_id=profile_id,
            model=MODEL_PROFILES[profile_id]["model"],
            workflow=workflow, token=uuid.uuid4().hex, campaign_sample_id=campaign_sample_id,
            campaign_endpoint=campaign_endpoint if self.campaign_debit is not None else None,
            workflow_template=workflow_template,
            workflow_sha256=campaign_workflow_hash,
            model_sha256=model_sha256,
            timings_ms={"model_sha_validation": model_sha_validation_ms,
                        "model_sha_cache_hit": self._last_model_sha_cache_hit,
                        "comfy_model_load": None,
                        "comfy_queue_wait": None,
                        "comfy_inference": None,
                        "preprocessing": None,
                        "comfy_submit": None,
                        "comfy_queue_inference_result_polling": None,
                        "result_parse": None,
                        "cleanup": None},
            created_at=now, updated_at=now)
        self.previews[record.id] = record
        self._admission = record.id
        task = asyncio.create_task(self._execute(record, path))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return preview_dto(record)

    def get_submission_by_idempotency_key(self, idempotency_key: str) -> dict:
        return self.get_submission_request(idempotency_key)

    def _verified_model_sha256(self, profile_id: str) -> str:
        """Hash the registered local weight and bind its current file identity.

        A cached digest is reused only while device/inode/size/mtime remain
        unchanged. The first hash is performed by the caller off the event
        loop and a before/after stat detects replacement during hashing.
        """
        profile = MODEL_PROFILES[profile_id]
        base = self.base()
        if base is None or not trusted_base(base):
            raise AppError("MODEL_PATH_UNTRUSTED", "本机模型路径不在已登记 Comfy 根目录内",
                           status_code=503)
        model_path = base / "models" / "text_encoders" / profile["model"]
        if not link_free_chain(model_path, base):
            raise AppError("MODEL_PATH_UNTRUSTED", "模型路径包含链接或重解析点；已拒绝使用",
                           status_code=503)
        try:
            before = model_path.stat()
        except OSError as error:
            raise AppError("MODEL_FILE_MISSING", "已批准的 text_encoders 模型文件不可读取",
                           status_code=503) from error
        if not model_path.is_file():
            raise AppError("MODEL_FILE_MISSING", "已批准的 text_encoders 模型文件不可读取",
                           status_code=503)
        identity = (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
        cache_key = (str(model_path), identity)
        digest = self._model_digest_cache.get(cache_key)
        self._last_model_sha_cache_hit = digest is not None
        if digest is None:
            digest = file_sha256(model_path)
            try:
                after = model_path.stat()
            except OSError as error:
                raise AppError("MODEL_CHANGED_DURING_HASH", "模型在身份核验期间发生变化；已拒绝提交",
                               status_code=409) from error
            after_identity = (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)
            if after_identity != identity or is_link(model_path):
                raise AppError("MODEL_CHANGED_DURING_HASH", "模型在身份核验期间发生变化；已拒绝提交",
                               status_code=409)
            self._model_digest_cache = {cache_key: digest}
        expected = self.expected_model_digests.get(profile_id)
        if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
            raise AppError("MODEL_EXPECTATION_UNAVAILABLE", "模型摘要期望值无效；已拒绝提交",
                           status_code=503)
        if digest != expected:
            raise AppError("MODEL_DIGEST_MISMATCH", "本机模型文件 SHA-256 与批准版本不符；未提交工作流",
                           status_code=409,
                           details={"expected_sha256": expected,
                                    "actual_sha256": digest})
        return digest

    async def _preflight(self, kind: str, *, client=None, workflow_template=None,
                         profile_id: str = PROFILE_ID) -> dict:
        profile = MODEL_PROFILES.get(profile_id)
        if profile is None:
            raise AppError("INVALID_REQUEST", "未知的工作流预览 profile", status_code=422)
        model_name = profile["model"]
        if not self._connection.enabled:
            raise AppError("CONNECTION_DISABLED", "本项目与本机 Comfy 的连接已断开",
                           status_code=409)
        # The same trust contract as the owner of the files, checked before
        # any request leaves this process.
        problem = self._input_root_problem()
        if problem == "COMFY_ROOT_NOT_CONFIGURED":
            raise AppError("COMFY_ROOT_NOT_CONFIGURED", "未配置本机 Comfy 根目录，工作流预览不可用",
                           status_code=503)
        if problem:
            raise AppError("COMFY_ROOT_UNAVAILABLE",
                           "配置的 Comfy 根目录不在可信边界内或没有可用的 input 目录",
                           status_code=503)
        client = client or self._client_instance()
        info = await self._metadata(client, "object_info", OBJECT_INFO_CACHE_SECONDS)
        missing = [node for node in REQUIRED_NODES[kind] if node not in info]
        if missing:
            raise AppError("REQUIRED_NODES_MISSING", "缺少工作流节点：" + "、".join(missing),
                           status_code=503, details={"missing_nodes": missing})
        if kind == VIDEO:
            # Optional prompt fields are required only for a graph that
            # explicitly overrides them. The retired H3 graph uses native defaults.
            graph_for_capabilities = (workflow_template if workflow_template is not None
                                      else self._asset(VIDEO, profile_id))
            if workflow_uses_prompt_inputs(graph_for_capabilities):
                state, missing_inputs = prompt_input_state(info)
            else:
                state, missing_inputs = PROMPT_INPUT_SUPPORTED, []
            if state == PROMPT_INPUT_UNSUPPORTED_STATE:
                raise AppError(PROMPT_INPUT_UNSUPPORTED, PROMPT_INPUT_UNSUPPORTED_MESSAGE,
                               status_code=503, details={"missing_inputs": missing_inputs})
            if state not in {PROMPT_INPUT_SUPPORTED, "not_required"}:
                raise AppError(PROMPT_INPUT_UNREADABLE, PROMPT_INPUT_UNREADABLE_MESSAGE,
                               status_code=503, details={"missing_inputs": missing_inputs})
            # The input mode of the fixed graph is a capability of the plugin.
            # A plugin without it refuses the run; it never falls back to the
            # legacy video batch without saying so.
            mode = self._reader_mode(VIDEO, graph=workflow_template, profile_id=profile_id)
            if mode != READER_MODE_LEGACY:
                reader_state, missing_modes = reader_input_mode_state(info, mode)
                if reader_state == READER_MODE_UNSUPPORTED:
                    raise AppError("COMFY_READER_MODE_UNSUPPORTED",
                                   "本机 Comfy 的 ReaVideoBreakdown 插件不支持输入模式：" + mode,
                                   status_code=503,
                                   details={"mode": mode, "missing_modes": missing_modes})
                if reader_state != READER_MODE_SUPPORTED:
                    raise AppError("COMFY_READER_MODE_UNREADABLE",
                                   "无法确认本机 Comfy 的输入模式能力：" + mode,
                                   status_code=503, details={"mode": mode})
        options = model_options(info)
        if model_name not in options:
            raise AppError("MODEL_NOT_INSTALLED", "本机没有登记固定模型：" + model_name,
                           status_code=503)
        queue = await self._metadata(client, "queue", QUEUE_CACHE_SECONDS)
        busy, reason = queue_is_busy(queue)
        if busy:
            raise AppError("RESOURCE_BUSY",
                           "Comfy 队列正在忙" if reason == "QUEUE_BUSY" else "无法确认 Comfy 队列状态",
                           status_code=409, details={"reason": reason})
        return info

    async def _metadata(self, client, operation: str, cache_seconds: float):
        """Coalesce and bound the slow aggregate metadata reads per endpoint."""
        endpoint = getattr(client, "endpoint", self._connection.endpoint)
        key = (str(endpoint).rstrip("/"), operation)
        now = time.monotonic()
        cached = self._metadata_cache.get(key) if cache_seconds > 0 else None
        if cached is not None and cached[0] > now:
            if cached[2] is not None:
                raise cached[2]
            return cached[1]
        lock = self._metadata_locks.setdefault(key, asyncio.Lock())
        async with lock:
            now = time.monotonic()
            cached = self._metadata_cache.get(key) if cache_seconds > 0 else None
            if cached is not None and cached[0] > now:
                if cached[2] is not None:
                    raise cached[2]
                return cached[1]
            request = client.object_info if operation == "object_info" else client.queue
            try:
                async with asyncio.timeout(self.settings.comfy_timeout_seconds):
                    value = await request()
            except TimeoutError as exc:
                label = "节点元数据" if operation == "object_info" else "队列"
                error = AppError("ENGINE_UNAVAILABLE",
                                 f"本机 Comfy {label}请求超过总时限",
                                 status_code=503, retryable=True)
                self._metadata_cache[key] = (time.monotonic() + 1.0, None, error)
                raise error from exc
            except AppError as error:
                self._metadata_cache[key] = (time.monotonic() + 1.0, None, error)
                raise
            if cache_seconds > 0:
                self._metadata_cache[key] = (time.monotonic() + cache_seconds, value, None)
            else:
                self._metadata_cache.pop(key, None)
            return value

    def get(self, preview_id: str) -> dict:
        record = self.previews.get(preview_id)
        if record is None:
            raise AppError("PREVIEW_NOT_FOUND", "找不到工作流预览", status_code=404)
        return preview_dto(record)

    def cancel(self, preview_id: str) -> dict:
        """Withdraw the publication of one run.

        The command is a receipt, not a state. The phase and the execution
        state keep describing the work that is still running, so a reader can
        never mistake the cancel command for a terminal state.
        """
        record = self.previews.get(preview_id)
        if record is None:
            raise AppError("PREVIEW_NOT_FOUND", "找不到工作流预览", status_code=404)
        if record.phase in {"succeeded", "failed", "cancelled"}:
            return preview_dto(record)
        record.cancel_requested = True
        record.updated_at = time.time()
        record.warnings.append("已收到取消请求，本次结果不再发布；远端推理仍在跟踪。")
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
        # While this run works, its cleanup is pending. A reader can never
        # mistake a waiting run for a settled one.
        record.cleanup_state = "pending"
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
            if record.cancel_requested and record.phase == "running":
                # The work of this run ended with a withdrawn publication.
                record.phase = "cancelled"
            cleanup_started = time.monotonic()
            await self._cleanup(record)
            record.timings_ms["cleanup"] = max(0, round(
                (time.monotonic() - cleanup_started) * 1000))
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
        if (record.campaign_endpoint is not None
                and self._connection.endpoint.rstrip("/") != record.campaign_endpoint.rstrip("/")):
            raise AppError("CAMPAIGN_ENDPOINT_CHANGED",
                           "预检后 Comfy 连接已变化；本轮未向新地址发送请求", status_code=409)
        client = self._client_instance(record.campaign_endpoint)
        if record.campaign_endpoint is not None:
            actual_endpoint = getattr(client, "endpoint", None)
            if (not isinstance(actual_endpoint, str)
                    or actual_endpoint.rstrip("/") != record.campaign_endpoint.rstrip("/")):
                raise AppError("CAMPAIGN_ENDPOINT_MISMATCH",
                               "实际 Comfy 客户端地址与授权地址不一致；未发送请求", status_code=409)
        if self.campaign_debit is not None:
            if self.campaign_validate is None:
                raise AppError("CAMPAIGN_VALIDATOR_MISSING",
                               "验收预算没有绑定本地预检校验器", status_code=503)
            action = {
                "sample_id": record.campaign_sample_id,
                "media_sha256": record.media_sha256,
                "media_kind": record.media_kind,
                "profile_id": record.profile_id,
                "model_name": record.model,
                "model_sha256": record.model_sha256,
                "workflow_sha256": record.workflow_sha256,
                "endpoint": record.campaign_endpoint or self._connection.endpoint,
            }
            try:
                # Receipt validation hashes bound files. Keep that blocking
                # local work off the ASGI loop so status and cancellation stay
                # responsive while it runs. The worker remains the owner until
                # the read-only validation returns; cancellation is checked
                # before any Comfy request follows it.
                await asyncio.to_thread(self.campaign_validate, action)
            except Exception as error:
                raise AppError("CAMPAIGN_SCOPE_REJECTED",
                               "验收请求未通过本地候选、样本、服务和运行时绑定校验；没有向 Comfy 提交",
                               status_code=409) from error
            if record.cancel_requested:
                record.phase = "cancelled"
                return
        preflight_started = time.monotonic()
        try:
            async with asyncio.timeout(PREFLIGHT_TIMEOUT_SECONDS):
                info = await self._preflight(record.workflow, client=client,
                                             workflow_template=record.workflow_template,
                                             profile_id=record.profile_id)
        except TimeoutError as error:
            raise AppError("ENGINE_PREFLIGHT_TIMEOUT",
                           "Comfy 预检超过总时限；没有向 Comfy 提交",
                           status_code=503, retryable=True) from error
        finally:
            record.timings_ms["preflight"] = max(0, round(
                (time.monotonic() - preflight_started) * 1000))
        if record.cancel_requested:
            record.phase = "cancelled"
            return
        record.phase = "running"
        record.updated_at = time.time()

        missing = [node for node in REQUIRED_NODES[record.workflow] if node not in info]
        if missing:
            raise AppError("REQUIRED_NODES_MISSING", "缺少工作流节点：" + "、".join(missing),
                           status_code=503, details={"missing_nodes": missing})
        if record.workflow == VIDEO:
            # The capability is read again here, because the plugin may have
            # changed between the preflight and this worker. A capability
            # that is gone is refused before the input copy is prepared and
            # before the graph is sent, so nothing is submitted and the
            # cleanup of this run is released with it.
            graph_for_capabilities = record.workflow_template
            if workflow_uses_prompt_inputs(graph_for_capabilities):
                state, missing_inputs = prompt_input_state(info)
            else:
                state, missing_inputs = PROMPT_INPUT_SUPPORTED, []
            if state == PROMPT_INPUT_UNSUPPORTED_STATE:
                raise AppError(PROMPT_INPUT_UNSUPPORTED, PROMPT_INPUT_UNSUPPORTED_MESSAGE,
                               status_code=503, details={"missing_inputs": missing_inputs})
            if state not in {PROMPT_INPUT_SUPPORTED, "not_required"}:
                raise AppError(PROMPT_INPUT_UNREADABLE, PROMPT_INPUT_UNREADABLE_MESSAGE,
                               status_code=503, details={"missing_inputs": missing_inputs})
            mode = self._reader_mode(VIDEO, graph=record.workflow_template,
                                     profile_id=record.profile_id)
            if mode != READER_MODE_LEGACY:
                reader_state, missing_modes = reader_input_mode_state(info, mode)
                if reader_state == READER_MODE_UNSUPPORTED:
                    raise AppError("COMFY_READER_MODE_UNSUPPORTED",
                                   "本机 Comfy 的 ReaVideoBreakdown 插件不支持输入模式：" + mode,
                                   status_code=503,
                                   details={"mode": mode, "missing_modes": missing_modes})
                if reader_state != READER_MODE_SUPPORTED:
                    raise AppError("COMFY_READER_MODE_UNREADABLE",
                                   "无法确认本机 Comfy 的输入模式能力：" + mode,
                                   status_code=503, details={"mode": mode})
        options = model_options(info)
        if record.model not in options:
            raise AppError("MODEL_NOT_INSTALLED", "本机没有登记固定模型：" + record.model,
                           status_code=503)

        preprocess_started = time.monotonic()
        input_name = await self._prepare_input(record, path)
        record.timings_ms["preprocessing"] = max(0, round(
            (time.monotonic() - preprocess_started) * 1000))
        if record.cancel_requested:
            record.phase = "cancelled"
            return

        # The queue is read again right before the single submission, because
        # the copy preparation above awaited. Comfy offers no atomic queue
        # lease, so a known occupation is refused and an unreadable queue is
        # never treated as idle.
        queue = await self._metadata(client, "queue", 0)
        busy, reason = queue_is_busy(queue)
        if busy:
            raise AppError("RESOURCE_BUSY",
                           "Comfy 队列正在忙，本轮没有提交" if reason == "QUEUE_BUSY"
                           else "无法确认 Comfy 队列状态，本轮没有提交",
                           status_code=409, details={"reason": reason})
        if record.cancel_requested:
            record.phase = "cancelled"
            return

        graph = self._build_graph(record, input_name,
                                  template=record.workflow_template)
        # Capture the actual submitted graph, not a later template read.
        record.submitted_graph_sha256 = hashlib.sha256(json.dumps(
            graph, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        config_graph = json.loads(json.dumps(graph))
        for node in config_graph.values():
            for key in ("image", "file", "filename_prefix", "path"):
                if key in node.get("inputs", {}):
                    node["inputs"][key] = "<request-bound-input>"
        record.generation_config = {**record.generation_config, "graph": config_graph, "profile_id": record.profile_id,
            "sampling": {"analysis_fps": VIDEO_FPS if record.workflow == VIDEO else None,
                         "analysis_duration": record.analysis_duration},
            "input_copy_sha256": record.input_copy_sha256}
        # From here the remote service may have accepted the graph. The
        # identity of the run is unconfirmed until a valid prompt id arrives.
        record.submission_state = "identity_unconfirmed"
        record.execution_state = "unknown"
        record.updated_at = time.time()
        if self.campaign_debit is not None:
            try:
                self.campaign_debit({
                    "sample_id": record.campaign_sample_id,
                    "media_sha256": record.media_sha256,
                    "media_kind": record.media_kind,
                    "profile_id": record.profile_id,
                    "model_name": record.model,
                    "model_sha256": record.model_sha256,
                    "workflow_sha256": record.workflow_sha256,
                    "endpoint": record.campaign_endpoint or getattr(
                        client, "endpoint", self._connection.endpoint),
                })
            except Exception as error:
                record.submission_state = "not_sent"
                record.execution_state = "not_started"
                raise AppError("CAMPAIGN_BUDGET_REJECTED",
                               "验收预算未允许本次提交；Comfy 未收到工作流",
                               status_code=409) from error
        submit_started = time.monotonic()
        try:
            response = await client.submit(graph)
        except AppError as error:
            record.timings_ms["comfy_submit"] = max(0, round(
                (time.monotonic() - submit_started) * 1000))
            if error.code == "ENGINE_REJECTED":
                # A proven rejection never started an execution.
                record.submission_state = "rejected"
                record.execution_state = "not_started"
            else:
                record.submission_state = "unknown"
                record.execution_state = "unknown"
            raise
        record.timings_ms["comfy_submit"] = max(0, round(
            (time.monotonic() - submit_started) * 1000))
        prompt_id = valid_prompt_id(response.get("prompt_id"))
        node_errors = response.get("node_errors")
        if prompt_id is None:
            # A 2xx without a usable prompt id is not a proven rejection. The
            # execution of this run is unknown and its files are kept.
            record.submission_state = "unknown"
            record.execution_state = "unknown"
            raise AppError("SUBMISSION_UNKNOWN", "Comfy 没有返回可用的 prompt_id；本轮终态未知",
                           status_code=503)
        record.prompt_id = prompt_id
        record.submission_state = "identified"
        record.execution_state = "running"
        record.updated_at = time.time()

        history_started = time.monotonic()
        history = await self._await_history(record, client)
        record.timings_ms["comfy_queue_inference_result_polling"] = max(0, round(
            (time.monotonic() - history_started) * 1000))
        if history is None:
            record.execution_state = "unknown"
            raise AppError("ENGINE_TIMEOUT", "工作流未在时限内返回终态", status_code=503)
        record.execution_state = "terminal"
        # The outputs of this run are collected for every terminal state, so a
        # failed execution still reports what it wrote.
        parse_started = time.monotonic()
        self._collect_outputs(record, history)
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
        raw = node_text(history, JSON_NODE[record.workflow])
        if record.cancel_requested:
            record.phase = "cancelled"
            record.warnings.append("执行终态已观察，但结果按取消意图没有发布。")
            return
        record.raw = raw
        if record.workflow == IMAGE:
            cards = parse_image_answer(raw, record.profile_id)
            warnings: list[str] = []
        else:
            cards, warnings = parse_video_answer(raw, record.analysis_duration, record.profile_id)
        record.timings_ms["result_parse"] = max(0, round(
            (time.monotonic() - parse_started) * 1000))
        record.warnings.extend(warnings)
        record.warnings.append("工作流采样是近似分镜与近似时间，未验证完整动作覆盖；不生成正式时间线。")
        await self._cleanup(record)
        if record.cleanup_state != "released":
            raise AppError("CLEANUP_UNCONFIRMED", "本轮临时文件清理未确认，结果没有发布", status_code=503)
        if record.cancel_requested:
            record.phase = "cancelled"
            return
        record.shots = cards
        # The original reports are published only with the successful and
        # cleaned result of this run, and only for the video workflow that
        # produces them.
        if record.workflow == VIDEO:
            record.workflow_reports = collect_workflow_reports(history, record.prompt_id)
        record.phase = "succeeded"

    # ---- input preparation ---------------------------------------------
    async def _await_history(self, record: PreviewRecord, client) -> dict | None:
        """Wait for the terminal history of this exact prompt id.

        A history record that exists but carries no terminal status is not a
        terminal state. A transient read failure is recovered inside the same
        total deadline and never turns into a new submission. The run stays
        unknown when the deadline passes.
        """
        deadline = time.monotonic() + PREVIEW_TIMEOUT_SECONDS
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return None
            try:
                # One read never waits longer than the remaining deadline.
                entry = await client.history(record.prompt_id, timeout_seconds=remaining)
            except AppError as error:
                if error.code != "ENGINE_UNAVAILABLE":
                    raise
                if time.monotonic() > deadline:
                    return None
                await asyncio.sleep(POLL_INTERVAL_SECONDS)
                continue
            if entry is not None and history_status(entry) is not None:
                return entry
            if time.monotonic() > deadline:
                return None
            await asyncio.sleep(POLL_INTERVAL_SECONDS)

    async def _prepare_input(self, record: PreviewRecord, path: Path) -> str:
        if self.base() is None:
            raise AppError("COMFY_ROOT_NOT_CONFIGURED", "未配置本机 Comfy 根目录", status_code=503)
        input_root, _ = self.trusted_roots()
        if input_root is None:
            raise AppError("COMFY_ROOT_UNAVAILABLE", "配置的 Comfy 根目录不在可信边界内", status_code=503)
        if not input_root.is_dir():
            raise AppError("COMFY_ROOT_UNAVAILABLE", "配置的 Comfy input 目录不可用", status_code=503)
        target = input_root / record.token
        try:
            target.mkdir(parents=False, exist_ok=False)
        except OSError as exc:
            raise AppError("ENGINE_UNAVAILABLE", "无法创建本轮独立的 Comfy 临时目录", status_code=503) from exc
        record.created_dirs.append(str(target))
        if record.workflow == IMAGE:
            destination = target / "input.png"
            # The responsibility for this file is registered before it is
            # written, so a failed copy is still cleaned.
            record.created_files.append(str(destination))
            owned_source = self.media.copy_for_analysis(record.media_id, destination)
            name = f"{record.token}/input.png"
        else:
            # The decoder reads a verified per-request source snapshot.
            source = target / ("source" + path.suffix.lower())
            record.created_files.append(str(source))
            owned_source = self.media.copy_for_analysis(record.media_id, source)
            name = await self._prepare_video(record, source, target)
        record.generation_config["owned_source"] = owned_source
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
        # The upload metadata already carries the probed duration of the
        # source, so an over long source is refused before any copy is made.
        media = self.media.refs.get(record.media_id)
        uploaded_duration = getattr(media, "duration_seconds", None)
        if uploaded_duration is not None and uploaded_duration > VIDEO_MAX_SECONDS:
            raise AppError("MEDIA_LIMIT_EXCEEDED",
                           f"视频时长 {uploaded_duration:.2f} 秒超过 {VIDEO_MAX_SECONDS:.0f} 秒预览上限；不会静默截短",
                           status_code=422, details={"duration_seconds": uploaded_duration})
        source = await asyncio.to_thread(self._probe_video, ffprobe, path)
        if source["duration"] is not None and source["duration"] > VIDEO_MAX_SECONDS:
            raise AppError("MEDIA_LIMIT_EXCEEDED",
                           f"视频时长 {source['duration']:.2f} 秒超过 {VIDEO_MAX_SECONDS:.0f} 秒预览上限；不会静默截短",
                           status_code=422, details={"duration_seconds": source["duration"]})
        destination = target / "analysis.mp4"
        # The transcode may leave a partial file behind. The responsibility is
        # registered before the write, so a failed transcode is still cleaned.
        record.created_files.append(str(destination))
        args = [ffmpeg, "-nostdin", "-v", "error", "-n", "-i", str(path), "-map", "0:v:0", "-an",
                "-vf", f"fps={VIDEO_FPS},scale={VIDEO_LONG_EDGE}:{VIDEO_LONG_EDGE}"
                       ":force_original_aspect_ratio=decrease:force_divisible_by=2",
                "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", str(destination)]
        code = await asyncio.to_thread(self._run_ffmpeg, args)
        if code != 0:
            raise AppError("MEDIA_INVALID", "视频分析副本生成失败", status_code=422)
        analysis = await asyncio.to_thread(self._probe_video, ffprobe, destination)
        self._require_proven_copy(analysis)
        record.analysis_duration = analysis["duration"]
        source_duration = source["duration"]
        analysis_duration = analysis["duration"]
        record.warnings.append(
            f"视频以 {VIDEO_FPS}fps、最长边 {VIDEO_LONG_EDGE}、{analysis['frames']} 帧的分析副本运行；"
            f"源容器时长 {source_duration:.2f} 秒，分析副本时长 {analysis_duration:.2f} 秒；"
            "源与副本是不同且近似的时间轴，音频没有被分析。")
        if source_duration and analysis_duration and analysis_duration + 0.05 < source_duration:
            # The admitted container and the analysed visual copy do not
            # cover the same interval. The uncovered range is named, but
            # nothing is claimed about what it contains.
            record.warnings.append(
                f"分析只代表 {analysis_duration:.2f} 秒的视觉副本时间轴，"
                f"并未覆盖或证明完整的 {source_duration:.2f} 秒容器内容。")
        return f"{record.token}/analysis.mp4"

    @staticmethod
    def _require_proven_copy(analysis: dict) -> None:
        """The analysis copy must prove its own bounds before it is submitted.

        An unknown value is never read as zero and never passes an upper
        bound check.
        """
        for name in ("duration", "fps", "frames", "width", "height"):
            value = analysis.get(name)
            if value is None or not math.isfinite(float(value)) or float(value) <= 0:
                raise AppError("MEDIA_INVALID", f"分析副本的{name}无法确认", status_code=422,
                               details={"field": name})
        if analysis["frames"] > VIDEO_MAX_FRAMES:
            raise AppError("MEDIA_LIMIT_EXCEEDED",
                           f"分析副本 {analysis['frames']} 帧超过 {VIDEO_MAX_FRAMES} 帧上限",
                           status_code=422, details={"frames": analysis["frames"]})
        if analysis["fps"] > VIDEO_FPS + 1e-6:
            raise AppError("MEDIA_LIMIT_EXCEEDED", "分析副本帧率超过预览上限", status_code=422,
                           details={"fps": analysis["fps"], "limit": VIDEO_FPS})
        if max(analysis["width"], analysis["height"]) > VIDEO_LONG_EDGE:
            raise AppError("MEDIA_LIMIT_EXCEEDED", "分析副本长边超过预览上限", status_code=422)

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
        container = value.get("format") or {}
        duration = container.get("duration")
        if duration is None:
            duration = stream.get("duration")
        frames = stream.get("nb_read_frames")
        try:
            frames = int(frames) if frames is not None else None
        except (TypeError, ValueError):
            frames = None
        width = stream.get("width")
        height = stream.get("height")
        try:
            width = int(width) if width is not None else None
            height = int(height) if height is not None else None
        except (TypeError, ValueError):
            width = height = None
        return {"duration": _positive_float(duration), "fps": _positive_float(_parse_rate(
            stream.get("avg_frame_rate"))), "frames": frames, "width": width, "height": height}

    # ---- graph ----------------------------------------------------------
    def _collect_outputs(self, record: PreviewRecord, history: dict) -> None:
        """Validate the SaveImage receipts of this run.

        Only a file that this run can prove to own is recorded. A receipt that
        points somewhere else is never deleted and is never reported as
        cleaned. A receipt without a file behind it is not a verified output.
        """
        node = KEYFRAME_NODE[record.workflow]
        if node is None:
            # The photo graph has no SaveImage node. The speculative video
            # output directory is never touched by the photo path.
            record.output_state = "not_applicable"
            return
        outputs = history.get("outputs")
        entry = outputs.get(node) if isinstance(outputs, dict) else None
        images = entry.get("images") if isinstance(entry, dict) else None
        input_root, output_root = self.trusted_roots()
        if output_root is None:
            record.output_state = "unconfirmed"
            record.warnings.append("本机 Comfy 根目录的信任边界未确认，未确认任何输出文件的归属。")
            return
        if not isinstance(images, list) or not images:
            # No receipt at all. The token of this run is checked as well: a
            # link, an unreadable path or a path that cannot be proven is
            # never a proven absence.
            owned = output_root / record.token
            if not link_free_chain(owned, output_root):
                record.output_state = "unconfirmed"
                record.warnings.append("本轮输出路径不是可信路径，未确认任何输出文件的归属。")
                return
            try:
                exists = owned.exists()
                directory = owned.is_dir()
                content = any(owned.iterdir()) if directory else False
            except OSError:
                record.output_state = "unconfirmed"
                record.warnings.append("本轮输出目录无法读取，未确认任何输出文件的归属。")
                return
            if exists and not directory:
                record.output_state = "unconfirmed"
                record.warnings.append("本轮输出路径不是目录，未确认任何输出文件的归属。")
                return
            if content:
                record.output_state = "unconfirmed"
                record.warnings.append("本轮输出目录存在内容但没有回执，未确认归属，未删除任何文件。")
            else:
                record.output_state = "absent"
            return
        verified: list[str] = []
        for item in images:
            if not isinstance(item, dict):
                record.output_state = "unconfirmed"
                break
            filename = item.get("filename")
            subfolder = item.get("subfolder")
            kind = item.get("type")
            if (not isinstance(filename, str) or not filename or "/" in filename
                    or "\\" in filename or filename in {".", ".."}):
                record.output_state = "unconfirmed"
                break
            if kind != "output" or subfolder != record.token:
                record.output_state = "unconfirmed"
                break
            # The name must be the output of the keyframes prefix of this run.
            if not KEYFRAME_NAME.match(filename):
                record.output_state = "unconfirmed"
                break
            path = self._owned_file(output_root, record.token, filename)
            if path is None or not path.is_file():
                # A receipt without a file behind it proves nothing.
                record.output_state = "unconfirmed"
                break
            verified.append(str(path))
        if record.output_state == "unconfirmed":
            record.warnings.append("SaveImage 回执的文件归属无法确认，未删除任何输出文件。")
            return
        record.output_state = "verified"
        record.output_files = verified
        record.keyframes = [Path(path).name for path in verified]

    def _owned_file(self, root: Path, token: str, name: str) -> Path | None:
        """Prove that one file of this run is inside the trusted boundary.

        The names are checked as they are configured. They are never resolved
        first, so the identity of a link stays visible and is refused.
        """
        try:
            base = self.base()
            if base is None or not trusted_base(base):
                return None
            if is_link(root):
                return None
            owned_dir = root / token
            candidate = owned_dir / name
            if candidate.parent != owned_dir:
                return None
            if not link_free_chain(candidate, root):
                return None
            return candidate
        except OSError:
            return None

    def _read_workflow_asset(self, workflow: str, profile_id: str = PROFILE_ID) -> tuple[dict, str]:
        """Read one fixed graph once so its digest and submitted template share bytes."""
        path = _workflow_path(workflow, profile_id)
        raw = path.read_bytes()
        graph = json.loads(raw.decode("utf-8"))
        if not isinstance(graph, dict):
            raise AppError("WORKFLOW_INVALID", "固定工作流结构无效", status_code=503)
        return graph, hashlib.sha256(raw).hexdigest()

    def _reader_mode(self, workflow: str, *, graph: dict | None = None,
                     profile_id: str = PROFILE_ID) -> str:
        """The input mode that the fixed graph of this workflow asks for."""
        graph = graph if graph is not None else self._asset(workflow, profile_id)
        inputs = graph.get("4", {}).get("inputs", {})
        value = inputs.get(READER_INPUT_MODE_INPUT, READER_MODE_LEGACY)
        return value if isinstance(value, str) and value else READER_MODE_LEGACY

    def _build_graph(self, record: PreviewRecord, input_name: str,
                     *, template: dict | None = None) -> dict:
        graph = (copy.deepcopy(template) if template is not None
                 else self._asset(record.workflow, record.profile_id))
        if record.workflow == IMAGE:
            graph["1"]["inputs"]["image"] = input_name
        else:
            graph["1"]["inputs"]["file"] = input_name
            graph["9"]["inputs"]["filename_prefix"] = f"{record.token}/keyframes"
        graph["3"]["inputs"]["clip_name"] = record.model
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
        if record.output_state == "unconfirmed":
            record.cleanup_state = "unknown"
            record.warnings.append("本轮输出文件的归属未确认，输出文件保持原样。")
            return
        retained: list[str] = []
        for path_text in list(record.created_files) + list(record.output_files):
            if not self._remove_owned_file(Path(path_text), record):
                retained.append(path_text)
        for path_text in record.created_dirs:
            if not self._remove_empty_dir(Path(path_text)):
                retained.append(path_text)
        if record.output_state == "verified":
            _, output_root = self.trusted_roots()
            if output_root is not None:
                owned = output_root / record.token
                if owned.is_dir() and not self._remove_empty_dir(owned):
                    retained.append(str(owned))
        if retained:
            record.cleanup_state = "unknown"
            record.warnings.append("以下本轮临时路径未能确认清理：" + "、".join(retained))
        else:
            record.cleanup_state = "released"

    def _remove_owned_file(self, path: Path, record: PreviewRecord) -> bool:
        """Delete one file that this run created, inside its own directory.

        The whole path chain is proved again before the file is touched.
        """
        try:
            input_root, output_root = self.trusted_roots()
            if input_root is None or output_root is None:
                return False
            for root in (input_root, output_root):
                if root is None:
                    continue
                if path.parent != root / record.token:
                    continue
                owned = self._owned_file(root, record.token, path.name)
                if owned is None:
                    return False
                if not owned.exists():
                    return True
                owned.unlink()
                return not owned.exists()
            return False
        except OSError:
            return False

    def _remove_empty_dir(self, path: Path) -> bool:
        """Remove a directory only when it is empty and inside the boundary."""
        try:
            input_root, output_root = self.trusted_roots()
            allowed = [root for root in (input_root, output_root) if root is not None]
            if not any(path.parent == root / path.parent.name or path.parent == root
                       for root in allowed):
                return False
            if is_link(path) or not path.is_dir():
                return False
            if any(path.iterdir()):
                return False
            path.rmdir()
            return not path.exists()
        except OSError:
            return False
