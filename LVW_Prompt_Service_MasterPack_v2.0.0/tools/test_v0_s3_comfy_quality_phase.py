"""Offline acceptance tests for the S3-Q16 Comfy route adapter.

Every test in this file is SYNTHETIC.  No service is started, no socket is
opened, no model is called, no media of the real quality set is decoded and
no Q16 sample is executed.  The synthetic fixtures are never represented as
the real S3-Q16 run.

The adapter is driven through an in-process LVW public API boundary that
speaks the production envelope shape, so the adapter observes exactly the
fields the production service publishes (``phase``, ``execution_state``,
``submission_state``, ``media_sha256``, ``profile_id``, ``model``,
``workflow_sha256``, ``prompt_id``, ``raw``, ``workflow_reports.source`` and
``cleanup_state``).

The subprocess and network guards below are installed *before* any project
module is imported, so no plugin or import can open a socket or start a host
process either.
"""

import hashlib
import json
import re
import sys
from pathlib import Path


# --------------------------------------------------------------------------
# offline guard, installed before pytest and before any project import
# --------------------------------------------------------------------------
class OfflineGuardError(RuntimeError):
    """Raised when a test tries to leave the offline boundary."""


def _blocked_network(*args, **kwargs):
    raise OfflineGuardError("network access is blocked in the offline adapter tests")


def _blocked_subprocess(*args, **kwargs):
    raise OfflineGuardError("host subprocess execution is blocked in the offline adapter tests")


def _install_offline_guard():
    import socket
    import subprocess

    socket.socket.connect = _blocked_network
    socket.socket.connect_ex = _blocked_network
    socket.socket.bind = _blocked_network
    socket.create_connection = _blocked_network
    socket.getaddrinfo = _blocked_network
    subprocess.Popen = _blocked_subprocess
    import os

    os.system = _blocked_subprocess
    os.popen = _blocked_subprocess


_install_offline_guard()

import pytest  # noqa: E402  (imported only after the offline guard is active)

PACK_ROOT = Path(__file__).resolve().parents[1]
if str(PACK_ROOT) not in sys.path:
    sys.path.insert(0, str(PACK_ROOT))

from tools import v0_s3_comfy_quality_phase as adapter  # noqa: E402


# The synthetic marker is registered in process: this package may not gain an
# extra ini file for the frozen packet, and an unregistered mark would only
# produce a warning.
try:  # pragma: no cover - a defensive guard around a pytest internal
    pytest.mark._markers.add("synthetic")
except Exception:  # pragma: no cover
    pass

pytestmark = pytest.mark.synthetic


# --------------------------------------------------------------------------
# constants of the synthetic fixtures
# --------------------------------------------------------------------------
CANDIDATE_SHA = "a" * 40
AUTHORIZATION_SHA = "b" * 64
RUN_ID = "synthetic-s3-q16-comfy-run"
REVIEWER_ID = "independent-reviewer-01"
REVIEWER_SESSION = "independent-session-01"
ISOLATION_SHA = "c" * 64
LOOPBACK_BASE = "http://127.0.0.1:18765"
# The exact digests of the two fixed graph assets of the frozen profile.
IMAGE_WORKFLOW_SHA = "2a331e63bfa92911af93994053bd297e2aa422c74d24599f80066885ce0ac1d1"
VIDEO_WORKFLOW_SHA = "52397cdc6061d8098ccb1bb22b366f7849391b05848cf2e953c6e3128ade0b21"
# The registered digest of the sanitized execution projection.
FROZEN_PROJECTION_SHA = "47e9f14efa66bc4df851bf1a738763b48c1728eed84b76c56a7848d1b01f00c3"
FORBIDDEN_MARKERS = ("quality-set", "prelabels", "preparation-05")


# --------------------------------------------------------------------------
# the file access oracle
# --------------------------------------------------------------------------
_suspicious_opens: list[str] = []
_audit_enabled = [False]


def _audit(event, args):
    if event != "open" or not _audit_enabled[0]:
        return
    try:
        path = str(args[0])
    except Exception:  # pragma: no cover - defensive
        return
    if any(marker in path for marker in FORBIDDEN_MARKERS):
        _suspicious_opens.append(path)


sys.addaudithook(_audit)


# --------------------------------------------------------------------------
# the synthetic projection
# --------------------------------------------------------------------------
def build_synthetic_projection(tmp_path):
    """Build a synthetic projection with the shape of the frozen sixteen rows."""
    root = tmp_path / "input"
    root.mkdir(parents=True, exist_ok=True)
    samples = []
    for index in range(adapter.FIXED_TOTAL):
        kind = "image" if index < adapter.FIXED_IMAGES else "video"
        name = "s3q-syn-%02d.%s" % (index, "jpg" if kind == "image" else "mp4")
        data = (("synthetic-source-%02d" % index).encode("utf-8")) * 4
        (root / name).write_bytes(data)
        samples.append({
            "asset_id": "S%02d" % index,
            "media_kind": kind,
            "source_sha256": hashlib.sha256(data).hexdigest(),
            "source_bytes": len(data),
            "input_reference": name,
        })
    document = {
        "schema_version": adapter.PROJECTION_SCHEMA_VERSION,
        "spec_version": "SYNTHETIC-1",
        "fixed_denominator": {"images": adapter.FIXED_IMAGES,
                              "videos": adapter.FIXED_VIDEOS,
                              "total": adapter.FIXED_TOTAL},
        "samples": samples,
    }
    raw = json.dumps(document, ensure_ascii=False, sort_keys=True, indent=2).encode("utf-8")
    path = tmp_path / "quality-execution-inputs.synthetic.json"
    path.write_bytes(raw)
    return path, hashlib.sha256(raw).hexdigest(), root, document


def binding():
    return adapter.RouteBinding(
        profile_id=adapter.PROFILE_ID,
        model_file_name=adapter.MODEL_FILE_NAME,
        model_sha256="d" * 64,
        workflow_sha256_image=IMAGE_WORKFLOW_SHA,
        workflow_sha256_video=VIDEO_WORKFLOW_SHA,
    )


# --------------------------------------------------------------------------
# the in-process LVW public API boundary
# --------------------------------------------------------------------------
def _envelope(data):
    return json.dumps({"data": data, "request_id": "synthetic-request",
                       "schema_version": "lvw.api/1"}).encode("utf-8")


def _error_envelope(code, status):
    return json.dumps({"error": {"code": code, "message": code, "retryable": False,
                                 "details": {}},
                       "request_id": "synthetic-request",
                       "schema_version": "lvw.api/1"}).encode("utf-8"), status


def _extract_multipart_file(body, boundary):
    marker = ("--" + boundary).encode("ascii")
    parts = body.split(marker)
    if len(parts) < 2:
        raise AssertionError("the multipart body has no file part")
    head, _, payload = parts[1].partition(b"\r\n\r\n")
    if payload.endswith(b"\r\n"):
        payload = payload[:-2]
    return head, payload


def _raw_for(kind, prompt_id):
    if kind == "image":
        return json.dumps({
            "observations": ["synthetic observation of %s" % prompt_id],
            "camera": "synthetic camera note",
            "positive_prompt": "synthetic positive prompt",
            "negative_prompt": "synthetic negative prompt",
            "uncertainties": [],
        }, ensure_ascii=False)
    return json.dumps({
        "shots": [{
            "index": 0,
            "description": "synthetic shot description",
            "video_prompt": "synthetic video prompt",
            "start": 0.0,
            "end": 1.0,
        }]
    }, ensure_ascii=False)


def _reports_for(kind, prompt_id):
    if kind != "video":
        return None
    return {
        "video_md": "synthetic video report",
        "prompts": "synthetic prompt report",
        "summary": "synthetic summary",
        "source": {"prompt_id": prompt_id, "output_nodes": {"video_md": "5"}},
    }


class FakeLvwApp:
    """An in-process LVW public API boundary (synthetic).

    The object is the transport of the adapter: it answers the three public
    calls of the route with the production envelope shape.  No socket is ever
    opened and no service is ever started.
    """

    def __init__(self, route_binding, *, outcomes=None, default="success"):
        self.binding = route_binding
        self.outcomes = dict(outcomes or {})
        self.default = default
        self.requests = []
        self.submissions = []
        self.charges = []
        self.previews = {}
        self.media = {}
        self.media_kind_override = None
        self._counter = 0
        self._poll_counts = {}
        self._first_prompt_id = None

    # -- transport -------------------------------------------------------
    def request(self, method, url, *, headers, body):
        path = url.split("://", 1)[-1].split("/", 1)[-1]
        path = "/" + path
        self.requests.append({"method": method, "path": path,
                              "headers": dict(headers), "body": body})
        if method == "POST" and path == adapter.MEDIA_PATH:
            return self._upload(headers, body)
        if method == "POST" and path == adapter.PREVIEWS_PATH:
            return self._submit(headers, body)
        if method == "GET" and path.startswith(adapter.PREVIEWS_PATH + "/"):
            return self._get(path[len(adapter.PREVIEWS_PATH) + 1:])
        return _error_envelope("NOT_FOUND", 404)

    # -- the three public calls ------------------------------------------
    def _upload(self, headers, body):
        content_type = headers.get("Content-Type", "")
        if "boundary=" not in content_type:
            return _error_envelope("MEDIA_INVALID", 422)
        boundary = content_type.split("boundary=", 1)[1]
        head, payload = _extract_multipart_file(body, boundary)
        match = re.search(r'filename="([^"]*)"', head.decode("utf-8", "replace"))
        filename = match.group(1) if match else "source"
        self._counter += 1
        media_id = "med_%04d" % self._counter
        kind = "video" if filename.lower().endswith((".mp4", ".mov")) else "image"
        if self.media_kind_override is not None:
            kind = self.media_kind_override
        ref = {
            "id": media_id,
            "sha256": hashlib.sha256(payload).hexdigest(),
            "kind": kind,
            "display_name": filename,
            "bytes": len(payload),
            "width": 1024,
            "height": 1024,
            "duration_seconds": None,
            "source_root_id": None,
            "relative_path": None,
            "availability": "available",
            "frames": [],
        }
        self.media[media_id] = ref
        return 201, _envelope(ref)

    def _submit(self, headers, body):
        sample_id = headers.get(adapter.CAMPAIGN_SAMPLE_HEADER)
        if not sample_id:
            return _error_envelope("CAMPAIGN_SAMPLE_REQUIRED", 422)
        try:
            request = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return _error_envelope("INVALID_REQUEST", 422)
        media_id = request.get("media_id")
        profile_id = request.get("profile_id")
        ref = self.media.get(media_id)
        if ref is None:
            return _error_envelope("MEDIA_INVALID", 404)
        self._counter += 1
        preview_id = "prv_%04d" % self._counter
        prompt_id = "prompt-%04d" % self._counter
        if self._first_prompt_id is None:
            self._first_prompt_id = prompt_id
        outcome = self.outcomes.get(sample_id, self.default)
        if outcome == "duplicate_prompt":
            prompt_id = self._first_prompt_id
        dto = {
            "id": preview_id,
            "media_id": media_id,
            "media_sha256": ref["sha256"],
            "input_copy_sha256": None,
            "profile_id": profile_id,
            "model": self.binding.model_file_name,
            "workflow": ref["kind"],
            "workflow_sha256": self.binding.workflow_sha256(ref["kind"]),
            "phase": "queued",
            "execution_state": "not_started",
            "submission_state": "identified",
            "prompt_id": prompt_id,
            "shots": [],
            "raw": None,
            "warnings": [],
            "error": None,
            "cleanup_state": "not_started",
            "output_state": "not_applicable",
            "keyframes": [],
            "workflow_reports": None,
            "created_at": 0.0,
            "updated_at": 0.0,
        }
        if outcome == "identity_profile":
            dto["profile_id"] = "other-profile-v0"
        elif outcome == "identity_model":
            dto["model"] = "other-model.safetensors"
        elif outcome == "identity_workflow_hash":
            dto["workflow_sha256"] = "0" * 64
        elif outcome == "identity_workflow_kind":
            dto["workflow"] = "video" if ref["kind"] == "image" else "image"
        elif outcome == "media_linkage":
            dto["media_sha256"] = "e" * 64
        self.previews[preview_id] = dto
        self.submissions.append(sample_id)
        self.charges.append({"sample_id": sample_id, "preview_id": preview_id,
                             "prompt_id": prompt_id, "outcome": outcome})
        return 202, _envelope(dto)

    def _get(self, preview_id):
        dto = self.previews.get(preview_id)
        if dto is None:
            return _error_envelope("PREVIEW_NOT_FOUND", 404)
        self._poll_counts[preview_id] = self._poll_counts.get(preview_id, 0) + 1
        index = self._poll_counts[preview_id]
        outcome = self._outcome_of(preview_id)
        return 200, _envelope(self._advance(dto, outcome, index))

    def _outcome_of(self, preview_id):
        for entry in self.charges:
            if entry["preview_id"] == preview_id:
                return entry["outcome"]
        return self.default

    def _advance(self, dto, outcome, index):
        kind = dto["workflow"]
        prompt_id = dto["prompt_id"]
        base = dict(dto)
        if outcome == "timeout":
            base.update({"phase": "running", "execution_state": "running",
                         "cleanup_state": "pending"})
            return base
        if outcome == "late":
            if index <= 3:
                base.update({"phase": "running", "execution_state": "running",
                             "cleanup_state": "pending"})
                return base
            return self._advance(base, "success", index)
        if outcome == "success":
            base.update({"phase": "succeeded", "execution_state": "terminal",
                         "submission_state": "identified", "cleanup_state": "released",
                         "raw": _raw_for(kind, prompt_id),
                         "workflow_reports": _reports_for(kind, prompt_id),
                         "keyframes": [{"sha256": "f" * 64}] if kind == "video" else []})
            return base
        if outcome == "duplicate_prompt":
            # The very same prompt id is reported for a second sample.
            return self._advance(base, "success", index)
        if outcome == "malformed_raw":
            base.update({"phase": "succeeded", "execution_state": "terminal",
                         "cleanup_state": "released",
                         "raw": "this answer is not the fixed answer"})
            return base
        if outcome == "missing_raw":
            base.update({"phase": "succeeded", "execution_state": "terminal",
                         "cleanup_state": "released", "raw": None})
            return base
        if outcome == "cleanup_uncertain":
            base.update({"phase": "succeeded", "execution_state": "terminal",
                         "cleanup_state": "pending",
                         "raw": _raw_for(kind, prompt_id),
                         "workflow_reports": _reports_for(kind, prompt_id)})
            return base
        if outcome == "refused":
            base.update({"phase": "failed", "execution_state": "terminal",
                         "cleanup_state": "released",
                         "error": {"code": "ENGINE_EXECUTION_FAILED", "message": "refused",
                                   "retryable": False, "details": {}}})
            return base
        if outcome == "unknown":
            base.update({"phase": "failed", "execution_state": "unknown",
                         "cleanup_state": "unknown",
                         "error": {"code": "SUBMISSION_UNKNOWN", "message": "unknown",
                                   "retryable": False, "details": {}}})
            return base
        if outcome == "cancelled":
            base.update({"phase": "cancelled", "execution_state": "not_started",
                         "cleanup_state": "released"})
            return base
        if outcome == "prompt_linkage":
            base.update({"phase": "succeeded", "execution_state": "terminal",
                         "cleanup_state": "released",
                         "raw": _raw_for(kind, prompt_id),
                         "workflow_reports": {"video_md": "x", "prompts": "y", "summary": "z",
                                              "source": {"prompt_id": "another-prompt"}}})
            return base
        raise AssertionError("unknown synthetic outcome: %s" % outcome)


class FakeClock:
    """A deterministic clock for the bounded wait of the adapter."""

    def __init__(self):
        self.now = 0.0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds if seconds > 0 else 0.001


def build_phase(tmp_path, *, app=None, outcomes=None, default="success", max_actions=None,
                deadline_seconds=30.0):
    path, projection_sha, root, document = build_synthetic_projection(tmp_path)
    app = app if app is not None else FakeLvwApp(binding(), outcomes=outcomes,
                                                 default=default)
    clock = FakeClock()
    phase = adapter.ComfyQualityPhase(
        run_id=RUN_ID,
        candidate_sha=CANDIDATE_SHA,
        authorization_sha256=AUTHORIZATION_SHA,
        projection_path=path,
        projection_sha256=projection_sha,
        binding=binding(),
        api=adapter.LvwPublicApi(LOOPBACK_BASE, transport=app),
        input_root=root,
        max_actions=adapter.MAX_ACTIONS if max_actions is None else max_actions,
        poll_interval_seconds=0.5,
        deadline_seconds=deadline_seconds,
        sleep=clock.sleep,
        monotonic=clock.monotonic,
        synthetic=True,
    )
    return phase, app, root, document


def score_for(row, *, dimensions=None, critical=0, raw_sha256=None, raw_bytes=None,
              asset_id=None, reviewer_id=REVIEWER_ID, session_id=REVIEWER_SESSION):
    """Build one independent score receipt for one executed row."""
    values = dimensions or {name: adapter.DIMENSION_MAX for name in adapter.FROZEN_DIMENSIONS}
    return {
        "kind": adapter.SCORE_RECEIPT_KIND,
        "run_id": RUN_ID,
        "candidate_sha": CANDIDATE_SHA,
        "projection_sha256": None,  # filled by the caller from the receipt
        "asset_id": asset_id or row["asset_id"],
        "source_sha256": row["source_sha256"],
        "raw_sha256": raw_sha256 if raw_sha256 is not None else row["raw_sha256"],
        "raw_bytes": raw_bytes if raw_bytes is not None else row["raw_bytes"],
        "reviewer_id": reviewer_id,
        "session_id": session_id,
        "dimensions": dict(values),
        "critical_hallucinations": critical,
        "basis": "synthetic independent review basis",
    }


def independence():
    return {
        "kind": adapter.INDEPENDENCE_KIND,
        "run_id": RUN_ID,
        "isolation_receipt_sha256": ISOLATION_SHA,
        "reviewer_session_pairs": [[REVIEWER_ID, REVIEWER_SESSION]],
    }


_MISSING = object()


def score_result(phase, receipt, scores, *, independence_evidence=_MISSING, **kwargs):
    """Aggregate with the exact projection bytes of this synthetic run bound."""
    if independence_evidence is _MISSING:
        independence_evidence = independence()
    return adapter.recompute_scores(
        receipt, scores,
        projection_raw=phase.projection_path.read_bytes(),
        projection_sha256=phase.projection_sha256,
        independence=independence_evidence,
        **kwargs)


def _image_answer():
    return json.dumps({
        "observations": ["synthetic observation"],
        "camera": "synthetic camera note",
        "positive_prompt": "synthetic positive prompt",
        "negative_prompt": "synthetic negative prompt",
        "uncertainties": [],
    }, ensure_ascii=False)


def _scores_for(receipt, **kwargs):
    scores = []
    for row in receipt["rows"]:
        score = score_for(row, **kwargs)
        score["projection_sha256"] = receipt["projection_sha256"]
        scores.append(score)
    return scores


# --------------------------------------------------------------------------
# the sanitized projection
# --------------------------------------------------------------------------
def test_the_frozen_sanitized_projection_is_accepted(tmp_path):
    raw = (PACK_ROOT / adapter.PROJECTION_PATH).read_bytes()
    projection = adapter.validate_projection(raw, expected_sha256=FROZEN_PROJECTION_SHA)
    rows = projection["rows"]
    assert len(rows) == adapter.FIXED_TOTAL
    assert sum(1 for row in rows if row["media_kind"] == "image") == adapter.FIXED_IMAGES
    assert sum(1 for row in rows if row["media_kind"] == "video") == adapter.FIXED_VIDEOS
    assert len({row["asset_id"] for row in rows}) == adapter.FIXED_TOTAL


def test_a_wrong_projection_hash_is_refused(tmp_path):
    raw = (PACK_ROOT / adapter.PROJECTION_PATH).read_bytes()
    with pytest.raises(adapter.ComfyAdapterError) as error:
        adapter.validate_projection(raw, expected_sha256="0" * 64)
    assert error.value.code == "PROJECTION_SHA_MISMATCH"


def test_a_duplicate_asset_id_is_refused(tmp_path):
    _, projection_sha, _, document = build_synthetic_projection(tmp_path)
    document["samples"][3]["asset_id"] = document["samples"][0]["asset_id"]
    raw = json.dumps(document, ensure_ascii=False, sort_keys=True, indent=2).encode("utf-8")
    with pytest.raises(adapter.ComfyAdapterError) as error:
        adapter.validate_projection(raw, expected_sha256=hashlib.sha256(raw).hexdigest())
    assert error.value.code.startswith("PROJECTION_DUPLICATE_ASSET_ID")


def test_a_short_denominator_is_refused(tmp_path):
    _, _, _, document = build_synthetic_projection(tmp_path)
    document["samples"] = document["samples"][:15]
    raw = json.dumps(document, ensure_ascii=False, sort_keys=True, indent=2).encode("utf-8")
    with pytest.raises(adapter.ComfyAdapterError) as error:
        adapter.validate_projection(raw, expected_sha256=hashlib.sha256(raw).hexdigest())
    assert error.value.code == "PROJECTION_ROW_COUNT_INVALID"


# --------------------------------------------------------------------------
# the endpoint boundary
# --------------------------------------------------------------------------
def test_a_non_loopback_endpoint_is_refused_without_a_request(tmp_path):
    with pytest.raises(adapter.ComfyAdapterError) as error:
        adapter.LvwPublicApi("http://10.0.0.5:8000", transport=FakeLvwApp(binding()))
    assert error.value.code == "API_BASE_NOT_LOOPBACK"


def test_no_comfy_url_is_ever_accepted_and_only_the_loopback_is_called(tmp_path):
    import inspect

    api_parameters = inspect.signature(adapter.LvwPublicApi.__init__).parameters
    phase_parameters = inspect.signature(adapter.ComfyQualityPhase.__init__).parameters
    assert not any("comfy" in name.lower() for name in api_parameters)
    assert not any("comfy" in name.lower() for name in phase_parameters)
    phase, _, _, _ = build_phase(tmp_path)
    receipt = phase.run()
    assert all(entry["url"].startswith(LOOPBACK_BASE) for entry in phase.api.requests)
    assert "comfy_endpoint" not in receipt
    assert receipt["lvw_api_base_url"] == LOOPBACK_BASE


# --------------------------------------------------------------------------
# one complete image and one complete video request path
# --------------------------------------------------------------------------
def test_the_image_row_runs_the_complete_public_path(tmp_path):
    phase, app, _, _ = build_phase(tmp_path)
    receipt = phase.run()
    row = receipt["rows"][0]
    assert row["execution_status"] == "PASS", row["reason"]
    assert row["media_kind"] == "image"
    assert row["media_id"].startswith("med_")
    assert row["preview_id"].startswith("prv_")
    assert row["prompt_id"]
    assert row["raw_preserved"] is True
    assert row["raw_sha256"] == hashlib.sha256(row["raw"].encode("utf-8")).hexdigest()
    assert row["cleanup_proven"] is True
    paths = [(entry["method"], entry["path"]) for entry in app.requests]
    assert ("POST", adapter.MEDIA_PATH) in paths
    assert ("POST", adapter.PREVIEWS_PATH) in paths
    assert ("GET", adapter.PREVIEWS_PATH + "/" + row["preview_id"]) in paths


def test_the_video_row_runs_the_complete_public_path(tmp_path):
    phase, app, _, _ = build_phase(tmp_path)
    receipt = phase.run()
    row = receipt["rows"][adapter.FIXED_IMAGES]
    assert row["execution_status"] == "PASS", row["reason"]
    assert row["media_kind"] == "video"
    assert row["workflow_report_source_prompt_id"] == row["prompt_id"]
    assert row["keyframes"] == 1
    assert row["raw_preserved"] is True


def test_the_run_keeps_the_sixteen_rows_in_the_frozen_order(tmp_path):
    phase, _, _, document = build_phase(tmp_path)
    receipt = phase.run()
    rows = receipt["rows"]
    assert len(rows) == adapter.FIXED_TOTAL
    assert [row["asset_id"] for row in rows] == [row["asset_id"] for row in document["samples"]]
    assert receipt["fixed_denominator"] == {"images": adapter.FIXED_IMAGES,
                                            "videos": adapter.FIXED_VIDEOS,
                                            "total": adapter.FIXED_TOTAL}
    assert receipt["execution_counts"]["PASS"] == adapter.FIXED_TOTAL
    assert receipt["stage_pass_claim"] is False
    assert receipt["product_execution_authorized"] is False
    assert receipt["synthetic"] is True


# --------------------------------------------------------------------------
# the single debit boundary
# --------------------------------------------------------------------------
def test_one_charged_action_per_sample_and_no_second_debit(tmp_path):
    phase, app, _, _ = build_phase(tmp_path)
    receipt = phase.run()
    assert receipt["charged_actions"] == adapter.FIXED_TOTAL
    assert len(app.submissions) == adapter.FIXED_TOTAL
    assert len(set(app.submissions)) == adapter.FIXED_TOTAL
    charged = [entry for entry in app.requests
                if entry["method"] == "POST" and entry["path"] == adapter.PREVIEWS_PATH]
    assert len(charged) == adapter.FIXED_TOTAL
    for entry in charged:
        headers = entry["headers"]
        assert list(headers).count(adapter.CAMPAIGN_SAMPLE_HEADER) == 1
    # The upload and the read of the state never carry the campaign header:
    # only the submission is the one charged boundary.
    for entry in app.requests:
        if entry["method"] == "POST" and entry["path"] == adapter.MEDIA_PATH:
            assert adapter.CAMPAIGN_SAMPLE_HEADER not in entry["headers"]
        if entry["method"] == "GET":
            assert adapter.CAMPAIGN_SAMPLE_HEADER not in entry["headers"]
    assert sum(1 for row in receipt["rows"] if row["charged_action"]) == adapter.FIXED_TOTAL


def test_a_failed_sample_is_never_submitted_twice(tmp_path):
    phase, app, _, _ = build_phase(tmp_path, outcomes={"S00": "refused"})
    receipt = phase.run()
    assert receipt["rows"][0]["execution_status"] == "FAIL"
    assert app.submissions.count("S00") == 1
    assert receipt["charged_actions"] == adapter.FIXED_TOTAL


# --------------------------------------------------------------------------
# the negative oracles of the execution
# --------------------------------------------------------------------------
def test_a_source_hash_mismatch_is_refused_without_a_submission(tmp_path):
    phase, app, root, _ = build_phase(tmp_path)
    target = root / "s3q-syn-00.jpg"
    original = target.read_bytes()
    target.write_bytes(b"X" * len(original))
    receipt = phase.run()
    row = receipt["rows"][0]
    assert row["execution_status"] == "BLOCKED"
    assert row["reason"].startswith("SOURCE_HASH_MISMATCH")
    assert row["submitted"] is False
    assert "S00" not in app.submissions
    assert len(receipt["rows"]) == adapter.FIXED_TOTAL


def test_a_wrong_model_identity_is_refused(tmp_path):
    phase, _, _, _ = build_phase(tmp_path, outcomes={"S00": "identity_model"})
    receipt = phase.run()
    row = receipt["rows"][0]
    assert row["execution_status"] == "BLOCKED"
    assert row["reason"].startswith("IDENTITY_MODEL_MISMATCH")


def test_a_wrong_workflow_hash_is_refused(tmp_path):
    phase, _, _, _ = build_phase(tmp_path, outcomes={"S00": "identity_workflow_hash"})
    receipt = phase.run()
    row = receipt["rows"][0]
    assert row["execution_status"] == "BLOCKED"
    assert row["reason"].startswith("IDENTITY_WORKFLOW_HASH_MISMATCH")


def test_a_wrong_profile_identity_is_refused(tmp_path):
    phase, _, _, _ = build_phase(tmp_path, outcomes={"S00": "identity_profile"})
    receipt = phase.run()
    row = receipt["rows"][0]
    assert row["execution_status"] == "BLOCKED"
    assert row["reason"].startswith("IDENTITY_PROFILE_MISMATCH")


def test_a_wrong_source_linkage_is_refused(tmp_path):
    phase, _, _, _ = build_phase(tmp_path, outcomes={"S00": "media_linkage"})
    receipt = phase.run()
    row = receipt["rows"][0]
    assert row["execution_status"] == "BLOCKED"
    assert row["reason"].startswith("SOURCE_LINKAGE_MISMATCH")


def test_a_wrong_media_kind_is_refused(tmp_path):
    phase, app, _, _ = build_phase(tmp_path)
    app.media_kind_override = "video"
    receipt = phase.run()
    row = receipt["rows"][0]
    assert row["execution_status"] == "BLOCKED"
    assert row["reason"].startswith("MEDIA_KIND_MISMATCH")


def test_a_video_report_of_another_prompt_is_refused(tmp_path):
    phase, _, _, _ = build_phase(tmp_path, outcomes={"S10": "prompt_linkage"})
    receipt = phase.run()
    row = receipt["rows"][10]
    assert row["execution_status"] == "BLOCKED"
    assert row["reason"] == "PROMPT_LINKAGE_MISMATCH"


def test_a_duplicate_prompt_id_is_refused_for_both_rows(tmp_path):
    phase, _, _, _ = build_phase(tmp_path, outcomes={"S01": "duplicate_prompt"})
    receipt = phase.run()
    assert receipt["rows"][0]["execution_status"] == "BLOCKED"
    assert receipt["rows"][0]["reason"].startswith("DUPLICATE_PROMPT_ID")
    assert receipt["rows"][1]["execution_status"] == "BLOCKED"
    assert receipt["rows"][1]["reason"].startswith("DUPLICATE_PROMPT_ID")


def test_a_malformed_raw_is_never_a_pass(tmp_path):
    phase, _, _, _ = build_phase(tmp_path, outcomes={"S00": "malformed_raw"})
    receipt = phase.run()
    row = receipt["rows"][0]
    assert row["execution_status"] == "FAIL"
    assert row["reason"] == "RAW_MALFORMED"
    assert row["raw_preserved"] is True
    assert row["raw"]


def test_a_missing_raw_is_never_a_pass(tmp_path):
    phase, _, _, _ = build_phase(tmp_path, outcomes={"S00": "missing_raw"})
    receipt = phase.run()
    row = receipt["rows"][0]
    assert row["execution_status"] == "FAIL"
    assert row["reason"] == "RAW_MISSING"
    assert row["raw_preserved"] is False


def test_a_refusal_stays_inside_the_denominator(tmp_path):
    phase, _, _, _ = build_phase(tmp_path, outcomes={"S00": "refused"})
    receipt = phase.run()
    row = receipt["rows"][0]
    assert row["execution_status"] == "FAIL"
    assert row["reason"].startswith("EXECUTION_FAILED")
    assert len(receipt["rows"]) == adapter.FIXED_TOTAL
    assert receipt["execution_counts"]["PASS"] == adapter.FIXED_TOTAL - 1


def test_an_unknown_execution_is_not_a_pass(tmp_path):
    phase, _, _, _ = build_phase(tmp_path, outcomes={"S00": "unknown"})
    receipt = phase.run()
    row = receipt["rows"][0]
    assert row["execution_status"] == "BLOCKED"
    assert row["reason"] == "UNKNOWN_EXECUTION"


def test_a_timeout_is_not_a_pass(tmp_path):
    phase, _, _, _ = build_phase(tmp_path, outcomes={"S00": "timeout"},
                                 deadline_seconds=1.0)
    receipt = phase.run()
    row = receipt["rows"][0]
    assert row["execution_status"] == "BLOCKED"
    assert row["reason"] == "PREVIEW_TIMEOUT"
    assert row["prompt_id"] is None


def test_a_late_result_is_not_a_pass(tmp_path):
    phase, _, _, _ = build_phase(tmp_path, outcomes={"S00": "late"},
                                 deadline_seconds=1.0)
    receipt = phase.run()
    row = receipt["rows"][0]
    assert row["execution_status"] == "BLOCKED"
    assert row["reason"] == "LATE_RESULT"
    assert row["late_result"] is True


def test_an_uncertain_cleanup_is_not_a_pass(tmp_path):
    phase, _, _, _ = build_phase(tmp_path, outcomes={"S00": "cleanup_uncertain"})
    receipt = phase.run()
    row = receipt["rows"][0]
    assert row["execution_status"] == "BLOCKED"
    assert row["reason"] == "CLEANUP_UNCERTAIN"
    assert row["cleanup_proven"] is False


def test_a_withdrawn_publication_is_not_a_pass(tmp_path):
    phase, _, _, _ = build_phase(tmp_path, outcomes={"S00": "cancelled"})
    receipt = phase.run()
    row = receipt["rows"][0]
    assert row["execution_status"] == "FAIL"
    assert row["reason"] == "PUBLICATION_WITHDRAWN"


# --------------------------------------------------------------------------
# the action budget
# --------------------------------------------------------------------------
@pytest.mark.parametrize("granted,expected_actions,expected_refused", [
    (adapter.FIXED_TOTAL, adapter.FIXED_TOTAL, 0),
    (adapter.FIXED_TOTAL + 1, adapter.FIXED_TOTAL, 0),
    (adapter.FIXED_TOTAL - 1, adapter.FIXED_TOTAL - 1, 1),
])
def test_the_action_budget_is_exact(tmp_path, granted, expected_actions, expected_refused):
    phase, app, _, _ = build_phase(tmp_path, max_actions=granted)
    receipt = phase.run()
    assert receipt["charged_actions"] == expected_actions
    assert len(app.submissions) == expected_actions
    refused = [row for row in receipt["rows"] if row["reason"] == "ACTION_BUDGET_EXHAUSTED"]
    assert len(refused) == expected_refused
    assert len(receipt["rows"]) == adapter.FIXED_TOTAL


# --------------------------------------------------------------------------
# the independent score receipt
# --------------------------------------------------------------------------
def test_a_boolean_dimension_is_refused(tmp_path):
    phase, _, _, _ = build_phase(tmp_path)
    receipt = phase.run()
    dimensions = {name: adapter.DIMENSION_MAX for name in adapter.FROZEN_DIMENSIONS}
    dimensions["主体/环境"] = True
    score = score_for(receipt["rows"][0], dimensions=dimensions)
    score["projection_sha256"] = receipt["projection_sha256"]
    with pytest.raises(adapter.ComfyAdapterError) as error:
        adapter.validate_score_receipt(score)
    assert error.value.code.startswith("SCORE_DIMENSION_NOT_INTEGER")


def test_an_out_of_range_dimension_is_refused(tmp_path):
    phase, _, _, _ = build_phase(tmp_path)
    receipt = phase.run()
    dimensions = {name: adapter.DIMENSION_MAX for name in adapter.FROZEN_DIMENSIONS}
    dimensions["Prompt可用性"] = adapter.DIMENSION_MAX + 1
    score = score_for(receipt["rows"][0], dimensions=dimensions)
    score["projection_sha256"] = receipt["projection_sha256"]
    with pytest.raises(adapter.ComfyAdapterError) as error:
        adapter.validate_score_receipt(score)
    assert error.value.code.startswith("SCORE_DIMENSION_OUT_OF_RANGE")


def test_a_negative_critical_count_is_refused(tmp_path):
    phase, _, _, _ = build_phase(tmp_path)
    receipt = phase.run()
    score = score_for(receipt["rows"][0], critical=-1)
    score["projection_sha256"] = receipt["projection_sha256"]
    with pytest.raises(adapter.ComfyAdapterError) as error:
        adapter.validate_score_receipt(score)
    assert error.value.code == "SCORE_CRITICAL_HALLUCINATIONS_NEGATIVE"


def test_a_duplicate_score_is_refused(tmp_path):
    phase, _, _, _ = build_phase(tmp_path)
    receipt = phase.run()
    scores = []
    for row in receipt["rows"]:
        score = score_for(row)
        score["projection_sha256"] = receipt["projection_sha256"]
        scores.append(score)
    scores.append(dict(scores[0]))
    with pytest.raises(adapter.ComfyAdapterError) as error:
        score_result(phase, receipt, scores)
    assert error.value.code.startswith("SCORE_DUPLICATE")


def test_a_foreign_score_is_refused(tmp_path):
    phase, _, _, _ = build_phase(tmp_path)
    receipt = phase.run()
    score = score_for(receipt["rows"][0], asset_id="NOT-A-ROW")
    score["projection_sha256"] = receipt["projection_sha256"]
    with pytest.raises(adapter.ComfyAdapterError) as error:
        score_result(phase, receipt, [score])
    assert error.value.code.startswith("SCORE_FOREIGN_ROW")


def test_a_tampered_raw_binding_is_refused(tmp_path):
    phase, _, _, _ = build_phase(tmp_path)
    receipt = phase.run()
    score = score_for(receipt["rows"][0], raw_sha256="9" * 64)
    score["projection_sha256"] = receipt["projection_sha256"]
    with pytest.raises(adapter.ComfyAdapterError) as error:
        score_result(phase, receipt, [score])
    assert error.value.code.startswith("SCORE_RAW_HASH_MISMATCH")


def test_a_tampered_raw_length_is_refused(tmp_path):
    phase, _, _, _ = build_phase(tmp_path)
    receipt = phase.run()
    score = score_for(receipt["rows"][0], raw_bytes=3)
    score["projection_sha256"] = receipt["projection_sha256"]
    with pytest.raises(adapter.ComfyAdapterError) as error:
        score_result(phase, receipt, [score])
    assert error.value.code.startswith("SCORE_RAW_LENGTH_MISMATCH")


def test_a_score_of_another_run_is_refused(tmp_path):
    phase, _, _, _ = build_phase(tmp_path)
    receipt = phase.run()
    score = score_for(receipt["rows"][0])
    score["projection_sha256"] = receipt["projection_sha256"]
    score["run_id"] = "another-run"
    with pytest.raises(adapter.ComfyAdapterError) as error:
        score_result(phase, receipt, [score])
    assert error.value.code.startswith("SCORE_RUN_MISMATCH")


def test_the_independence_evidence_is_required(tmp_path):
    phase, _, _, _ = build_phase(tmp_path)
    receipt = phase.run()
    score = score_for(receipt["rows"][0])
    score["projection_sha256"] = receipt["projection_sha256"]
    with pytest.raises(adapter.ComfyAdapterError) as error:
        score_result(phase, receipt, [score], independence_evidence=None)
    assert error.value.code == "INDEPENDENCE_EVIDENCE_MISSING"


def test_an_unknown_reviewer_pair_is_refused(tmp_path):
    phase, _, _, _ = build_phase(tmp_path)
    receipt = phase.run()
    score = score_for(receipt["rows"][0], session_id="another-session")
    score["projection_sha256"] = receipt["projection_sha256"]
    with pytest.raises(adapter.ComfyAdapterError) as error:
        score_result(phase, receipt, [score])
    assert error.value.code.startswith("SCORE_REVIEWER_SESSION_PAIR_UNKNOWN")


# --------------------------------------------------------------------------
# the aggregation over the fixed denominator
# --------------------------------------------------------------------------
def test_the_aggregation_applies_the_fixed_thresholds(tmp_path):
    phase, _, _, _ = build_phase(tmp_path)
    receipt = phase.run()
    scores = []
    for row in receipt["rows"]:
        score = score_for(row)
        score["projection_sha256"] = receipt["projection_sha256"]
        scores.append(score)
    result = score_result(phase, receipt, scores)
    assert result["thresholds"]["images_usable"] == adapter.FIXED_IMAGES
    assert result["thresholds"]["videos_usable"] == adapter.FIXED_VIDEOS
    assert result["thresholds"]["total_critical_hallucinations"] == 0
    assert result["aggregate_pass"] is True
    assert result["stage_pass_claim"] is False
    assert result["fixed_denominator"]["total"] == adapter.FIXED_TOTAL


def test_a_failed_execution_row_is_never_usable(tmp_path):
    phase, _, _, _ = build_phase(tmp_path, outcomes={"S00": "refused"})
    receipt = phase.run()
    scores = []
    for row in receipt["rows"]:
        # A refused execution preserves no raw answer, so no independent
        # score of that row can exist.
        if not row["raw_preserved"]:
            continue
        score = score_for(row)
        score["projection_sha256"] = receipt["projection_sha256"]
        scores.append(score)
    result = score_result(phase, receipt, scores)
    failed = [row for row in result["rows"] if row["asset_id"] == "S00"][0]
    assert failed["quality_status"] == "FAIL"
    assert failed["usable"] is False
    assert failed["resolved"] is False
    assert failed["execution_status"] == "FAIL"
    assert result["thresholds"]["images_usable"] == adapter.FIXED_IMAGES - 1
    assert result["aggregate_pass"] is False
    assert "S00" in result["unresolved_rows"]


def test_a_low_score_is_not_usable(tmp_path):
    phase, _, _, _ = build_phase(tmp_path)
    receipt = phase.run()
    low = {name: 1 for name in adapter.FROZEN_DIMENSIONS}
    scores = []
    for row in receipt["rows"]:
        score = score_for(row, dimensions=low)
        score["projection_sha256"] = receipt["projection_sha256"]
        scores.append(score)
    result = score_result(phase, receipt, scores)
    assert result["aggregate_pass"] is False
    assert result["decision"] == "QUALITY_THRESHOLDS_NOT_MET"
    assert all(row["usable"] is False for row in result["rows"])


def test_a_critical_hallucination_blocks_the_aggregate(tmp_path):
    phase, _, _, _ = build_phase(tmp_path)
    receipt = phase.run()
    scores = []
    for row in receipt["rows"]:
        critical = 1 if row["asset_id"] == "S00" else 0
        score = score_for(row, critical=critical)
        score["projection_sha256"] = receipt["projection_sha256"]
        scores.append(score)
    result = score_result(phase, receipt, scores)
    assert result["thresholds"]["total_critical_hallucinations"] == 1
    assert result["thresholds_met"] is False
    assert result["aggregate_pass"] is False


def test_an_unscored_row_stays_inside_the_denominator(tmp_path):
    phase, _, _, _ = build_phase(tmp_path)
    receipt = phase.run()
    scores = []
    for row in receipt["rows"][1:]:
        score = score_for(row)
        score["projection_sha256"] = receipt["projection_sha256"]
        scores.append(score)
    result = score_result(phase, receipt, scores)
    assert len(result["rows"]) == adapter.FIXED_TOTAL
    assert result["aggregate_pass"] is False
    assert result["decision"] == "QUALITY_INCOMPLETE_UNRESOLVED_ROWS"
    assert "S00" in result["unresolved_rows"]


# --------------------------------------------------------------------------
# the boundaries of the module itself
# --------------------------------------------------------------------------
def test_the_module_never_names_the_frozen_quality_set_or_the_prelabels():
    source = (PACK_ROOT / "tools" / "v0_s3_comfy_quality_phase.py").read_text(encoding="utf-8")
    for marker in ("quality-set.frozen.json", "prelabels.json"):
        assert marker not in source


def test_a_run_never_opens_the_frozen_quality_set_or_the_prelabels(tmp_path):
    _suspicious_opens.clear()
    _audit_enabled[0] = True
    try:
        phase, _, _, _ = build_phase(tmp_path)
        phase.run()
    finally:
        _audit_enabled[0] = False
    assert _suspicious_opens == []


def test_a_run_writes_no_file(tmp_path):
    phase, _, root, _ = build_phase(tmp_path)

    def snapshot():
        return sorted(str(path.relative_to(tmp_path)) for path in tmp_path.rglob("*"))

    before = snapshot()
    phase.run()
    assert snapshot() == before


def test_the_receipt_never_claims_a_stage_pass(tmp_path):
    phase, _, _, _ = build_phase(tmp_path)
    receipt = phase.run()
    assert receipt["stage_pass_claim"] is False
    assert receipt["product_execution_authorized"] is False
    assert receipt["internal_model_invocations_reported"] is False
    assert "provider_calls" not in json.dumps(receipt)


# --------------------------------------------------------------------------
# the bounded correction of the independent review
# --------------------------------------------------------------------------
def test_the_bound_workflow_digests_are_the_current_frozen_files():
    image = PACK_ROOT / "lvw" / "backend" / "app" / "workflows" / "image.json"
    video = PACK_ROOT / "lvw" / "backend" / "app" / "workflows" / "video.json"
    assert hashlib.sha256(image.read_bytes()).hexdigest() == adapter.FROZEN_WORKFLOW_SHA256_IMAGE
    assert hashlib.sha256(video.read_bytes()).hexdigest() == adapter.FROZEN_WORKFLOW_SHA256_VIDEO


def test_a_missing_model_digest_is_refused():
    with pytest.raises(adapter.ComfyAdapterError) as error:
        adapter.RouteBinding(model_sha256=None).validate()
    assert error.value.code == "BINDING_MODEL_SHA_MISSING"


def test_an_invalid_model_digest_is_refused():
    with pytest.raises(adapter.ComfyAdapterError) as error:
        adapter.RouteBinding(model_sha256="not-a-digest").validate()
    assert error.value.code == "BINDING_MODEL_SHA_INVALID"


def test_a_workflow_digest_that_is_not_the_frozen_file_is_refused():
    with pytest.raises(adapter.ComfyAdapterError) as error:
        adapter.RouteBinding(model_sha256="d" * 64,
                             workflow_sha256_image="0" * 64).validate()
    assert error.value.code == "BINDING_WORKFLOW_SHA_MISMATCH:image"
    with pytest.raises(adapter.ComfyAdapterError) as error:
        adapter.RouteBinding(model_sha256="d" * 64,
                             workflow_sha256_video="0" * 64).validate()
    assert error.value.code == "BINDING_WORKFLOW_SHA_MISMATCH:video"


def test_the_transport_refuses_every_redirect():
    import urllib.request

    transport = adapter.UrllibTransport()
    handlers = transport._opener.handlers
    assert any(isinstance(handler, adapter.NoRedirectHandler) for handler in handlers)
    assert not any(type(handler) is urllib.request.HTTPRedirectHandler
                   for handler in handlers)
    assert adapter.NoRedirectHandler().redirect_request(
        None, None, 302, "Found", {}, "http://example.invalid/") is None


def test_trailing_text_after_the_answer_is_refused():
    answer = _image_answer()
    assert adapter.check_raw_structure("image", answer) is None
    assert adapter.check_raw_structure("image", answer + " and then prose") == "RAW_MALFORMED"
    assert adapter.check_raw_structure("image", "prose before " + answer) == "RAW_MALFORMED"


def test_a_json_substring_is_never_extracted():
    answer = _image_answer()
    assert adapter.check_raw_structure("image", "garbage " + answer + " garbage") == "RAW_MALFORMED"
    assert adapter.check_raw_structure("image", "prefix " + answer) == "RAW_MALFORMED"


def test_the_known_fenced_wrapper_is_still_accepted():
    answer = _image_answer()
    assert adapter.check_raw_structure("image", "```json\n" + answer + "\n```") is None
    assert adapter.check_raw_structure("image", "```\n" + answer + "\n```") is None
    assert adapter.check_raw_structure("image", "```json\n" + answer) == "RAW_MALFORMED"


def test_a_score_receipt_without_raw_bytes_is_refused(tmp_path):
    phase, _, _, _ = build_phase(tmp_path)
    receipt = phase.run()
    score = score_for(receipt["rows"][0])
    score["projection_sha256"] = receipt["projection_sha256"]
    del score["raw_bytes"]
    with pytest.raises(adapter.ComfyAdapterError) as error:
        adapter.validate_score_receipt(score)
    assert error.value.code == "SCORE_RAW_BYTES_INVALID"


def test_an_aggregate_over_arbitrary_rows_is_refused(tmp_path):
    phase, _, _, _ = build_phase(tmp_path)
    receipt = phase.run()
    scores = _scores_for(receipt)
    tampered = json.loads(json.dumps(receipt))
    tampered["rows"][0]["asset_id"] = "S99"
    with pytest.raises(adapter.ComfyAdapterError) as error:
        score_result(phase, tampered, scores)
    assert error.value.code.startswith("SCORE_ROW_ASSET_MISMATCH")


def test_an_aggregate_over_a_tampered_source_is_refused(tmp_path):
    phase, _, _, _ = build_phase(tmp_path)
    receipt = phase.run()
    scores = _scores_for(receipt)
    tampered = json.loads(json.dumps(receipt))
    tampered["rows"][0]["source_sha256"] = "9" * 64
    with pytest.raises(adapter.ComfyAdapterError) as error:
        score_result(phase, tampered, scores)
    assert error.value.code.startswith("SCORE_ROW_SOURCE_MISMATCH")


def test_an_aggregate_over_another_projection_is_refused(tmp_path):
    phase, _, _, _ = build_phase(tmp_path)
    receipt = phase.run()
    scores = _scores_for(receipt)
    other = phase.projection_path.read_bytes().replace(b"S00", b"S77")
    with pytest.raises(adapter.ComfyAdapterError) as error:
        adapter.recompute_scores(
            receipt, scores,
            projection_raw=other,
            projection_sha256=hashlib.sha256(other).hexdigest(),
            independence=independence())
    assert error.value.code == "SCORE_EXECUTION_PROJECTION_MISMATCH"


def test_the_independence_helper_only_checks_consistency():
    evidence = adapter.check_independence_consistency(independence(), run_id=RUN_ID)
    assert evidence["authenticated_by_this_module"] is False
    assert evidence["external_gate_must_inspect_evidence"] is True
    assert "could not authenticate" in evidence["note"] or "cannot authenticate" in evidence["note"]


def test_the_result_never_claims_authenticated_independence(tmp_path):
    phase, _, _, _ = build_phase(tmp_path)
    receipt = phase.run()
    scores = _scores_for(receipt)
    result = score_result(phase, receipt, scores)
    assert result["independence"]["authenticated_by_this_module"] is False
    assert result["independence"]["external_gate_must_inspect_evidence"] is True
    assert "NOT_VERIFIED_BY_THIS_MODULE" in result["independence_authentication"]
    assert result["scoring_policy"]["independence_authentication_is_external"] is True
    assert result["scoring_policy"]["rows_are_bound_to_the_frozen_projection"] is True
    assert result["scoring_policy"]["raw_bytes_matching_is_required"] is True
