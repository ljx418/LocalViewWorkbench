"""S3-Q16 Comfy route adapter (candidate ``S3-Q16-COMFY-ADAPTER-01``).

This module is the smallest route specific execution/receipt adapter for the
S3-Q16 quality set on the approved Comfy primary route.  It drives LVW's
public API only::

    POST /api/v1/media
    POST /api/v1/engine-previews      (header ``X-LVW-Campaign-Sample-ID``)
    GET  /api/v1/engine-previews/{id}

It never talks to ComfyUI directly, never starts or stops a service, never
mutates the shared queue, never unloads a model, never mutates the parent
ledger and never decides a semantic quality verdict.  The budget unit is one
accepted LVW Comfy workflow submission for one frozen sample; the internal
model forward pass count of the shared service is not observable here and is
never reported.

The only execution input is the sanitized projection
``reports/v0-s3/product-gate0/quality-execution-inputs.frozen.json``.  The
frozen quality set, the blind prelabels, the original file names, the
expected answers and the human drafts are never read.

The semantic score of the exact raw output bytes belongs to an independent
external reviewer.  This module only validates such score receipts and
aggregates them over the fixed denominator.  It binds the aggregation to the
exact bytes of the sanitized frozen projection, so no aggregate is ever
computed over an arbitrary set of sixteen rows.

This module cannot authenticate a reviewer.  It only checks that the
independence claims handed to it are internally consistent; an external gate
must inspect the actual isolation receipt and the actual score evidence.

Nothing in this module starts a service, opens a socket by itself, writes a
file or claims a Stage verdict.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping, Protocol
from urllib.parse import quote, urlsplit

# --------------------------------------------------------------------------
# frozen identity of this candidate
# --------------------------------------------------------------------------
CANDIDATE_ID = "S3-Q16-COMFY-ADAPTER-01"
PHASE_KIND = "S3_Q16_COMFY_ADAPTER_01"
ROUTE = "comfy-primary"
EXECUTION_RECEIPT_KIND = "S3_Q16_COMFY_EXECUTION_RECEIPT/1"
SCORE_RECEIPT_KIND = "S3_Q16_COMFY_SCORE_RECEIPT/1"
SCORE_RESULT_KIND = "S3_Q16_COMFY_SCORE_RESULT/1"
INDEPENDENCE_KIND = "lvw.s3-independent-review-isolation/1"

PROJECTION_SCHEMA_VERSION = "lvw.s3-quality-execution/1"
PROJECTION_PATH = "reports/v0-s3/product-gate0/quality-execution-inputs.frozen.json"

# The public route identity of the frozen Comfy primary profile.  The adapter
# refuses any other profile or model name: the route is bound, not chosen.
PROFILE_ID = "comfy-qwen35-9b-v1"
MODEL_FILE_NAME = "Qwen3.5-9B-abliterated_int8_convrot.safetensors"

# The exact digests of the two frozen graph assets of the route:
#   lvw/backend/app/workflows/image.json
#   lvw/backend/app/workflows/video.json
# The binding accepts nothing else.  A changed graph file is a refusal and
# never a silent re-route.
FROZEN_WORKFLOW_SHA256_IMAGE = "2a331e63bfa92911af93994053bd297e2aa422c74d24599f80066885ce0ac1d1"
FROZEN_WORKFLOW_SHA256_VIDEO = "52397cdc6061d8098ccb1bb22b366f7849391b05848cf2e953c6e3128ade0b21"

# The fixed denominator of the S3-Q16 quality set.  It is never derived from
# the data and it never shrinks.
FIXED_IMAGES = 10
FIXED_VIDEOS = 6
FIXED_TOTAL = 16

# One charged action is one accepted LVW Comfy workflow submission for one
# frozen sample.  The adapter never performs more submissions than the
# denominator has rows, whatever budget it was given.
MAX_PUBLIC_SUBMISSIONS = FIXED_TOTAL
MAX_ACTIONS = FIXED_TOTAL

# The frozen quality bounds of the S3-Q16 contract.
FROZEN_DIMENSIONS = (
    "主体/环境",
    "光线/构图/风格",
    "动作/时间或静图不虚构",
    "事实/创作分离",
    "Prompt可用性",
)
DIMENSION_MIN = 0
DIMENSION_MAX = 2
PER_SAMPLE_TOTAL_MIN = 8
IMAGE_USABLE_MIN = 8
VIDEO_USABLE_MIN = 5
CRITICAL_HALLUCINATIONS_MAX = 0

TERMINAL_PHASES = frozenset({"succeeded", "failed", "cancelled"})
RELEASED_CLEANUP = "released"

# The structural shape of the fixed answers.  This is a structure check, not a
# semantic judgement: the words of an answer are never interpreted here.
IMAGE_REQUIRED_FIELDS = ("observations", "camera", "positive_prompt",
                         "negative_prompt", "uncertainties")
VIDEO_REQUIRED_SHOT_FIELDS = ("description", "video_prompt")

# The only supported fenced wrapper of a raw answer.
RAW_FENCE_PATTERN = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL)

# Bounds.  The production source limits of the media owner are reused; no
# grace is added here.
IMAGE_SOURCE_MAX_BYTES = 20 * 1024 * 1024
VIDEO_SOURCE_MAX_BYTES = 256 * 1024 * 1024
MAX_RAW_BYTES = 1024 * 1024
SOURCE_READ_CHUNK_BYTES = 1024 * 1024
DEFAULT_POLL_INTERVAL_SECONDS = 2.0
DEFAULT_DEADLINE_SECONDS = 900.0
MAX_POLLS = 6000

PROJECTION_TOP_LEVEL_KEYS = frozenset({"schema_version", "spec_version",
                                       "fixed_denominator", "samples"})
PROJECTION_ROW_KEYS = frozenset({"asset_id", "media_kind", "source_sha256",
                                  "source_bytes", "input_reference"})
SAFE_REFERENCE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
PROMPT_ID_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1"})

MEDIA_PATH = "/api/v1/media"
PREVIEWS_PATH = "/api/v1/engine-previews"
CAMPAIGN_SAMPLE_HEADER = "X-LVW-Campaign-Sample-ID"


class ComfyAdapterError(ValueError):
    """A refusal or a contract violation with a stable code.

    The code is the stable part of the error.  The message is a diagnostic
    and never changes the classification of a row.
    """

    def __init__(self, code: str, message: str = "") -> None:
        self.code = code
        super().__init__(code if not message else f"{code}: {message}")


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------
def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False)


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _is_int(value: Any) -> bool:
    """Strict integer test.  ``bool`` is an ``int`` subclass and is rejected."""
    return type(value) is int


def _is_hex(value: Any, length: int) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{%d}" % length, value) is not None


def load_projection_bytes(path) -> bytes:
    """Read the frozen projection as exact bytes.

    The caller binds the bytes to the registered SHA.  This helper never
    parses, relaxes or repairs the projection.
    """
    return Path(path).read_bytes()


# --------------------------------------------------------------------------
# the sanitized execution projection
# --------------------------------------------------------------------------
def validate_projection(raw: bytes, *, expected_sha256: str) -> dict:
    """Validate the sanitized execution projection and return its rows.

    Only the sanitized projection is read.  The frozen quality set and the
    blind prelabels are not part of this module and are never opened.
    """
    if not isinstance(raw, (bytes, bytearray)):
        raise ComfyAdapterError("PROJECTION_NOT_BYTES")
    if not _is_hex(expected_sha256, 64):
        raise ComfyAdapterError("PROJECTION_SHA_INVALID")
    digest = sha256_bytes(bytes(raw))
    if digest != expected_sha256:
        raise ComfyAdapterError("PROJECTION_SHA_MISMATCH")
    try:
        document = json.loads(bytes(raw).decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ComfyAdapterError("PROJECTION_NOT_JSON") from error
    if not isinstance(document, dict):
        raise ComfyAdapterError("PROJECTION_NOT_OBJECT")
    if set(document) != PROJECTION_TOP_LEVEL_KEYS:
        raise ComfyAdapterError("PROJECTION_SHAPE_INVALID")
    if document["schema_version"] != PROJECTION_SCHEMA_VERSION:
        raise ComfyAdapterError("PROJECTION_SCHEMA_INVALID")
    denominator = document["fixed_denominator"]
    if denominator != {"images": FIXED_IMAGES, "videos": FIXED_VIDEOS, "total": FIXED_TOTAL}:
        raise ComfyAdapterError("PROJECTION_DENOMINATOR_INVALID")
    samples = document["samples"]
    if not isinstance(samples, list) or len(samples) != FIXED_TOTAL:
        raise ComfyAdapterError("PROJECTION_ROW_COUNT_INVALID")

    rows: list[dict] = []
    seen: set[str] = set()
    images = 0
    videos = 0
    for index, sample in enumerate(samples):
        if not isinstance(sample, dict) or set(sample) != PROJECTION_ROW_KEYS:
            raise ComfyAdapterError(f"PROJECTION_ROW_SHAPE_INVALID:{index}")
        asset_id = sample["asset_id"]
        if not isinstance(asset_id, str) or not asset_id.strip():
            raise ComfyAdapterError(f"PROJECTION_ASSET_ID_INVALID:{index}")
        if asset_id in seen:
            raise ComfyAdapterError("PROJECTION_DUPLICATE_ASSET_ID:" + asset_id)
        seen.add(asset_id)
        media_kind = sample["media_kind"]
        if media_kind not in {"image", "video"}:
            raise ComfyAdapterError("PROJECTION_MEDIA_KIND_INVALID:" + asset_id)
        source_sha256 = sample["source_sha256"]
        if not _is_hex(source_sha256, 64):
            raise ComfyAdapterError("PROJECTION_SOURCE_SHA_INVALID:" + asset_id)
        source_bytes = sample["source_bytes"]
        if not _is_int(source_bytes) or source_bytes <= 0:
            raise ComfyAdapterError("PROJECTION_SOURCE_BYTES_INVALID:" + asset_id)
        reference = sample["input_reference"]
        if not isinstance(reference, str) or SAFE_REFERENCE.fullmatch(reference) is None:
            raise ComfyAdapterError("PROJECTION_REFERENCE_INVALID:" + asset_id)
        if media_kind == "image":
            images += 1
            limit = IMAGE_SOURCE_MAX_BYTES
        else:
            videos += 1
            limit = VIDEO_SOURCE_MAX_BYTES
        if source_bytes > limit:
            raise ComfyAdapterError("PROJECTION_SOURCE_TOO_LARGE:" + asset_id)
        rows.append({
            "index": index,
            "asset_id": asset_id,
            "media_kind": media_kind,
            "source_sha256": source_sha256,
            "source_bytes": source_bytes,
            "input_reference": reference,
        })
    if images != FIXED_IMAGES or videos != FIXED_VIDEOS:
        raise ComfyAdapterError("PROJECTION_KIND_MIX_INVALID")
    return {"sha256": digest, "document": document, "rows": rows}


# --------------------------------------------------------------------------
# the public LVW API boundary
# --------------------------------------------------------------------------
def validate_loopback_api_base(base_url: str) -> str:
    """Accept only a literal loopback LVW API base.

    A caller supplied Comfy URL is never accepted: the adapter addresses the
    LVW service on this host and the service owns the Comfy connection.
    """
    if not isinstance(base_url, str) or not base_url.strip():
        raise ComfyAdapterError("API_BASE_MISSING")
    text = base_url.strip()
    try:
        parsed = urlsplit(text)
        port = parsed.port
    except ValueError as error:
        raise ComfyAdapterError("API_BASE_INVALID") from error
    if not (parsed.scheme == "http" and parsed.hostname in LOOPBACK_HOSTS
            and port is not None and port >= 1
            and parsed.path in {"", "/"}
            and not parsed.query and not parsed.fragment
            and not parsed.username and not parsed.password):
        raise ComfyAdapterError("API_BASE_NOT_LOOPBACK")
    return text


class Transport(Protocol):
    """The transport of the public LVW API boundary."""

    def request(self, method: str, url: str, *, headers: Mapping[str, str],
                body: bytes) -> tuple[int, bytes]:
        ...


class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Refuse every redirect.

    The default urllib opener follows 3xx answers, so a loopback answer that
    points somewhere else would be followed silently.  This handler returns
    no redirect request, so the redirect is reported to the caller as an
    HTTP error and the configured local service is never swapped.
    """

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D102
        return None


class UrllibTransport:
    """A proxy free HTTP transport for the loopback LVW API.

    The transport reads no environment proxy and follows no redirect, so the
    configured local service cannot be swapped for another host.
    """

    def __init__(self, timeout_seconds: float = 120.0) -> None:
        self.timeout_seconds = timeout_seconds
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}),
                                                   NoRedirectHandler())

    def request(self, method: str, url: str, *, headers: Mapping[str, str],
                body: bytes) -> tuple[int, bytes]:
        request = urllib.request.Request(url, data=body or None, method=method)
        for key, value in headers.items():
            request.add_header(key, value)
        try:
            with self._opener.open(request, timeout=self.timeout_seconds) as response:
                return int(response.status), response.read()
        except urllib.error.HTTPError as error:
            return int(error.code), error.read()


def _safe_filename(value: str) -> str:
    """A multipart file name that cannot break the header of the request."""
    name = re.sub(r"[^A-Za-z0-9._-]", "_", str(value))[:120]
    return name or "source"


class LvwPublicApi:
    """The public LVW API boundary of the Comfy primary route.

    Every request of the adapter goes through this class, so the route can
    be exercised in process without a socket and the exact request shape is
    observable in one place.
    """

    def __init__(self, base_url: str, *, transport: Transport,
                 timeout_seconds: float = 120.0) -> None:
        self.base_url = validate_loopback_api_base(base_url)
        if transport is None:
            raise ComfyAdapterError("API_TRANSPORT_MISSING")
        self.transport = transport
        self.timeout_seconds = timeout_seconds
        self.requests: list[dict] = []

    def _url(self, path: str) -> str:
        return self.base_url.rstrip("/") + path

    def _request(self, method: str, path: str, *, headers: Mapping[str, str] | None = None,
                 body: bytes = b"") -> dict:
        url = self._url(path)
        header_map = {str(key): str(value) for key, value in (headers or {}).items()}
        self.requests.append({"method": method, "url": url, "headers": header_map,
                              "body_bytes": len(body)})
        try:
            status, payload = self.transport.request(method, url, headers=header_map,
                                                      body=body or b"")
        except ComfyAdapterError:
            raise
        except Exception as error:
            raise ComfyAdapterError("API_TRANSPORT_FAILURE",
                                    type(error).__name__) from error
        if not _is_int(status) or not (100 <= status < 600):
            raise ComfyAdapterError("API_STATUS_INVALID")
        if not isinstance(payload, (bytes, bytearray)):
            raise ComfyAdapterError("API_BODY_INVALID")
        try:
            document = json.loads(bytes(payload).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ComfyAdapterError("API_BODY_NOT_JSON") from error
        if not isinstance(document, dict):
            raise ComfyAdapterError("API_ENVELOPE_INVALID")
        if status >= 400:
            error_body = document.get("error")
            code = "HTTP_%d" % status
            if isinstance(error_body, dict) and isinstance(error_body.get("code"), str):
                code = error_body["code"]
            raise ComfyAdapterError("API_ERROR:" + code)
        data = document.get("data")
        if not isinstance(data, dict):
            raise ComfyAdapterError("API_DATA_INVALID")
        return data

    def upload_media(self, path, *, filename: str, idempotency_key: str) -> dict:
        """Upload one prepared source file through the public media owner."""
        payload = Path(path).read_bytes()
        boundary = "----lvw-s3-q16-" + uuid.uuid4().hex
        body = bytearray()
        body += ("--%s\r\n" % boundary).encode("ascii")
        body += ('Content-Disposition: form-data; name="file"; filename="%s"\r\n'
                 % _safe_filename(filename)).encode("utf-8")
        body += b"Content-Type: application/octet-stream\r\n\r\n"
        body += payload
        body += ("\r\n--%s--\r\n" % boundary).encode("ascii")
        headers = {
            "Content-Type": "multipart/form-data; boundary=%s" % boundary,
            "Idempotency-Key": idempotency_key,
        }
        return self._request("POST", MEDIA_PATH, headers=headers, body=bytes(body))

    def submit_preview(self, media_id: str, profile_id: str, *,
                       campaign_sample_id: str) -> dict:
        """Submit one workflow preview for one frozen sample.

        The sample number travels in the campaign header.  The debit of the
        acceptance budget belongs to the app bound campaign owner; the
        adapter never debits a second time and never writes a ledger.
        """
        body = canonical_json({"media_id": media_id, "profile_id": profile_id}).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            CAMPAIGN_SAMPLE_HEADER: campaign_sample_id,
        }
        return self._request("POST", PREVIEWS_PATH, headers=headers, body=body)

    def get_preview(self, preview_id: str) -> dict:
        """Read the state of one preview of this run."""
        return self._request("GET", PREVIEWS_PATH + "/" + quote(preview_id, safe=""))


# --------------------------------------------------------------------------
# the bound route identity
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class RouteBinding:
    """The identity of the Comfy route that this adapter is allowed to use.

    The workflow digests are the exact digests of the two current frozen graph
    files of the profile; any other digest is refused.  The model digest is
    the digest that the fresh run packet rebinds; it is required here, and
    this adapter records it without ever claiming to have read the installed
    file.
    """

    profile_id: str = PROFILE_ID
    model_file_name: str = MODEL_FILE_NAME
    model_sha256: str | None = None
    workflow_sha256_image: str = FROZEN_WORKFLOW_SHA256_IMAGE
    workflow_sha256_video: str = FROZEN_WORKFLOW_SHA256_VIDEO

    def workflow_sha256(self, media_kind: str) -> str:
        if media_kind == "image":
            return self.workflow_sha256_image
        if media_kind == "video":
            return self.workflow_sha256_video
        raise ComfyAdapterError("WORKFLOW_KIND_UNKNOWN:" + str(media_kind))

    def validate(self) -> None:
        if self.profile_id != PROFILE_ID:
            raise ComfyAdapterError("BINDING_PROFILE_MISMATCH")
        if self.model_file_name != MODEL_FILE_NAME:
            raise ComfyAdapterError("BINDING_MODEL_MISMATCH")
        if self.model_sha256 is None:
            raise ComfyAdapterError("BINDING_MODEL_SHA_MISSING")
        if not _is_hex(self.model_sha256, 64):
            raise ComfyAdapterError("BINDING_MODEL_SHA_INVALID")
        for kind, value, expected in (
                ("image", self.workflow_sha256_image, FROZEN_WORKFLOW_SHA256_IMAGE),
                ("video", self.workflow_sha256_video, FROZEN_WORKFLOW_SHA256_VIDEO)):
            if not _is_hex(value, 64):
                raise ComfyAdapterError("BINDING_WORKFLOW_SHA_INVALID:" + kind)
            if value != expected:
                raise ComfyAdapterError("BINDING_WORKFLOW_SHA_MISMATCH:" + kind)


# --------------------------------------------------------------------------
# the execution adapter
# --------------------------------------------------------------------------
class ComfyQualityPhase:
    """The route specific Q16 execution adapter over the public LVW API.

    The phase is composable and has no command line.  It performs at most one
    workflow submission per frozen row, never retries, never replaces a
    sample and keeps every unexecuted, refused, timed out or unknown row
    inside the fixed denominator.
    """

    def __init__(self, *, run_id: str, candidate_sha: str, authorization_sha256: str,
                 projection_path, projection_sha256: str, binding: RouteBinding,
                 api: LvwPublicApi, input_root, max_actions: int = MAX_ACTIONS,
                 poll_interval_seconds: float = DEFAULT_POLL_INTERVAL_SECONDS,
                 deadline_seconds: float = DEFAULT_DEADLINE_SECONDS,
                 max_polls: int = MAX_POLLS,
                 sleep: Callable[[float], None] = time.sleep,
                 monotonic: Callable[[], float] = time.monotonic,
                 action_observer: Callable[[dict], None] | None = None,
                 synthetic: bool = False) -> None:
        if not isinstance(run_id, str) or not run_id.strip():
            raise ComfyAdapterError("RUN_ID_INVALID")
        if not _is_hex(candidate_sha, 40):
            raise ComfyAdapterError("CANDIDATE_SHA_INVALID")
        if not _is_hex(authorization_sha256, 64):
            raise ComfyAdapterError("AUTHORIZATION_SHA_INVALID")
        if not _is_hex(projection_sha256, 64):
            raise ComfyAdapterError("PROJECTION_SHA_INVALID")
        if not _is_int(max_actions) or max_actions < 0:
            raise ComfyAdapterError("ACTION_BUDGET_INVALID")
        if poll_interval_seconds < 0 or deadline_seconds <= 0:
            raise ComfyAdapterError("TIMING_INVALID")
        if not _is_int(max_polls) or max_polls < 1:
            raise ComfyAdapterError("POLL_BUDGET_INVALID")
        if not isinstance(binding, RouteBinding):
            raise ComfyAdapterError("BINDING_INVALID")
        binding.validate()
        if api is None:
            raise ComfyAdapterError("API_MISSING")
        self.run_id = run_id
        self.candidate_sha = candidate_sha
        self.authorization_sha256 = authorization_sha256
        self.projection_path = Path(projection_path)
        self.projection_sha256 = projection_sha256
        self.binding = binding
        self.api = api
        self.input_root = Path(input_root)
        self.max_actions = max_actions
        self.poll_interval_seconds = poll_interval_seconds
        self.deadline_seconds = deadline_seconds
        self.max_polls = max_polls
        self._sleep = sleep
        self._monotonic = monotonic
        self._action_observer = action_observer
        self.synthetic = bool(synthetic)
        self._charged_actions = 0
        self._submitted_samples: set[str] = set()
        self._prompt_owner: dict[str, dict] = {}

    # -- budget ---------------------------------------------------------
    @property
    def effective_max_actions(self) -> int:
        """The budget of this run: the granted budget, capped by the rows."""
        return min(self.max_actions, MAX_PUBLIC_SUBMISSIONS)

    @property
    def charged_actions(self) -> int:
        return self._charged_actions

    # -- the run --------------------------------------------------------
    def run(self) -> dict:
        """Execute the fixed sixteen rows and return the execution receipt."""
        raw = load_projection_bytes(self.projection_path)
        projection = validate_projection(raw, expected_sha256=self.projection_sha256)
        records: list[dict] = []
        for row in projection["rows"]:
            records.append(self._execute_row(row))
        return self._receipt(projection, records)

    def _execute_row(self, row: dict) -> dict:
        record: dict = {
            "index": row["index"],
            "asset_id": row["asset_id"],
            "media_kind": row["media_kind"],
            "source_sha256": row["source_sha256"],
            "source_bytes": row["source_bytes"],
            "input_reference": row["input_reference"],
            "media_id": None, "media_sha256": None, "media_bytes": None,
            "preview_id": None,
            "profile_id": self.binding.profile_id,
            "model": self.binding.model_file_name,
            "workflow": row["media_kind"],
            "workflow_sha256": self.binding.workflow_sha256(row["media_kind"]),
            "prompt_id": None,
            "submitted": False, "charged_action": False,
            "execution_status": "NOT_RUN", "reason": None,
            "terminal_phase": None, "execution_state": None,
            "cleanup_state": None, "cleanup_proven": False,
            "raw": None, "raw_sha256": None, "raw_bytes": None, "raw_preserved": False,
            "workflow_report_source_prompt_id": None,
            "keyframes": 0, "polls": 0, "late_result": False, "error": None,
        }
        if row["asset_id"] in self._submitted_samples:
            record["execution_status"] = "BLOCKED"
            record["reason"] = "DUPLICATE_SAMPLE:" + row["asset_id"]
            return record
        if self._charged_actions >= self.effective_max_actions:
            record["execution_status"] = "BLOCKED"
            record["reason"] = "ACTION_BUDGET_EXHAUSTED"
            return record
        try:
            path = self._verify_source(row)
        except ComfyAdapterError as error:
            record["execution_status"] = "BLOCKED"
            record["reason"] = error.code
            return record
        try:
            media = self.api.upload_media(path, filename=row["input_reference"],
                                          idempotency_key=self._idempotency_key(row))
        except ComfyAdapterError as error:
            record["execution_status"] = "BLOCKED"
            record["reason"] = error.code
            return record
        problem = self._check_media(media, row)
        if problem:
            record["execution_status"] = "BLOCKED"
            record["reason"] = problem
            return record
        record["media_id"] = media["id"]
        record["media_sha256"] = media["sha256"]
        record["media_bytes"] = media["bytes"]

        # The submission is the one charged action of this row.  The debit
        # itself belongs to the app bound campaign owner.
        self._charged_actions += 1
        record["submitted"] = True
        record["charged_action"] = True
        self._submitted_samples.add(row["asset_id"])
        try:
            dto = self.api.submit_preview(record["media_id"], self.binding.profile_id,
                                          campaign_sample_id=row["asset_id"])
        except ComfyAdapterError as error:
            record["execution_status"] = "BLOCKED"
            record["reason"] = "SUBMISSION_UNKNOWN" if error.code.startswith("API_TRANSPORT") \
                else error.code
            return record
        if self._action_observer is not None:
            self._action_observer({
                "asset_id": row["asset_id"],
                "media_kind": row["media_kind"],
                "media_id": record["media_id"],
                "profile_id": self.binding.profile_id,
                "workflow_sha256": record["workflow_sha256"],
                "charged_action": True,
            })
        problem = self._check_identity(dto, record, row)
        if problem:
            record["execution_status"] = "BLOCKED"
            record["reason"] = problem
            return record
        record["preview_id"] = dto.get("id")
        if not isinstance(record["preview_id"], str) or not record["preview_id"]:
            record["execution_status"] = "BLOCKED"
            record["reason"] = "PREVIEW_ID_INVALID"
            return record
        terminal, late = self._poll(record)
        record["late_result"] = late
        if terminal is None:
            record["execution_status"] = "BLOCKED"
            record["reason"] = "LATE_RESULT" if late else "PREVIEW_TIMEOUT"
            return record
        return self._evaluate_terminal(record, row, terminal, late=late)

    # -- the prepared source --------------------------------------------
    def _verify_source(self, row: dict) -> Path:
        """Verify the prepared source file of one row.

        The parent coordinator prepares the real media under the run input
        root.  A file that does not reproduce the frozen hash and byte count
        is refused; the sample is never replaced, reordered or substituted.
        """
        reference = row["input_reference"]
        if SAFE_REFERENCE.fullmatch(reference) is None:
            raise ComfyAdapterError("SOURCE_REFERENCE_INVALID:" + row["asset_id"])
        root = self.input_root
        if root.is_symlink() or not root.is_dir():
            raise ComfyAdapterError("SOURCE_ROOT_INVALID")
        path = root / reference
        if path.is_symlink():
            raise ComfyAdapterError("SOURCE_SYMLINK_REFUSED:" + row["asset_id"])
        if not path.is_file():
            raise ComfyAdapterError("SOURCE_MISSING:" + row["asset_id"])
        real_root = Path(os.path.realpath(root))
        real_path = Path(os.path.realpath(path))
        if real_path.parent != real_root:
            raise ComfyAdapterError("SOURCE_OUTSIDE_ROOT:" + row["asset_id"])
        size = path.stat().st_size
        if size != row["source_bytes"]:
            raise ComfyAdapterError("SOURCE_SIZE_MISMATCH:" + row["asset_id"])
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            while True:
                chunk = stream.read(SOURCE_READ_CHUNK_BYTES)
                if not chunk:
                    break
                digest.update(chunk)
        if digest.hexdigest() != row["source_sha256"]:
            raise ComfyAdapterError("SOURCE_HASH_MISMATCH:" + row["asset_id"])
        return path

    def _idempotency_key(self, row: dict) -> str:
        return "s3-q16-" + row["asset_id"]

    # -- identity checks -------------------------------------------------
    @staticmethod
    def _check_media(media: Any, row: dict) -> str | None:
        if not isinstance(media, dict):
            return "MEDIA_RESPONSE_INVALID"
        media_id = media.get("id")
        if not isinstance(media_id, str) or not media_id:
            return "MEDIA_ID_INVALID"
        if media.get("sha256") != row["source_sha256"]:
            return "SOURCE_LINKAGE_MISMATCH:" + row["asset_id"]
        if media.get("kind") != row["media_kind"]:
            return "MEDIA_KIND_MISMATCH:" + row["asset_id"]
        if media.get("bytes") != row["source_bytes"]:
            return "SOURCE_BYTES_MISMATCH:" + row["asset_id"]
        return None

    def _check_identity(self, dto: Any, record: dict, row: dict) -> str | None:
        if not isinstance(dto, dict):
            return "PREVIEW_RESPONSE_INVALID"
        if dto.get("profile_id") != self.binding.profile_id:
            return "IDENTITY_PROFILE_MISMATCH:" + row["asset_id"]
        if dto.get("model") != self.binding.model_file_name:
            return "IDENTITY_MODEL_MISMATCH:" + row["asset_id"]
        if dto.get("workflow") != row["media_kind"]:
            return "IDENTITY_WORKFLOW_KIND_MISMATCH:" + row["asset_id"]
        if dto.get("workflow_sha256") != self.binding.workflow_sha256(row["media_kind"]):
            return "IDENTITY_WORKFLOW_HASH_MISMATCH:" + row["asset_id"]
        if dto.get("media_id") != record["media_id"]:
            return "SOURCE_LINKAGE_MISMATCH:" + row["asset_id"]
        if dto.get("media_sha256") != row["source_sha256"]:
            return "SOURCE_LINKAGE_MISMATCH:" + row["asset_id"]
        return None

    # -- the terminal state ----------------------------------------------
    def _poll(self, record: dict) -> tuple[dict | None, bool]:
        """Wait for the terminal state of this preview.

        The wait is bounded by the deadline and by the poll budget.  A state
        that only appears after the deadline is a late result and never a
        pass.
        """
        deadline = self._monotonic() + self.deadline_seconds
        polls = 0
        while True:
            try:
                dto = self.api.get_preview(record["preview_id"])
            except ComfyAdapterError:
                return None, False
            polls += 1
            record["polls"] = polls
            if isinstance(dto, dict) and dto.get("phase") in TERMINAL_PHASES:
                return dto, False
            if polls >= self.max_polls:
                return None, False
            if self._monotonic() >= deadline:
                # One last read decides whether a terminal state arrived after
                # the deadline.  A late answer is never a pass; an answer that
                # is still not terminal is a timeout.
                try:
                    final = self.api.get_preview(record["preview_id"])
                except ComfyAdapterError:
                    return None, False
                polls += 1
                record["polls"] = polls
                if isinstance(final, dict) and final.get("phase") in TERMINAL_PHASES:
                    return final, True
                return None, False
            self._sleep(self.poll_interval_seconds)

    def _evaluate_terminal(self, record: dict, row: dict, dto: dict, *,
                           late: bool) -> dict:
        phase = dto.get("phase")
        record["terminal_phase"] = phase
        record["execution_state"] = dto.get("execution_state")
        record["cleanup_state"] = dto.get("cleanup_state")
        record["cleanup_proven"] = dto.get("cleanup_state") == RELEASED_CLEANUP
        error = dto.get("error")
        record["error"] = error if isinstance(error, dict) else None
        raw = dto.get("raw")
        if isinstance(raw, str) and raw:
            raw_bytes = raw.encode("utf-8")
            if len(raw_bytes) > MAX_RAW_BYTES:
                record["execution_status"] = "BLOCKED"
                record["reason"] = "RAW_TOO_LARGE"
                return record
            record["raw"] = raw
            record["raw_sha256"] = sha256_bytes(raw_bytes)
            record["raw_bytes"] = len(raw_bytes)
            record["raw_preserved"] = True
        if late:
            record["execution_status"] = "BLOCKED"
            record["reason"] = "LATE_RESULT"
            return record
        if phase == "succeeded":
            prompt_id = dto.get("prompt_id")
            if not isinstance(prompt_id, str) or PROMPT_ID_PATTERN.fullmatch(prompt_id) is None:
                record["execution_status"] = "BLOCKED"
                record["reason"] = "PROMPT_ID_INVALID"
                return record
            owner = self._prompt_owner.get(prompt_id)
            if owner is not None:
                # The same prompt id can never belong to two samples.  The
                # first row loses its claim as well: neither row is trusted.
                owner["execution_status"] = "BLOCKED"
                owner["reason"] = "DUPLICATE_PROMPT_ID:" + prompt_id
                owner["prompt_id"] = None
                record["execution_status"] = "BLOCKED"
                record["reason"] = "DUPLICATE_PROMPT_ID:" + prompt_id
                return record
            record["prompt_id"] = prompt_id
            self._prompt_owner[prompt_id] = record
            if not record["raw_preserved"]:
                record["execution_status"] = "FAIL"
                record["reason"] = "RAW_MISSING"
                return record
            problem = check_raw_structure(row["media_kind"], record["raw"])
            if problem:
                record["execution_status"] = "FAIL"
                record["reason"] = problem
                return record
            if row["media_kind"] == "video":
                reports = dto.get("workflow_reports")
                source = reports.get("source") if isinstance(reports, dict) else None
                if not isinstance(source, dict):
                    record["execution_status"] = "BLOCKED"
                    record["reason"] = "PROMPT_LINKAGE_MISSING"
                    return record
                if source.get("prompt_id") != prompt_id:
                    record["execution_status"] = "BLOCKED"
                    record["reason"] = "PROMPT_LINKAGE_MISMATCH"
                    return record
                record["workflow_report_source_prompt_id"] = source.get("prompt_id")
                keyframes = dto.get("keyframes")
                record["keyframes"] = len(keyframes) if isinstance(keyframes, list) else 0
            if not record["cleanup_proven"]:
                record["execution_status"] = "BLOCKED"
                record["reason"] = "CLEANUP_UNCERTAIN"
                return record
            record["execution_status"] = "PASS"
            record["reason"] = "EXECUTION_VERIFIED"
            return record
        if phase == "failed":
            code = (record["error"] or {}).get("code")
            if code == "SUBMISSION_UNKNOWN" or dto.get("execution_state") == "unknown":
                record["execution_status"] = "BLOCKED"
                record["reason"] = "UNKNOWN_EXECUTION"
                return record
            record["execution_status"] = "FAIL"
            record["reason"] = "EXECUTION_FAILED:" + str(code)
            return record
        if phase == "cancelled":
            record["execution_status"] = "FAIL"
            record["reason"] = "PUBLICATION_WITHDRAWN"
            return record
        record["execution_status"] = "BLOCKED"
        record["reason"] = "TERMINAL_STATE_UNEXPECTED:" + str(phase)
        return record

    # -- the receipt ------------------------------------------------------
    def _receipt(self, projection: dict, records: list[dict]) -> dict:
        counts = {"PASS": 0, "FAIL": 0, "BLOCKED": 0, "NOT_RUN": 0}
        for record in records:
            counts[record["execution_status"]] = counts.get(record["execution_status"], 0) + 1
        return {
            "kind": EXECUTION_RECEIPT_KIND,
            "phase": PHASE_KIND,
            "candidate_id": CANDIDATE_ID,
            "route": ROUTE,
            "run_id": self.run_id,
            "candidate_sha": self.candidate_sha,
            "authorization_sha256": self.authorization_sha256,
            "projection_path": str(self.projection_path),
            "projection_sha256": projection["sha256"],
            "profile_id": self.binding.profile_id,
            "model_file_name": self.binding.model_file_name,
            "model_sha256": self.binding.model_sha256,
            "workflow_sha256": {
                "image": self.binding.workflow_sha256_image,
                "video": self.binding.workflow_sha256_video,
            },
            "lvw_api_base_url": self.api.base_url,
            "fixed_denominator": {"images": FIXED_IMAGES, "videos": FIXED_VIDEOS,
                                  "total": FIXED_TOTAL},
            "max_actions": self.max_actions,
            "effective_max_actions": self.effective_max_actions,
            "charged_actions": self._charged_actions,
            "action_unit": "one accepted LVW Comfy workflow submission for one frozen sample",
            "internal_model_invocations_reported": False,
            "rows": records,
            "execution_counts": counts,
            "stage_pass_claim": False,
            "product_execution_authorized": False,
            "synthetic": self.synthetic,
        }


# --------------------------------------------------------------------------
# the structural check of a raw answer
# --------------------------------------------------------------------------
def _unwrap_raw(text: str) -> str | None:
    """Remove only the known wrappers of a raw answer.

    Two wrappers are known and supported: a closing ``</think>`` block of the
    fixed answer format, and a single fenced code block.  Nothing else is
    removed.  ``None`` means that the wrapper itself is not one of the known
    ones, and the answer is refused.
    """
    if "</think>" in text:
        text = text.rsplit("</think>", 1)[1]
    text = text.strip()
    if text.startswith("```"):
        match = RAW_FENCE_PATTERN.fullmatch(text)
        if match is None:
            return None
        text = match.group(1).strip()
    return text


def check_raw_structure(media_kind: str, raw: str) -> str | None:
    """Check the structure of one raw answer.

    This is a structure check and never a semantic one.  The words of an
    answer are never interpreted, scored or compared here; only the shape of
    the fixed answer of the two graphs is verified, so a malformed answer is
    never published as a scored answer.

    The parser is strict: after the known wrappers are removed, the whole
    remaining text must be exactly one JSON object.  No JSON substring is
    ever extracted out of surrounding text, so trailing or leading arbitrary
    text is refused instead of being silently dropped.
    """
    if not isinstance(raw, str) or not raw.strip():
        return "RAW_MALFORMED"
    text = _unwrap_raw(raw)
    if text is None or not text:
        return "RAW_MALFORMED"
    value: Any
    try:
        value = json.loads(text)
    except (json.JSONDecodeError, ValueError):
        return "RAW_MALFORMED"
    if not isinstance(value, dict):
        return "RAW_MALFORMED"
    if "_raw" in value or "_error" in value:
        return "RAW_MALFORMED"
    if media_kind == "image":
        missing = [name for name in IMAGE_REQUIRED_FIELDS if name not in value]
        if missing:
            return "RAW_MALFORMED"
        return None
    shots = value.get("shots")
    if not isinstance(shots, list) or not shots:
        return "RAW_MALFORMED"
    for item in shots:
        if not isinstance(item, dict):
            return "RAW_MALFORMED"
        if any(name not in item for name in VIDEO_REQUIRED_SHOT_FIELDS):
            return "RAW_MALFORMED"
    return None


# --------------------------------------------------------------------------
# the independent score receipt and its aggregation
# --------------------------------------------------------------------------
def validate_score_receipt(document: Any) -> dict:
    """Validate one independent score receipt.

    A score receipt is the evidence of an independent reviewer about the
    exact raw output bytes of one row.  It carries no semantic judgement of
    this module: the dimensions are read, never produced.
    """
    if not isinstance(document, dict):
        raise ComfyAdapterError("SCORE_RECEIPT_NOT_OBJECT")
    for key in ("run_id", "candidate_sha", "projection_sha256", "asset_id",
                "source_sha256", "raw_sha256", "reviewer_id", "session_id"):
        value = document.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ComfyAdapterError("SCORE_RECEIPT_FIELD_MISSING:" + key)
    if not _is_hex(document["candidate_sha"], 40):
        raise ComfyAdapterError("SCORE_CANDIDATE_SHA_INVALID")
    if not _is_hex(document["projection_sha256"], 64):
        raise ComfyAdapterError("SCORE_PROJECTION_SHA_INVALID")
    if not _is_hex(document["source_sha256"], 64):
        raise ComfyAdapterError("SCORE_SOURCE_SHA_INVALID")
    if not _is_hex(document["raw_sha256"], 64):
        raise ComfyAdapterError("SCORE_RAW_SHA_INVALID")
    raw_bytes = document.get("raw_bytes")
    if not _is_int(raw_bytes) or raw_bytes < 0:
        raise ComfyAdapterError("SCORE_RAW_BYTES_INVALID")
    dimensions = document.get("dimensions")
    if not isinstance(dimensions, dict) or set(dimensions) != set(FROZEN_DIMENSIONS):
        raise ComfyAdapterError("SCORE_DIMENSION_SET_INVALID")
    for name, value in dimensions.items():
        if not _is_int(value):
            raise ComfyAdapterError("SCORE_DIMENSION_NOT_INTEGER:" + name)
        if value < DIMENSION_MIN or value > DIMENSION_MAX:
            raise ComfyAdapterError("SCORE_DIMENSION_OUT_OF_RANGE:" + name)
    critical = document.get("critical_hallucinations")
    if not _is_int(critical):
        raise ComfyAdapterError("SCORE_CRITICAL_HALLUCINATIONS_NOT_INTEGER")
    if critical < 0:
        raise ComfyAdapterError("SCORE_CRITICAL_HALLUCINATIONS_NEGATIVE")
    basis = document.get("basis")
    if not isinstance(basis, str) or not basis.strip():
        raise ComfyAdapterError("SCORE_BASIS_MISSING")
    return document


def check_independence_consistency(independence: Any, *,
                                   implementer_identity: str | None = None,
                                   run_id: str | None = None) -> dict:
    """Check the consistency of the supplied independence claims.

    This is a consistency check over claims that were handed in, and nothing
    more.  A reviewer name in a score receipt is a string and never proves
    that the review was independent; this module cannot open the isolation
    receipt, cannot observe the reviewer session and cannot tell an honest
    reviewer from a claimed one.  Only an external gate that inspects the
    actual isolation receipt and the actual score evidence can establish
    independence, and this module never claims it.
    """
    if not isinstance(independence, dict):
        raise ComfyAdapterError("INDEPENDENCE_EVIDENCE_MISSING")
    if independence.get("kind") != INDEPENDENCE_KIND:
        raise ComfyAdapterError("INDEPENDENCE_KIND_INVALID")
    if run_id is not None and independence.get("run_id") != run_id:
        raise ComfyAdapterError("INDEPENDENCE_RUN_MISMATCH")
    receipt = independence.get("isolation_receipt_sha256")
    if not _is_hex(receipt, 64):
        raise ComfyAdapterError("INDEPENDENCE_RECEIPT_INVALID")
    pairs = independence.get("reviewer_session_pairs")
    if not isinstance(pairs, list) or not pairs:
        raise ComfyAdapterError("INDEPENDENCE_PAIRS_MISSING")
    known: set[tuple[str, str]] = set()
    for pair in pairs:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            raise ComfyAdapterError("INDEPENDENCE_PAIR_INVALID")
        reviewer, session = pair
        if not isinstance(reviewer, str) or not reviewer.strip():
            raise ComfyAdapterError("INDEPENDENCE_PAIR_INVALID")
        if not isinstance(session, str) or not session.strip():
            raise ComfyAdapterError("INDEPENDENCE_PAIR_INVALID")
        if implementer_identity and reviewer == implementer_identity:
            raise ComfyAdapterError("INDEPENDENCE_IMPLEMENTER_IS_REVIEWER")
        known.add((reviewer, session))
    return {
        "kind": INDEPENDENCE_KIND,
        "run_id": independence.get("run_id"),
        "isolation_receipt_sha256": receipt,
        "reviewer_session_pairs": [list(pair) for pair in sorted(known)],
        "implementer_identity": implementer_identity,
        "authenticated_by_this_module": False,
        "external_gate_must_inspect_evidence": True,
        "note": ("this module checked the consistency of the supplied claims "
                 "only; it did not and cannot authenticate the reviewer or "
                 "the session"),
    }


def recompute_scores(execution_receipt: Any, score_receipts: Any, *,
                     projection_raw: bytes, projection_sha256: str,
                     independence: Any = None,
                     implementer_identity: str | None = None) -> dict:
    """Recompute the quality verdict of the fixed sixteen rows.

    This entry point is pure validation and aggregation.  It never executes a
    model, never matches keywords and never invents a semantic judgement.
    The result belongs to the bound run only; it is never a Stage verdict.

    The aggregation is bound to the exact bytes of the sanitized frozen
    projection: the sixteen row identifiers, the ten image and six video
    media kinds and the source digests and byte counts of every row are
    verified against that projection.  No aggregate is ever produced over an
    arbitrary set of sixteen rows.
    """
    if not isinstance(execution_receipt, dict) \
            or execution_receipt.get("kind") != EXECUTION_RECEIPT_KIND:
        raise ComfyAdapterError("SCORE_EXECUTION_RECEIPT_INVALID")
    denominator = execution_receipt.get("fixed_denominator")
    if denominator != {"images": FIXED_IMAGES, "videos": FIXED_VIDEOS, "total": FIXED_TOTAL}:
        raise ComfyAdapterError("SCORE_DENOMINATOR_INVALID")
    rows = execution_receipt.get("rows")
    if not isinstance(rows, list) or len(rows) != FIXED_TOTAL:
        raise ComfyAdapterError("SCORE_ROW_COUNT_INVALID")
    run_id = execution_receipt.get("run_id")
    candidate_sha = execution_receipt.get("candidate_sha")
    receipt_projection_sha256 = execution_receipt.get("projection_sha256")
    if not isinstance(run_id, str) or not run_id.strip():
        raise ComfyAdapterError("SCORE_RUN_ID_INVALID")
    if not _is_hex(candidate_sha, 40):
        raise ComfyAdapterError("SCORE_CANDIDATE_SHA_INVALID")
    if not _is_hex(receipt_projection_sha256, 64):
        raise ComfyAdapterError("SCORE_PROJECTION_SHA_INVALID")

    projection = validate_projection(projection_raw, expected_sha256=projection_sha256)
    projection_rows = projection["rows"]
    projection_sha256 = projection["sha256"]
    if receipt_projection_sha256 != projection_sha256:
        raise ComfyAdapterError("SCORE_EXECUTION_PROJECTION_MISMATCH")

    by_asset: dict[str, dict] = {}
    bound_by_asset: dict[str, dict] = {}
    for index, row in enumerate(rows):
        bound = projection_rows[index]
        asset_id = row.get("asset_id")
        if not isinstance(asset_id, str) or not asset_id:
            raise ComfyAdapterError("SCORE_ROW_ASSET_ID_INVALID")
        if asset_id in by_asset:
            raise ComfyAdapterError("SCORE_DUPLICATE_ROW:" + asset_id)
        if asset_id != bound["asset_id"]:
            raise ComfyAdapterError("SCORE_ROW_ASSET_MISMATCH:" + str(asset_id))
        if row.get("media_kind") != bound["media_kind"]:
            raise ComfyAdapterError("SCORE_ROW_KIND_MISMATCH:" + bound["asset_id"])
        if row.get("source_sha256") != bound["source_sha256"]:
            raise ComfyAdapterError("SCORE_ROW_SOURCE_MISMATCH:" + bound["asset_id"])
        if row.get("source_bytes") != bound["source_bytes"]:
            raise ComfyAdapterError("SCORE_ROW_SOURCE_BYTES_MISMATCH:" + bound["asset_id"])
        by_asset[asset_id] = row
        bound_by_asset[asset_id] = bound

    if isinstance(score_receipts, dict):
        score_receipts = score_receipts.get("scores")
    if not isinstance(score_receipts, list):
        raise ComfyAdapterError("SCORE_RECEIPTS_INVALID")
    evidence = check_independence_consistency(independence,
                                               implementer_identity=implementer_identity,
                                               run_id=run_id)
    known_pairs = {tuple(pair) for pair in evidence["reviewer_session_pairs"]}

    scores: dict[str, dict] = {}
    for document in score_receipts:
        score = validate_score_receipt(document)
        asset_id = score["asset_id"]
        if asset_id not in by_asset:
            raise ComfyAdapterError("SCORE_FOREIGN_ROW:" + asset_id)
        if asset_id in scores:
            raise ComfyAdapterError("SCORE_DUPLICATE:" + asset_id)
        if score["run_id"] != run_id:
            raise ComfyAdapterError("SCORE_RUN_MISMATCH:" + asset_id)
        if score["candidate_sha"] != candidate_sha:
            raise ComfyAdapterError("SCORE_CANDIDATE_MISMATCH:" + asset_id)
        if score["projection_sha256"] != projection_sha256:
            raise ComfyAdapterError("SCORE_PROJECTION_MISMATCH:" + asset_id)
        row = by_asset[asset_id]
        bound = bound_by_asset[asset_id]
        if score["source_sha256"] != bound["source_sha256"]:
            raise ComfyAdapterError("SCORE_SOURCE_MISMATCH:" + asset_id)
        if (score["reviewer_id"], score["session_id"]) not in known_pairs:
            raise ComfyAdapterError("SCORE_REVIEWER_SESSION_PAIR_UNKNOWN:" + asset_id)
        scores[asset_id] = score

    computed: list[dict] = []
    for row in rows:
        asset_id = row["asset_id"]
        media_kind = row.get("media_kind")
        entry = {
            "asset_id": asset_id,
            "media_kind": media_kind,
            "execution_status": row.get("execution_status"),
            "quality_status": "FAIL",
            "usable": False,
            "resolved": False,
            "reason": None,
            "total": None,
            "critical_hallucinations": None,
            "dimensions": None,
            "reviewer_id": None,
            "session_id": None,
            "raw_sha256": row.get("raw_sha256"),
            "raw_bytes": row.get("raw_bytes"),
            "cleanup_proven": row.get("cleanup_proven") is True,
        }
        score = scores.get(asset_id)
        raw_preserved = row.get("raw_preserved") is True
        cleanup_proven = row.get("cleanup_proven") is True
        evidence_complete = raw_preserved and cleanup_proven
        if score is None:
            entry["reason"] = "MISSING_SCORE"
            computed.append(entry)
            continue
        if not raw_preserved or not row.get("raw_sha256"):
            raise ComfyAdapterError("SCORE_RAW_NOT_PRESERVED:" + asset_id)
        if score["raw_sha256"] != row.get("raw_sha256"):
            raise ComfyAdapterError("SCORE_RAW_HASH_MISMATCH:" + asset_id)
        if score["raw_bytes"] != row.get("raw_bytes"):
            raise ComfyAdapterError("SCORE_RAW_LENGTH_MISMATCH:" + asset_id)
        total = sum(score["dimensions"][name] for name in FROZEN_DIMENSIONS)
        critical = score["critical_hallucinations"]
        entry["total"] = total
        entry["critical_hallucinations"] = critical
        entry["dimensions"] = dict(score["dimensions"])
        entry["reviewer_id"] = score["reviewer_id"]
        entry["session_id"] = score["session_id"]
        if row.get("execution_status") == "PASS":
            if not evidence_complete:
                # A passed execution whose storage or cleanup evidence is
                # unknown can never become usable.
                entry["reason"] = "EVIDENCE_UNKNOWN"
            else:
                entry["resolved"] = True
                if total >= PER_SAMPLE_TOTAL_MIN and critical <= CRITICAL_HALLUCINATIONS_MAX:
                    entry["quality_status"] = "PASS"
                    entry["usable"] = True
                    entry["reason"] = "USABLE"
                else:
                    entry["reason"] = ("CRITICAL_HALLUCINATION"
                                       if critical > CRITICAL_HALLUCINATIONS_MAX
                                       else "TOTAL_BELOW_THRESHOLD")
        else:
            # An execution failure stays a quality FAIL inside the fixed
            # denominator.  It is never erased and never rescued by a score.
            entry["quality_status"] = "FAIL"
            entry["usable"] = False
            if evidence_complete:
                entry["resolved"] = True
                entry["reason"] = "KNOWN_EXECUTION_FAILURE_RESOLVED_NOT_USABLE"
            else:
                entry["reason"] = "EVIDENCE_UNKNOWN"
        computed.append(entry)

    images_usable = sum(1 for entry in computed
                         if entry["media_kind"] == "image" and entry["usable"])
    videos_usable = sum(1 for entry in computed
                         if entry["media_kind"] == "video" and entry["usable"])
    resolved_critical = [entry["critical_hallucinations"] for entry in computed
                         if entry["critical_hallucinations"] is not None]
    total_critical = sum(resolved_critical)
    critical_known = len(resolved_critical) == FIXED_TOTAL
    unresolved = [entry["asset_id"] for entry in computed if not entry["resolved"]]
    thresholds_met = (images_usable >= IMAGE_USABLE_MIN and videos_usable >= VIDEO_USABLE_MIN
                      and total_critical <= CRITICAL_HALLUCINATIONS_MAX)
    all_rows_resolved = not unresolved
    aggregate_pass = bool(thresholds_met and all_rows_resolved and critical_known)
    if aggregate_pass:
        decision = "QUALITY_THRESHOLDS_MET_FOR_THIS_BOUND_RUN"
    elif not all_rows_resolved:
        decision = "QUALITY_INCOMPLETE_UNRESOLVED_ROWS"
    else:
        decision = "QUALITY_THRESHOLDS_NOT_MET"

    return {
        "kind": SCORE_RESULT_KIND,
        "phase": PHASE_KIND,
        "candidate_id": CANDIDATE_ID,
        "run_id": run_id,
        "candidate_sha": candidate_sha,
        "projection_sha256": projection_sha256,
        "fixed_denominator": {"images": FIXED_IMAGES, "videos": FIXED_VIDEOS, "total": FIXED_TOTAL},
        "rows": computed,
        "thresholds": {
            "images_usable": images_usable,
            "images_required": IMAGE_USABLE_MIN,
            "videos_usable": videos_usable,
            "videos_required": VIDEO_USABLE_MIN,
            "total_critical_hallucinations": total_critical,
            "critical_hallucinations_max": CRITICAL_HALLUCINATIONS_MAX,
            "critical_hallucinations_known": critical_known,
            "per_sample_total_min": PER_SAMPLE_TOTAL_MIN,
            "dimension_max": DIMENSION_MAX,
            "scored_rows": len(resolved_critical),
        },
        "thresholds_met": thresholds_met,
        "all_rows_resolved": all_rows_resolved,
        "unresolved_rows": unresolved,
        "aggregate_pass": aggregate_pass,
        "decision": decision,
        "independence": evidence,
        "independence_authentication": (
            "NOT_VERIFIED_BY_THIS_MODULE; an external gate must inspect the "
            "actual isolation receipt and the actual score evidence before "
            "any independence claim is accepted"),
        "scoring_policy": {
            "execution_failure_is_usable": False,
            "all_rows_evidence_resolved_required": True,
            "semantics_are_external": True,
            "unscored_run_cannot_aggregate_pass": True,
            "rows_are_bound_to_the_frozen_projection": True,
            "raw_bytes_matching_is_required": True,
            "independence_authentication_is_external": True,
        },
        "scope": "this bound S3-Q16 run only; no Stage, S3 or V0 verdict",
        "stage_pass_claim": False,
    }
