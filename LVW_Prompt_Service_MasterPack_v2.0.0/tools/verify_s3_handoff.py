#!/usr/bin/env python3
"""Validate the approved V1-only S2 -> S3 handoff predicate (ADR-14).

This is a READINESS validator and nothing else.  It proves that the single
approved dependency predicate ``S3-V1-ONLY-S2-HANDOFF-01`` is:

* present and identical in all three authority plans
  (``plans/tasks.json`` -> ``dependency_gate_overrides``,
  ``plans/v1-revised-plan.json`` -> ``v1_only_s2_handoff``,
  ``plans/execution-control.json`` -> ``v1_only_s2_handoff``),
* bound to the exact owner scope approval (``CHANGE-V1-S2-HANDOFF-01``) and to
  the exact immutable request that approval answers,
* bound to the exact frozen machine / independent / human evidence hashes,
* paired with the frozen capability mapping that keeps every retained S3
  quality, install and rollback duty,
* preserving the historical S2 7/8 PENDING snapshot in the approved predicate
  and ``historical_s2_coordinate``, while checking the separate current 8/8
  scope-limited signoff/Git-sync event in ``plans/execution-control.json``.

Deliberately NOT validated (and deliberately not frozen): the mutable *live*
execution coordinates of ``plans/execution-control.json`` (``coordinate`` /
``current_blocking_gate`` / ``updated_at``).  Those may advance.  The document
is read and interpreted, never hash-frozen: current and historical S2 events
are checked separately, not conflated or inferred from a stale copy.

This tool never grants model execution, never grants product Gate0 and never
declares a Stage PASS.

Usage:
    python3 -B tools/verify_s3_handoff.py [--root PACKAGE_ROOT]

Exit code 0 when every check passes, 1 otherwise.  The stdout payload is a
single JSON object.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# --------------------------------------------------------------------------
# Frozen owner authority.  These values are copied from the Codex-owned
# authority documents; this tool never regenerates or rewrites them.
# --------------------------------------------------------------------------
PACKET_REL = ".agent-governance/stages/V0-S3"
SPEC_MANIFEST_REL = PACKET_REL + "/spec-manifest.json"
SPEC_MANIFEST_SHA256 = "4e0018e284094172ac8c20bb5002913e200fcf6d5def0a48ec221b1af05c8dc1"
PAYLOAD_MANIFEST_REL = PACKET_REL + "/PAYLOAD_MANIFEST.sha256"
PAYLOAD_MANIFEST_SHA256 = "d167feb76e99dc3d9abcaa9892db6754e19e765a27c967ca8d012629a6e77a78"
SOURCE_FENCE_COUNT = 16
PAYLOAD_FENCE_COUNT = 10
SOURCE_ALIGNMENT_REL = "reports/v0-s3/preparation-03/implementation/handoff-source-alignment-2026-12-11-01.json"
SOURCE_ALIGNMENT_SHA256 = "fd4b90a56e562d89883fbffbb6376d2e380202bf2241040337181ceb4d2298b5"
PREVIOUS_SOURCE_ALIGNMENT_REL = "reports/v0-s3/handoff-source-alignment-2026-12-06.json"
PREVIOUS_SOURCE_ALIGNMENT_SHA256 = "af687108b5c791eaa005c4dc382f4ad49140b475c1946a952181b434967c8286"
LEGACY_SOURCE_ALIGNMENT_REL = "reports/v0-s3/handoff-source-alignment-2026-12-02.json"
LEGACY_SOURCE_ALIGNMENT_SHA256 = "f1b23eff20a2c671468e93819d9109ea11610e00f6b18168673195a52c25dd52"
RESOURCE_POLICY_OVERRIDE_REL = "reports/v0-s3/coordinate-reconciliation-2026-12-08/resource-policy-change-01.json"
RESOURCE_POLICY_OVERRIDE_SHA256 = "997d140aa5496dc1d37bd901738dbe41a437eb70baeefef86e32bfbe65fe7ed6"
S2_CURRENT_EVENT_REL = "reports/v0-s2/current-human-signoff-event-2026-12-02.json"
S2_CURRENT_EVENT_SHA256 = "11deee63066ad022d931351166864d840e90d39181a0209f22f400e95bc1183b"
COMFY_ROUTE_CHANGE_ID = "CHANGE-COMFY-PRIMARY-01"
COMFY_ROUTE_ADR_PIN = {
    "path": "docs/adr/ADR-25-COMFY-PRIMARY-OLLAMA-V3.md",
    "sha256": "c3ec2bb12d99096b325252949da1e1337ab12aeccaba19d5932a810a2cb7c141",
}
COMFY_ROUTE_APPROVAL_PIN = {
    "path": "reports/wf-mvp-a-01/comfy-primary-approval.json",
    "sha256": "1b00810a46fa038656c6bca65ab14f033f9184e77bcb9370a53171a0fede80f8",
}

PREDICATE_ID = "S3-V1-ONLY-S2-HANDOFF-01"
CHANGE_ID = "CHANGE-V1-S2-HANDOFF-01"
CONSUMER_STAGE = "V0-S3"
DEPENDENCY_STAGE = "V0-S2"
PURPOSE = "V1_DEVELOPMENT_ONLY"

S2_MACHINE_CANDIDATE = "719c74559393a6489b2f630a1e0d3bc3303eb655"
UM_HUMAN_CANDIDATE = "621b1bf386db71bfe08ca2f533fa8ec396b0504b"

REQUIRED_S2_CASE_IDS = (
    "V0-A01", "V0-A02", "V0-A03", "V0-A04", "V0-A05",
    "V0-A07", "V0-A08", "V0-A09", "V0-A10",
)
REQUIRED_UM_CASE_IDS = (
    "UM-01", "UM-02", "UM-03", "UM-04", "UM-05",
    "UM-06", "UM-07", "UM-08", "UM-09", "UM-10",
)
NEW_S3_CASE_IDS = ("V0-A06", "V0-A11", "V0-A12")
ALL_S3_CASE_IDS = tuple("V0-A%02d" % index for index in range(1, 13))

# The seven proof files bound by the predicate.  Order is irrelevant, the
# mapping is compared as a whole.
PROOF_PINS = {
    "scope_request": {
        "path": "reports/v1-next-stage-readiness/change-v1-s2-handoff-01.request.json",
        "sha256": "8a6032010e7290325341cf7f54c6de25c68412e9bdb651dab1d7bc4803da2e91",
    },
    "scope_approval": {
        "path": "reports/v1-next-stage-readiness/change-v1-s2-handoff-01.approval.json",
        "sha256": "bab47506d5a13657edcabc33644c6b159f2967e696dff4c4c43859d54fbf3057",
    },
    "s2_machine": {
        "path": "reports/v0-s2/full-v0-auto-08/receipt.json",
        "sha256": "53c267a19a60b34b8aa7abc065f696ac8eb46b1549cd66a24135d7b67fb61f96",
    },
    "s2_independent": {
        "path": "reports/v0-s2/full-v0-auto-08/independent-review.json",
        "sha256": "b6e1e8470d9ef12dba40ac0d3a90b0c96ea5f7fcd906f07001118b7370224d1a",
    },
    "unified_human": {
        "path": "reports/unified-media/human-signoff-live15.json",
        "sha256": "fab689dc6563fc343e38b8acb645cee45622bf6216f567e5a32a27bcabf73bc9",
    },
    "unified_coverage": {
        "path": "reports/unified-media/independent-live-15/coverage.json",
        "sha256": "f3e0b494e88a48ce586dc6bab0c96d6fc850d22f5252f4d0859c41e792256b20",
    },
    "capability_map": {
        "path": "reports/v0-s3/handoff-capability-map-01.json",
        "sha256": "d3ece8c2862b779919a57293361d906d6ffa2d6e351224c828311618ec36dd24",
    },
}

# Authority documents that are fenced by the packet manifests but are not
# part of the predicate proof list.
DECISION_PIN = {
    "path": "reports/v1-next-stage-readiness/change-v1-s2-handoff-01.approved-decision.json",
    "sha256": "8e4678ff068a6485f42ca189a161ad67e7ba8bd94f52c8e30418938546e2e528",
}
CHILD_PIN = {
    "path": "reports/v0-s3/preparation-03/asset-inventory-child.json",
    "sha256": "50f3db0b9f9263b268cce15b4b150c1bf972250688725cab003856d08e739c4a",
}
UM_INDEPENDENT_REL = "reports/unified-media/independent-live-15/receipt.json"

PRODUCTION_PINS = {
    "proofs": PROOF_PINS,
    "decision": DECISION_PIN,
    "child": CHILD_PIN,
    "spec_manifest": {"path": SPEC_MANIFEST_REL, "sha256": SPEC_MANIFEST_SHA256},
    "payload_manifest": {"path": PAYLOAD_MANIFEST_REL, "sha256": PAYLOAD_MANIFEST_SHA256},
    "source_alignment": {"path": SOURCE_ALIGNMENT_REL, "sha256": SOURCE_ALIGNMENT_SHA256},
    "resource_policy_override": {"path": RESOURCE_POLICY_OVERRIDE_REL,
                                  "sha256": RESOURCE_POLICY_OVERRIDE_SHA256},
    "s2_current_event": {"path": S2_CURRENT_EVENT_REL, "sha256": S2_CURRENT_EVENT_SHA256},
    "comfy_route_decision": COMFY_ROUTE_ADR_PIN,
    "comfy_route_approval": COMFY_ROUTE_APPROVAL_PIN,
}

# Predicate fields that must not silently change meaning.
PREDICATE_FLAGS = {
    "gate0_still_required": True,
    "authorizes_old_s2_release": False,
    "may_apply_to_other_dependency_edges": False,
    "product_execution_authorized_by_predicate_alone": False,
}
HISTORICAL_S2_PROJECTION = {
    "completed_substeps": 7,
    "total_substeps": 8,
    "human_signoff": "PENDING",
}

# --------------------------------------------------------------------------
# Current S2 progress is distinct from the immutable 2026-11-11 handoff
# snapshot. The approved predicate and historical coordinate retain 7/8.
# --------------------------------------------------------------------------
EXPECTED_S2_COMPLETED_SUBSTEPS = 8
EXPECTED_S2_TOTAL_SUBSTEPS = 8
EXPECTED_S2_HUMAN_SIGNOFF = "APPROVED_SCOPE_LIMITED"
EXPECTED_S2_HUMAN_SUBSTEP_NAME = "S2 人工签署与Git同步"
EXPECTED_S2_HUMAN_SUBSTEP_EVIDENCE = S2_CURRENT_EVENT_REL

# The retained historical coordinate is a snapshot, not a second live
# coordinate: it must stay exactly as recorded.
EXPECTED_HISTORICAL_S2_COORDINATE = {
    "stage_id": "V0-S2",
    "workpack_id": "WP-S2-06",
    "gate": "GATE5_HUMAN_EXPERIENCE_SIGNOFF",
    "state": "WAIT_HUMAN",
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git_blob_sha256(root: Path, commit: str, relative: str):
    """Return the committed blob digest, or None if Git cannot prove it."""
    result = subprocess.run(
        ["git", "-C", str(root), "cat-file", "blob", commit + ":" + relative],
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        return None
    return hashlib.sha256(result.stdout).hexdigest()


class Report:
    """Ordered check ledger with stable diagnostic identifiers."""

    def __init__(self) -> None:
        self.checks: list[dict] = []

    def add(self, identifier: str, passed: bool, detail: str = "") -> bool:
        self.checks.append(
            {"id": identifier, "passed": bool(passed), "detail": str(detail)}
        )
        return bool(passed)

    @property
    def failed(self) -> list[dict]:
        return [item for item in self.checks if not item["passed"]]


def load_json(root: Path, relative: str, report: Report, identifier: str):
    """Read one JSON object, recording a stable diagnostic on any defect."""
    path = root / relative
    if not path.is_file():
        report.add(identifier + ".present", False, "missing file: " + relative)
        return None
    try:
        raw = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        report.add(identifier + ".readable", False, "%s: %s" % (relative, exc))
        return None
    try:
        data = json.loads(raw)
    except ValueError as exc:
        report.add(
            identifier + ".malformed_json",
            False,
            "malformed JSON in %s: %s" % (relative, exc),
        )
        return None
    if not isinstance(data, dict):
        report.add(
            identifier + ".malformed_container",
            False,
            "top level of %s is not a JSON object" % relative,
        )
        return None
    report.add(identifier + ".readable", True, relative)
    return data


def read_pinned_bytes(root: Path, relative: str, expected_sha256: str, report: Report,
                      hash_identifier: str):
    """Read one file once and return bytes only when their digest is pinned."""
    path = root / relative
    if not path.is_file():
        report.add(hash_identifier, False, "missing file: " + relative)
        return None
    try:
        raw = path.read_bytes()
    except OSError as exc:
        report.add(hash_identifier, False, "%s: %s" % (relative, exc))
        return None
    actual = hashlib.sha256(raw).hexdigest()
    if not report.add(hash_identifier, actual == expected_sha256,
                      "%s expected=%s actual=%s" % (relative, expected_sha256, actual)):
        return None
    return raw


def parse_pinned_json(raw: bytes, relative: str, report: Report, identifier: str):
    """Parse verified bytes without reopening the referenced path."""
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        report.add(identifier, False, "malformed pinned JSON: %s" % exc)
        return None
    if not isinstance(data, dict):
        report.add(identifier, False, "pinned JSON top level is not an object")
        return None
    report.add(identifier, True, relative)
    return data


def load_pinned_json(root: Path, relative: str, expected_sha256: str, report: Report,
                     hash_identifier: str, readable_identifier: str):
    """Read, hash and parse one pinned JSON file from the same byte buffer."""
    raw = read_pinned_bytes(root, relative, expected_sha256, report, hash_identifier)
    if raw is None:
        report.add(readable_identifier, False, "pinned file not available with expected digest")
        return None
    return parse_pinned_json(raw, relative, report, readable_identifier)


def check_file_hash(root: Path, relative: str, expected: str, report: Report, identifier: str) -> bool:
    path = root / relative
    if not path.is_file():
        report.add(identifier, False, "missing file: " + relative)
        return False
    actual = sha256_file(path)
    return report.add(
        identifier,
        actual == expected,
        "%s expected=%s actual=%s" % (relative, expected, actual),
    )


def check_source_fence(root: Path, pins: dict, report: Report) -> None:
    """Verify immutable packet bytes and the additive current source binding."""
    spec_rel = pins["spec_manifest"]["path"]
    payload_rel = pins["payload_manifest"]["path"]
    spec = load_pinned_json(root, spec_rel, pins["spec_manifest"]["sha256"], report,
                            "fence.spec_manifest.sha256", "fence.spec_manifest.readable")
    if spec is None:
        return
    payload_bytes = read_pinned_bytes(root, payload_rel, pins["payload_manifest"]["sha256"],
                                      report, "fence.payload_manifest.sha256")
    files = spec.get("files")
    if not isinstance(files, dict):
        report.add("fence.spec_manifest.container", False, "spec-manifest has no files object")
        return
    report.add(
        "fence.spec_manifest.container",
        True,
        "kind=%s files=%d" % (spec.get("kind"), len(files)),
    )
    report.add(
        "fence.source_file_count",
        len(files) == SOURCE_FENCE_COUNT,
        "expected %d historical source pins, found %d" % (SOURCE_FENCE_COUNT, len(files)),
    )
    alignment_pin = pins.get("source_alignment", {})
    alignment_rel = alignment_pin.get("path", SOURCE_ALIGNMENT_REL)
    alignment_sha = alignment_pin.get("sha256", SOURCE_ALIGNMENT_SHA256)
    alignment = load_pinned_json(root, alignment_rel, alignment_sha, report,
                                 "fence.source_alignment.sha256", "fence.source_alignment.readable")
    aligned_files = alignment.get("current_source_sha256") if alignment else None
    previous_files = alignment.get("previous_source_sha256") if alignment else None
    previous_alignment = load_pinned_json(
        root, PREVIOUS_SOURCE_ALIGNMENT_REL, PREVIOUS_SOURCE_ALIGNMENT_SHA256,
        report, "fence.previous_source_alignment.sha256",
        "fence.previous_source_alignment.readable")
    previous_alignment_current = (previous_alignment.get("current_source_sha256")
                                  if previous_alignment else None)
    legacy_alignment = load_pinned_json(
        root, LEGACY_SOURCE_ALIGNMENT_REL, LEGACY_SOURCE_ALIGNMENT_SHA256,
        report, "fence.legacy_source_alignment.sha256",
        "fence.legacy_source_alignment.readable")
    expected_legacy_reference = {
        "path": LEGACY_SOURCE_ALIGNMENT_REL,
        "sha256": LEGACY_SOURCE_ALIGNMENT_SHA256,
    }
    report.add(
        "fence.legacy_source_alignment.identity",
        isinstance(legacy_alignment, dict)
        and legacy_alignment.get("schema_version") == "lvw.s3-handoff-source-alignment/1"
        and legacy_alignment.get("revision_id") == "S3-HANDOFF-SOURCE-ALIGNMENT-2026-12-02"
        and legacy_alignment.get("previous_packet_manifest") == {
            "path": spec_rel,
            "sha256": pins["spec_manifest"]["sha256"],
        }
        and legacy_alignment.get("source_count") == SOURCE_FENCE_COUNT
        and isinstance(previous_alignment, dict)
        and previous_alignment.get("previous_alignment") == expected_legacy_reference,
        "the 2026-12-06 overlay must point to the directly hash-verified immutable 2026-12-02 alignment",
    )
    report.add(
        "fence.source_alignment.identity",
        bool(alignment)
        and alignment.get("schema_version") == "lvw.s3-handoff-source-alignment/3"
        and alignment.get("revision_id") == "S3-HANDOFF-SOURCE-ALIGNMENT-2026-12-11-01"
        and alignment.get("kind") == "VERSIONED_SOURCE_FENCE_ALIGNMENT_ONLY"
        and alignment.get("previous_packet_manifest") == {
            "path": spec_rel,
            "sha256": pins["spec_manifest"]["sha256"],
        }
        and alignment.get("previous_alignment") == {
            "path": PREVIOUS_SOURCE_ALIGNMENT_REL,
            "sha256": PREVIOUS_SOURCE_ALIGNMENT_SHA256,
        }
        and alignment.get("source_count") == SOURCE_FENCE_COUNT,
        "versioned overlay chains the prior overlay, retains the immutable packet manifest, and keeps the same source count",
    )
    report.add(
        "fence.source_alignment.previous_pins",
        isinstance(previous_files, dict)
        and isinstance(previous_alignment_current, dict)
        and previous_files == previous_alignment_current,
        "previous source pins exactly match the prior approved alignment; immutable packet hashes remain separately verified",
    )
    report.add(
        "fence.source_alignment.current_pins",
        isinstance(aligned_files, dict)
        and set(aligned_files) == set(files)
        and all(isinstance(value, str) and len(value) == 64 for value in aligned_files.values()),
        "current source pins cover exactly the same %d paths" % SOURCE_FENCE_COUNT,
    )
    invariants = alignment.get("preserved_invariants", {}) if alignment else {}
    report.add(
        "fence.source_alignment.no_product_gate_change",
        invariants.get("s3_fixed_denominator") == ["V0-A%02d" % i for i in range(1, 13)]
        and invariants.get("s3_quality_thresholds_changed") is False
        and invariants.get("scope_changed_by_this_alignment") is False
        and invariants.get("resource_policy_changed_by_this_alignment") is False
        and invariants.get("product_gate0") is False
        and invariants.get("product_execution_authorized") is False
        and invariants.get("stage_pass_claim") is False,
        "alignment must preserve the 12-case denominator, make no new scope change beyond the separately approved ADR-28 overlay, and not activate S3",
    )
    resource_pin = pins.get("resource_policy_override", {})
    alignment_resource_pin = alignment.get("approved_resource_policy_override", {}) if alignment else {}
    expected_resource_pin = {"path": RESOURCE_POLICY_OVERRIDE_REL,
                             "sha256": RESOURCE_POLICY_OVERRIDE_SHA256}
    expected_alignment_resource_pin = {
        **expected_resource_pin,
        "event_id": "V0-RESOURCE-ADMISSION-USER-OVERRIDE-2026-12-08-01",
    }
    resource_event = load_pinned_json(
        root, RESOURCE_POLICY_OVERRIDE_REL, RESOURCE_POLICY_OVERRIDE_SHA256,
        report, "resource_policy_override.sha256",
        "resource_policy_override.readable")
    resource_semantics = (
        isinstance(resource_event, dict)
        and resource_event.get("event_id") == "V0-RESOURCE-ADMISSION-USER-OVERRIDE-2026-12-08-01"
        and resource_event.get("status") == "USER_APPROVED_CURRENT_V0_POLICY"
        and resource_event.get("effective_policy", {}).get("pre_run_available_vram_floor_mib") is None
        and resource_event.get("effective_policy", {}).get("retry_in_same_candidate") is False
        and resource_event.get("effective_policy", {}).get("no_automatic_model_swap_batch_reduction_or_sample_substitution") is True
        and resource_event.get("scope", {}).get("stage_range") == [
            "remaining V0 validation", "V0-S3 / S3-P4-OFFLINE", "R0-Q01"]
        and resource_event.get("preserved", {}).get("Q01_denominator") == {
            "images": 12, "videos": 6}
        and resource_event.get("preserved", {}).get("Q01_thresholds") == {
            "usable_images_min": 10, "usable_videos_min": 5,
            "critical_hallucinations_max": 0}
        and "Q01 execution before product Gate0 PASS" in resource_event.get(
            "does_not_authorize", []))
    report.add(
        "resource_policy_override.approved_event",
        resource_pin == expected_resource_pin
        and alignment_resource_pin == expected_alignment_resource_pin
        and resource_semantics,
        "the approved V0 resource event removes only the numeric pre-run VRAM floor; it retains OOM fail-stop, retry prohibition, Q01 denominator/thresholds, and Gate0 authorization boundary",
    )
    approved_scope = alignment.get("approved_prior_scope_overlay", {}) if alignment else {}
    expected_scope = {
        "change_id": "CHANGE-PORTABILITY-TO-V3-01",
        "path": ".agent-governance/stages/V0-S3/overlays/V0-S3-PORTABILITY-DEFERRAL-OVERLAY-01.json",
        "sha256": "a14d4ba3e0e73e6bd61144fe0a730ef16aadfbc0e0574620db1dfeb0cd76bfd9",
        "decision_record": "reports/plan-change-portability-v3-2026-12-03/decision-record.json",
        "decision_sha256": "4890ff2dc62b28f44b83136d0b6e230387b82c65ff4f68b209236c02ca020547",
    }
    scope_binding_ok = all(approved_scope.get(key) == value for key, value in expected_scope.items())
    report.add(
        "fence.source_alignment.approved_scope_binding",
        scope_binding_ok,
        "validates the exact previously approved ADR-28 portability deferral overlay; no new scope is inferred",
    )
    overlay_bytes = read_pinned_bytes(root, expected_scope["path"], expected_scope["sha256"],
                                      report, "scope_overlay.sha256")
    decision = load_pinned_json(root, expected_scope["decision_record"], expected_scope["decision_sha256"],
                                report, "scope_overlay.decision.sha256", "scope_overlay.decision.readable")
    overlay = None
    if overlay_bytes is not None:
        try:
            overlay = json.loads(overlay_bytes.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            overlay = None
    denominator = ["V0-A%02d" % i for i in range(1, 13)]
    preserved = overlay.get("preserved", {}) if isinstance(overlay, dict) else {}
    overlay_ok = (
        isinstance(overlay, dict)
        and overlay.get("change_id") == "CHANGE-PORTABILITY-TO-V3-01"
        and overlay.get("status") == "APPROVED_PLAN_REBASELINE_NOT_GATE0_NOT_STAGE_PASS"
        and preserved.get("stage_substep_count") == 6
        and preserved.get("completed_substeps") == 0
        and preserved.get("product_cases") == denominator
        and preserved.get("quality_set_count") == 16
        and preserved.get("preview_reference_count") == 50
        and preserved.get("minimum_gpu_free_mib") == 19047
        and preserved.get("process_scoped_offline_security") is True
        and preserved.get("loopback_allowed") is True
    )
    report.add("scope_overlay.frozen_obligations", overlay_ok,
               "historical portability overlay remains byte-identical with V0=12, S3=6, Q16=16, previews=50, its original 19,047 MiB entry, and local security; current V0 admission is separately governed by the approved 2026-12-08 resource event")
    report.add("scope_overlay.approval_semantics",
               isinstance(decision, dict)
               and decision.get("change_id") == "CHANGE-PORTABILITY-TO-V3-01"
               and decision.get("decision") == "APPROVED_PLAN_REBASELINE_NOT_STAGE_PASS",
               "scope decision record must prove prior user approval")

    formal_route = alignment.get("formal_route_resumption", {}) if alignment else {}
    expected_route = {
        "path": "reports/formal-route-resumption-2026-12-05/coordinate-event.json",
        "sha256": "feb20a6fbdd5a929e2f4c84a821b3ad3228c2a43d2988feaecf1e6e004b5a6e8",
    }
    route_event = load_pinned_json(root, expected_route["path"], expected_route["sha256"], report,
                                   "formal_route.event.sha256", "formal_route.event.readable")
    report.add("fence.source_alignment.formal_route_binding",
               formal_route == expected_route
               and isinstance(route_event, dict)
               and route_event.get("schema") == "lvw.formal-route-resumption-event/1"
               and route_event.get("event_id") == "FORMAL-V0-V1-GOAL-RESUMED-2026-12-05-01"
               and route_event.get("decision") == "RESUME_FROZEN_FORMAL_V0_V1_ROUTE; UPDATE_CURRENT_PROJECTION_ONLY; KEEP_R0_AND_S3_GATES_OPEN",
               "formal route resumption event is hash-bound and names the current V0→V1 target")
    route_evidence = alignment.get("route_decision_evidence", {}) if alignment else {}
    route_adr = route_evidence.get("adr", {})
    route_approval = route_evidence.get("approval", {})
    route_binding_ok = (
        route_evidence.get("change_id") == COMFY_ROUTE_CHANGE_ID
        and route_adr == COMFY_ROUTE_ADR_PIN
        and route_approval == COMFY_ROUTE_APPROVAL_PIN
    )
    report.add(
        "fence.source_alignment.route_evidence_binding",
        route_binding_ok,
        "versioned source rationale binds ADR-25 and the user-approved CHANGE-COMFY-PRIMARY-01 record",
    )
    adr_bytes = read_pinned_bytes(root, COMFY_ROUTE_ADR_PIN["path"], COMFY_ROUTE_ADR_PIN["sha256"],
                                  report, "route_evidence.adr.sha256")
    approval = load_pinned_json(root, COMFY_ROUTE_APPROVAL_PIN["path"], COMFY_ROUTE_APPROVAL_PIN["sha256"],
                                report, "route_evidence.approval.sha256", "route_evidence.approval.readable")
    try:
        adr_text = adr_bytes.decode("utf-8") if adr_bytes is not None else None
    except UnicodeDecodeError:
        adr_text = None
    adr_ok = adr_bytes is not None
    approval_ok = approval is not None
    report.add(
        "route_evidence.approval_semantics",
        approval_ok and isinstance(approval, dict)
        and approval.get("change_id") == COMFY_ROUTE_CHANGE_ID
        and approval.get("status") == "USER_APPROVED_PRODUCT_ROUTE"
        and approval.get("authority") == COMFY_ROUTE_ADR_PIN["path"],
        "route approval record identifies the approved change and ADR authority",
    )
    route_approval_change = approval.get("change_id") if isinstance(approval, dict) else None
    report.add(
        "route_evidence.adr_semantics",
        adr_ok and isinstance(adr_text, str)
        and "CHANGE-COMFY-PRIMARY-01" in adr_text
        and "用户已批准产品路线变更" in adr_text
        and "V3：单列Ollama兼容增量" in adr_text
        and route_approval_change == COMFY_ROUTE_CHANGE_ID,
        "ADR-25 explicitly records the approved V1 ComfyUI route and V3 Ollama compatibility scope",
    )
    mismatched = []
    if not isinstance(aligned_files, dict):
        aligned_files = {}
    for relative in sorted(files):
        expected = aligned_files.get(relative)
        path = root / relative
        if not path.is_file():
            mismatched.append(relative + " (missing)")
            continue
        actual = sha256_file(path)
        if actual != expected:
            mismatched.append("%s (expected %s actual %s)" % (relative, expected, actual))
    report.add(
        "fence.source_files",
        not mismatched,
        "all %d current source hashes match the versioned overlay; old manifest remains separately hash-verified"
        % len(files) if not mismatched else "; ".join(mismatched),
    )

    if payload_bytes is None:
        report.add("fence.payload_files", False, "missing payload manifest")
        return
    entries = []
    try:
        payload_text = payload_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        report.add("fence.payload_files", False, "payload manifest is not UTF-8: %s" % exc)
        return
    for line in payload_text.splitlines():
        if not line.strip():
            continue
        try:
            digest, name = line.split("  ", 1)
        except ValueError:
            report.add("fence.payload_files", False, "malformed payload manifest line: %r" % line)
            return
        entries.append((name.strip(), digest.strip()))
    report.add(
        "fence.payload_file_count",
        len(entries) == PAYLOAD_FENCE_COUNT,
        "expected %d packet payload files, found %d" % (PAYLOAD_FENCE_COUNT, len(entries)),
    )
    bad = []
    for name, digest in entries:
        target = (root / payload_rel).parent / name
        if not target.is_file():
            bad.append(name + " (missing)")
            continue
        actual = sha256_file(target)
        if actual != digest:
            bad.append("%s (expected %s actual %s)" % (name, digest, actual))
    report.add(
        "fence.payload_files",
        not bad,
        "all %d packet payload hashes match" % len(entries) if not bad else "; ".join(bad),
    )


def extract_predicates(tasks: dict, v1plan: dict, execution: dict, report: Report) -> list:
    """Return the three predicate snapshots, recording diagnostics."""
    found = []

    overrides = tasks.get("dependency_gate_overrides")
    if not isinstance(overrides, list):
        report.add("predicate.tasks.container", False, "dependency_gate_overrides is not a list")
        overrides = []
    else:
        report.add("predicate.tasks.container", True, "entries=%d" % len(overrides))
    matching = [item for item in overrides if isinstance(item, dict) and item.get("id") == PREDICATE_ID]
    report.add(
        "predicate.tasks.occurrence",
        len(matching) == 1,
        "predicate id occurrences in plans/tasks.json: %d" % len(matching),
    )
    others = [item.get("id") for item in overrides if isinstance(item, dict) and item.get("id") != PREDICATE_ID]
    report.add(
        "predicate.tasks.no_unsanctioned_alias",
        not others,
        "no additional dependency-gate aliases" if not others else "unsanctioned aliases: %r" % (others,),
    )
    if matching:
        found.append(("tasks", matching[0]))

    for label, document, key in (
        ("v1plan", v1plan, "v1_only_s2_handoff"),
        ("execution", execution, "v1_only_s2_handoff"),
    ):
        value = document.get(key)
        if not isinstance(value, dict):
            report.add("predicate.%s.container" % label, False, "%s is missing %s" % (label, key))
            continue
        report.add("predicate.%s.container" % label, True, key)
        found.append((label, value))

    for label, value in found:
        report.add(
            "predicate.%s.id" % label,
            value.get("id") == PREDICATE_ID,
            "id=%r" % value.get("id"),
        )
    return found


def check_predicate_shape(predicate: dict, report: Report, label: str, pins: dict) -> None:
    report.add(
        "%s.consumer_stage" % label,
        predicate.get("consumer_stage") == CONSUMER_STAGE,
        "consumer_stage=%r (only %s is eligible)" % (predicate.get("consumer_stage"), CONSUMER_STAGE),
    )
    report.add(
        "%s.dependency_stage" % label,
        predicate.get("dependency_stage") == DEPENDENCY_STAGE,
        "dependency_stage=%r (only %s is eligible)" % (predicate.get("dependency_stage"), DEPENDENCY_STAGE),
    )
    report.add(
        "%s.purpose" % label,
        predicate.get("purpose") == PURPOSE,
        "purpose=%r (only %s is eligible)" % (predicate.get("purpose"), PURPOSE),
    )
    report.add(
        "%s.approved_change" % label,
        predicate.get("approved_change") == CHANGE_ID,
        "approved_change=%r" % predicate.get("approved_change"),
    )
    proofs = predicate.get("proofs")
    report.add(
        "%s.proofs_pinned" % label,
        proofs == pins["proofs"],
        "predicate proof hashes match the frozen owner pins"
        if proofs == pins["proofs"]
        else "predicate proof hashes differ from the frozen owner pins",
    )
    report.add(
        "%s.historical_s2_projection" % label,
        predicate.get("historical_s2_required_state") == HISTORICAL_S2_PROJECTION,
        "historical_s2_required_state=%r (must stay 7/8 with native human PENDING)"
        % (predicate.get("historical_s2_required_state"),),
    )
    report.add(
        "%s.s2_machine_candidate" % label,
        predicate.get("s2_machine_candidate") == S2_MACHINE_CANDIDATE,
        "s2_machine_candidate=%r" % predicate.get("s2_machine_candidate"),
    )
    report.add(
        "%s.unified_human_candidate" % label,
        predicate.get("unified_human_candidate") == UM_HUMAN_CANDIDATE,
        "unified_human_candidate=%r" % predicate.get("unified_human_candidate"),
    )
    report.add(
        "%s.required_s2_case_ids" % label,
        tuple(predicate.get("required_s2_case_ids") or ()) == REQUIRED_S2_CASE_IDS,
        "required_s2_case_ids=%r" % (predicate.get("required_s2_case_ids"),),
    )
    report.add(
        "%s.required_unified_case_ids" % label,
        tuple(predicate.get("required_unified_case_ids") or ()) == REQUIRED_UM_CASE_IDS,
        "required_unified_case_ids=%r" % (predicate.get("required_unified_case_ids"),),
    )
    for flag, expected in PREDICATE_FLAGS.items():
        report.add(
            "%s.flag.%s" % (label, flag),
            predicate.get(flag) == expected,
            "%s=%r (expected %r)" % (flag, predicate.get(flag), expected),
        )


def check_scope_approval(root: Path, pins: dict, report: Report) -> None:
    approval_pin = pins["proofs"]["scope_approval"]
    request_pin = pins["proofs"]["scope_request"]
    check_file_hash(root, approval_pin["path"], approval_pin["sha256"], report, "approval.sha256")
    check_file_hash(root, request_pin["path"], request_pin["sha256"], report, "request.sha256")
    check_file_hash(
        root, pins["decision"]["path"], pins["decision"]["sha256"], report, "decision.sha256"
    )

    approval = load_json(root, approval_pin["path"], report, "approval")
    request = load_json(root, request_pin["path"], report, "request")
    decision = load_json(root, pins["decision"]["path"], report, "decision")
    if approval is None or request is None or decision is None:
        return

    report.add(
        "approval.id",
        approval.get("id") == CHANGE_ID,
        "id=%r (expected %s)" % (approval.get("id"), CHANGE_ID),
    )
    report.add(
        "approval.decision",
        approval.get("decision") == "APPROVED",
        "decision=%r (expected APPROVED)" % approval.get("decision"),
    )
    report.add(
        "approval.scope",
        approval.get("scope") == "V1_DEVELOPMENT_HANDOFF_ONLY",
        "scope=%r" % approval.get("scope"),
    )
    report.add(
        "approval.request_path",
        approval.get("request") == request_pin["path"],
        "request=%r" % approval.get("request"),
    )
    report.add(
        "approval.binds_exact_request",
        approval.get("request_sha256") == request_pin["sha256"],
        "approval.request_sha256=%r (expected %s)" % (approval.get("request_sha256"), request_pin["sha256"]),
    )
    report.add(
        "request.id",
        request.get("id") == CHANGE_ID,
        "id=%r (expected %s)" % (request.get("id"), CHANGE_ID),
    )
    report.add(
        "approval.historical_s2_not_signed",
        approval.get("historical_s2_native_human_approved") is False
        and approval.get("historical_s2_completed_substeps") == 7,
        "historical_s2_native_human_approved=%r completed_substeps=%r (must stay False/7)"
        % (approval.get("historical_s2_native_human_approved"), approval.get("historical_s2_completed_substeps")),
    )
    report.add(
        "approval.no_scope_expansion",
        approval.get("full_v1_approved") is False
        and approval.get("release_approved") is False
        and approval.get("runtime_authority_changed") is False,
        "full_v1_approved=%r release_approved=%r runtime_authority_changed=%r"
        % (
            approval.get("full_v1_approved"),
            approval.get("release_approved"),
            approval.get("runtime_authority_changed"),
        ),
    )
    report.add(
        "decision.applied_to_readiness_only",
        decision.get("decision") == "APPROVED_APPLIED_TO_READINESS_ONLY"
        and decision.get("predicate_id") == PREDICATE_ID
        and decision.get("request_sha256") == request_pin["sha256"]
        and decision.get("product_gate0") is False
        and decision.get("product_runtime_started") is False,
        "decision=%r predicate_id=%r product_gate0=%r product_runtime_started=%r"
        % (
            decision.get("decision"),
            decision.get("predicate_id"),
            decision.get("product_gate0"),
            decision.get("product_runtime_started"),
        ),
    )


def check_s2_machine(root: Path, pins: dict, report: Report) -> None:
    pin = pins["proofs"]["s2_machine"]
    check_file_hash(root, pin["path"], pin["sha256"], report, "evidence.s2_machine.sha256")
    receipt = load_json(root, pin["path"], report, "evidence.s2_machine")
    if receipt is None:
        return
    report.add(
        "evidence.s2_machine.candidate",
        receipt.get("candidate_sha") == S2_MACHINE_CANDIDATE,
        "candidate_sha=%r (expected %s)" % (receipt.get("candidate_sha"), S2_MACHINE_CANDIDATE),
    )
    cases = receipt.get("cases")
    if not isinstance(cases, dict):
        report.add("evidence.s2_machine.cases", False, "receipt has no cases object")
    else:
        report.add(
            "evidence.s2_machine.case_set",
            set(cases) == set(REQUIRED_S2_CASE_IDS),
            "case ids=%r (expected exactly the nine required ids)"
            % sorted(cases),
        )
        report.add(
            "evidence.s2_machine.case_status",
            all(cases.get(case) == "PASS" for case in REQUIRED_S2_CASE_IDS),
            "every required case must be PASS",
        )
    counts = receipt.get("test_counts") if isinstance(receipt.get("test_counts"), dict) else {}
    report.add(
        "evidence.s2_machine.counts",
        counts.get("PASS") == 9
        and counts.get("FAIL") == 0
        and counts.get("BLOCKED") == 0
        and counts.get("NOT_RUN") == 0
        and counts.get("fixed") == 9,
        "test_counts=%r (expected 9 PASS / 0 others)" % (counts,),
    )
    report.add(
        "evidence.s2_machine.no_stage_pass",
        receipt.get("stage_pass_claim") is False,
        "stage_pass_claim=%r" % receipt.get("stage_pass_claim"),
    )


def check_s2_independent(root: Path, pins: dict, report: Report) -> None:
    pin = pins["proofs"]["s2_independent"]
    check_file_hash(root, pin["path"], pin["sha256"], report, "evidence.s2_independent.sha256")
    review = load_json(root, pin["path"], report, "evidence.s2_independent")
    if review is None:
        return
    report.add(
        "evidence.s2_independent.candidate",
        review.get("candidate_sha") == S2_MACHINE_CANDIDATE,
        "candidate_sha=%r (expected %s)" % (review.get("candidate_sha"), S2_MACHINE_CANDIDATE),
    )
    report.add(
        "evidence.s2_independent.nine_of_nine",
        review.get("cumulative_pass") == 9 and review.get("cumulative_fixed_cases") == 9,
        "cumulative_pass=%r cumulative_fixed_cases=%r (expected 9/9)"
        % (review.get("cumulative_pass"), review.get("cumulative_fixed_cases")),
    )
    findings = review.get("findings") if isinstance(review.get("findings"), dict) else {}
    report.add(
        "evidence.s2_independent.no_fatal_or_major",
        findings.get("Fatal") == 0 and findings.get("Major") == 0,
        "findings=%r (Fatal and Major must be 0)" % (findings,),
    )
    report.add(
        "evidence.s2_independent.isolated_read_only",
        review.get("context_isolated") is True and review.get("read_only") is True,
        "context_isolated=%r read_only=%r" % (review.get("context_isolated"), review.get("read_only")),
    )
    report.add(
        "evidence.s2_independent.human_signoff_still_absent",
        review.get("human_signoff") is None,
        "human_signoff=%r (historical S2 native human signature stays absent)" % review.get("human_signoff"),
    )
    report.add(
        "evidence.s2_independent.no_stage_pass",
        review.get("stage_pass_claim") is False,
        "stage_pass_claim=%r" % review.get("stage_pass_claim"),
    )


def check_unified_media(root: Path, pins: dict, report: Report) -> None:
    human_pin = pins["proofs"]["unified_human"]
    coverage_pin = pins["proofs"]["unified_coverage"]
    check_file_hash(root, human_pin["path"], human_pin["sha256"], report, "evidence.um_human.sha256")
    check_file_hash(root, coverage_pin["path"], coverage_pin["sha256"], report, "evidence.um_coverage.sha256")
    signoff = load_json(root, human_pin["path"], report, "evidence.um_human")
    coverage = load_json(root, coverage_pin["path"], report, "evidence.um_coverage")
    if signoff is None or coverage is None:
        return
    report.add(
        "evidence.um_human.approved",
        signoff.get("decision") == "APPROVED" and signoff.get("signer_role") == "project_owner",
        "decision=%r signer_role=%r" % (signoff.get("decision"), signoff.get("signer_role")),
    )
    report.add(
        "evidence.um_human.candidate",
        signoff.get("product_candidate") == UM_HUMAN_CANDIDATE,
        "product_candidate=%r (expected %s)" % (signoff.get("product_candidate"), UM_HUMAN_CANDIDATE),
    )
    report.add(
        "evidence.um_human.slice",
        signoff.get("slice_id") == "UNIFIED_MEDIA_EARLY",
        "slice_id=%r" % signoff.get("slice_id"),
    )
    report.add(
        "evidence.um_coverage.candidate",
        coverage.get("candidate_sha") == UM_HUMAN_CANDIDATE,
        "candidate_sha=%r (expected %s)" % (coverage.get("candidate_sha"), UM_HUMAN_CANDIDATE),
    )
    report.add(
        "evidence.um_coverage.fixed_denominator",
        coverage.get("fixed_denominator") == 10,
        "fixed_denominator=%r (expected 10)" % coverage.get("fixed_denominator"),
    )
    rows = coverage.get("rows")
    if not isinstance(rows, list):
        report.add("evidence.um_coverage.rows", False, "coverage has no rows list")
        return
    by_id = {}
    for row in rows:
        if isinstance(row, dict) and isinstance(row.get("id"), str):
            by_id[row["id"]] = row
    report.add(
        "evidence.um_coverage.case_set",
        set(by_id) == set(REQUIRED_UM_CASE_IDS),
        "coverage case ids=%r (expected exactly UM-01..UM-10)" % sorted(by_id),
    )
    report.add(
        "evidence.um_coverage.all_pass",
        all(by_id.get(case, {}).get("status") == "PASS" for case in REQUIRED_UM_CASE_IDS),
        "every UM case must be PASS",
    )
    independent = load_json(root, UM_INDEPENDENT_REL, report, "evidence.um_independent")
    if independent is not None:
        report.add(
            "evidence.um_independent.informational",
            independent.get("candidate_sha") == UM_HUMAN_CANDIDATE
            and independent.get("stage_pass_claim") is False,
            "decision=%r candidate_sha=%r"
            % (independent.get("decision"), independent.get("candidate_sha")),
        )


def check_capability_map(root: Path, pins: dict, report: Report) -> None:
    pin = pins["proofs"]["capability_map"]
    check_file_hash(root, pin["path"], pin["sha256"], report, "map.sha256")
    capability = load_json(root, pin["path"], report, "map")
    if capability is None:
        return
    report.add(
        "map.status",
        capability.get("status") == "FROZEN_READINESS_MAPPING_ONLY",
        "status=%r" % capability.get("status"),
    )
    report.add(
        "map.new_s3_cases",
        tuple(capability.get("required_new_s3_cases") or ()) == NEW_S3_CASE_IDS,
        "required_new_s3_cases=%r (install/rollback + image + video quality duties)"
        % (capability.get("required_new_s3_cases"),),
    )
    report.add(
        "map.cumulative_cases",
        tuple(capability.get("all_s3_cumulative_cases") or ()) == ALL_S3_CASE_IDS,
        "all_s3_cumulative_cases=%r (expected the full twelve)" % (capability.get("all_s3_cumulative_cases"),),
    )
    mapping = capability.get("mapping")
    if not isinstance(mapping, list) or not mapping:
        report.add("map.mapping_entries", False, "mapping must be a non-empty list")
    else:
        report.add("map.mapping_entries", True, "capability groups=%d" % len(mapping))
        complete = all(
            isinstance(entry, dict)
            and entry.get("capability")
            and isinstance(entry.get("old_cases"), list)
            and isinstance(entry.get("current_cases"), list)
            and entry.get("scope")
            for entry in mapping
        )
        report.add("map.mapping_entries_wellformed", complete, "each group needs capability/old_cases/current_cases/scope")
    report.add(
        "map.no_inherited_quality",
        capability.get("quality_coverage_inherited") is False
        and capability.get("future_candidate_results_inherited") is False,
        "quality_coverage_inherited=%r future_candidate_results_inherited=%r"
        % (capability.get("quality_coverage_inherited"), capability.get("future_candidate_results_inherited")),
    )
    report.add(
        "map.historical_s2_not_signed",
        capability.get("historical_s2_signed") is False,
        "historical_s2_signed=%r" % capability.get("historical_s2_signed"),
    )
    report.add(
        "map.product_gate0_false",
        capability.get("product_gate0") is False,
        "product_gate0=%r" % capability.get("product_gate0"),
    )


def check_stage_packet(root: Path, pins: dict, report: Report) -> None:
    control = load_json(root, PACKET_REL + "/stage-control.json", report, "packet.stage_control")
    if control is None:
        return
    report.add(
        "packet.stage_control.predicate",
        control.get("dependency_predicate") == PREDICATE_ID,
        "dependency_predicate=%r" % control.get("dependency_predicate"),
    )
    report.add(
        "packet.stage_control.preparation_only",
        control.get("product_execution_authorized") is False
        and control.get("stage_pass_forbidden") is True
        and str(control.get("state", "")).startswith("FROZEN_PREPARATION_ONLY"),
        "state=%r product_execution_authorized=%r stage_pass_forbidden=%r"
        % (control.get("state"), control.get("product_execution_authorized"), control.get("stage_pass_forbidden")),
    )
    workpacks = control.get("workpacks")
    commands = []
    if isinstance(workpacks, list):
        for workpack in workpacks:
            if isinstance(workpack, dict) and isinstance(workpack.get("commands"), list):
                commands.extend(str(item) for item in workpack["commands"])
    report.add(
        "packet.stage_control.commands",
        "python3 -B tools/verify_s3_handoff.py" in commands
        and "python3 -B -m pytest tools/test_verify_s3_handoff.py tools/test_s3_asset_inventory.py -q" in commands,
        "frozen workpack commands: %r" % (commands,),
    )


def _observed_s2_projection(execution: dict) -> dict:
    """Read the observed old-S2 projection without asserting any expected value.

    Every defect fails closed: a missing, duplicated or malformed stage entry
    yields ``None`` for every field, never the declared 7/8 expectation.
    """
    observed = {"completed_substeps": None, "total_substeps": None, "human_signoff": None}
    if not isinstance(execution, dict):
        return observed
    outline = execution.get("development_outline")
    if not isinstance(outline, list):
        return observed
    entries = [
        item
        for item in outline
        if isinstance(item, dict) and item.get("stage_id") == "V0-S2"
    ]
    if len(entries) != 1:
        return observed
    entry = entries[0]
    observed["completed_substeps"] = entry.get("completed_substeps")
    observed["total_substeps"] = entry.get("total_substeps")
    observed["human_signoff"] = entry.get("human_signoff")
    return observed


def check_actual_s2_projection(execution: dict, report: Report) -> dict:
    """Check the current S2 projection and preserve its historical handoff snapshot."""
    execution = execution if isinstance(execution, dict) else {}
    first_check = len(report.checks)
    observed = _observed_s2_projection(execution)
    outline = execution.get("development_outline")
    report.add("actual.outline.container", isinstance(outline, list), "development_outline is %s" % type(outline).__name__)
    entries = [item for item in outline or [] if isinstance(item, dict) and item.get("stage_id") == "V0-S2"]
    report.add("actual.outline.v0_s2_occurrence", len(entries) == 1, "V0-S2 entries=%d (expected exactly one)" % len(entries))
    entry = entries[0] if len(entries) == 1 else {}
    completed = entry.get("completed_substeps")
    total = entry.get("total_substeps")
    report.add("actual.outline.completed_substeps", type(completed) is int and completed == 8,
               "current completed_substeps=%r (expected integer 8)" % (completed,))
    report.add("actual.outline.total_substeps", type(total) is int and total == 8,
               "current total_substeps=%r (expected integer 8)" % (total,))
    report.add("actual.outline.human_signoff", entry.get("human_signoff") == "APPROVED_SCOPE_LIMITED",
               "current human_signoff=%r (expected APPROVED_SCOPE_LIMITED)" % entry.get("human_signoff"))
    substeps = entry.get("substeps")
    report.add("actual.outline.substeps_container", isinstance(substeps, list), "substeps is %s" % type(substeps).__name__)
    substeps = substeps if isinstance(substeps, list) else []
    report.add("actual.outline.substep_count", len(substeps) == 8, "current substep count=%d (expected 8)" % len(substeps))
    statuses = [item.get("status") for item in substeps if isinstance(item, dict)]
    report.add("actual.outline.substep_status_vocabulary", len(statuses) == len(substeps) and all(x == "DONE" for x in statuses),
               "all current S2 substeps must be DONE; statuses=%r" % statuses)
    done = [item for item in substeps if isinstance(item, dict) and item.get("status") == "DONE"]
    report.add("actual.outline.done_count", len(done) == 8, "DONE substeps=%d (expected 8)" % len(done))
    report.add("actual.outline.pending_count", not any(isinstance(item, dict) and item.get("status") == "PENDING" for item in substeps),
               "no current S2 substep remains PENDING")
    report.add("actual.outline.done_substep_evidence", len(done) == 8 and all(isinstance(item.get("evidence"), str) and item.get("evidence") for item in done),
               "every completed current S2 substep carries evidence")
    human = [item for item in substeps if isinstance(item, dict) and item.get("name") == EXPECTED_S2_HUMAN_SUBSTEP_NAME]
    report.add("actual.outline.human_substep_present", len(human) == 1, "current human substep count=%d" % len(human))
    human_step = human[0] if len(human) == 1 else {}
    report.add("actual.outline.human_substep_done", human_step.get("status") == "DONE",
               "current human substep status=%r (expected DONE)" % human_step.get("status"))
    report.add("actual.outline.human_substep_evidence", human_step.get("evidence") == S2_CURRENT_EVENT_REL,
               "current human substep evidence=%r" % human_step.get("evidence"))

    old_state = execution.get("v1_only_s2_handoff", {}).get("historical_s2_required_state", {})
    report.add("actual.historical_s2_projection", old_state == HISTORICAL_S2_PROJECTION,
               "approved handoff snapshot remains 7/8 WAIT_HUMAN; observed=%r" % old_state)
    coordinate = execution.get("historical_s2_coordinate")
    report.add("actual.historical_s2_coordinate.container", isinstance(coordinate, dict), "historical_s2_coordinate is %s" % type(coordinate).__name__)
    coordinate = coordinate if isinstance(coordinate, dict) else {}
    for field, expected in EXPECTED_HISTORICAL_S2_COORDINATE.items():
        report.add("actual.historical_s2_coordinate." + field, coordinate.get(field) == expected,
                   "%s=%r (retained historical value %r)" % (field, coordinate.get(field), expected))
    report.add("actual.historical_s2_coordinate.exact_keys", set(coordinate) == set(EXPECTED_HISTORICAL_S2_COORDINATE),
               "historical coordinate keys=%r" % sorted(coordinate))

    failed = [item for item in report.checks[first_check:] if not item["passed"]]
    return {"projection": observed, "coordinate": coordinate, "ok": not failed}


def check_current_s2_signoff_event(root: Path, execution: dict, report: Report) -> dict:
    """Verify the appended scoped signoff/Git-sync event and its evidence."""
    event = load_pinned_json(root, S2_CURRENT_EVENT_REL, S2_CURRENT_EVENT_SHA256, report,
                             "current_event.file_sha256", "current_event.readable")
    if event is None:
        # Do not follow a path or consume claims from bytes that failed their
        # immutable event pin. The same byte buffer was parsed only after it
        # matched the pin, preventing a hash/read replacement window.
        report.add("current_event.untrusted_event_not_followed", False,
                   "missing, unreadable, malformed or hash-mismatched event; all event-controlled references were ignored")
        return {"event": None, "ok": False}
    expected_event_keys = {
        "schema_version", "event_id", "recorded_at", "kind", "stage_id", "workpack_id",
        "decision", "product_candidate_sha", "current_projection", "signoff_record",
        "approved_scope", "accepted_limitation", "does_not_approve", "historical_snapshot_preserved",
        "git_sync", "execution_effect",
    }
    report.add("current_event.exact_keys", set(event) == expected_event_keys,
               "current event has only the pinned scope and no unreviewed claims")
    report.add("current_event.identity", event.get("schema_version") == "lvw.s2-current-signoff-event/1"
               and event.get("event_id") == "V0-S2-CURRENT-HUMAN-SIGNOFF-GIT-SYNC-2026-12-02"
               and event.get("kind") == "SCOPED_HUMAN_ACCEPTANCE_AND_GIT_SYNC"
               and event.get("stage_id") == "V0-S2" and event.get("workpack_id") == "WP-S2-06"
               and event.get("decision") == "APPROVED", "current signoff event identity")
    report.add("current_event.projection", event.get("current_projection") == {
        "completed_substeps": 8, "total_substeps": 8, "human_signoff": "APPROVED",
        "status": "CURRENT_SCOPE_LIMITED_S2_SIGNOFF_AND_GIT_SYNC_COMPLETE"}, "current 8/8 scoped event projection")
    report.add("current_event.candidate", event.get("product_candidate_sha") == S2_MACHINE_CANDIDATE,
               "product candidate=%r" % event.get("product_candidate_sha"))
    ref = event.get("signoff_record", {})
    expected_signoff_ref = {
        "path": "reports/v0-s2/full-v0-auto-08/human-signoff-2026-12-02.json",
        "sha256": "87f79abba69438f0582b2ce8ee7c3beab5509738d6eec2de44996f6ebb989787",
    }
    signoff_ref_ok = ref == expected_signoff_ref
    report.add("current_event.signoff_reference_exact",
               signoff_ref_ok,
               "only the fixed human signoff path and digest may be read")
    signoff = load_pinned_json(
        root, expected_signoff_ref["path"], expected_signoff_ref["sha256"], report,
        "current_event.signoff_record_hash", "current_event.signoff_record_readable",
    ) if signoff_ref_ok else None
    signoff_ok = signoff_ref_ok and signoff is not None
    report.add("current_event.signoff_record", signoff_ok
               and ref.get("path") == "reports/v0-s2/full-v0-auto-08/human-signoff-2026-12-02.json"
               and isinstance(signoff, dict) and signoff.get("record_id") == "V0-S2-HUMAN-SIGNOFF-2026-12-02"
               and signoff.get("decision") == "APPROVED" and signoff.get("candidate_sha") == S2_MACHINE_CANDIDATE
               and signoff.get("stage_id") == "V0-S2"
               and "model recognition quality as complete or mature" in signoff.get("does_not_approve", []),
               "signoff file hash/candidate/decision/scope limitation")
    report.add("current_event.scope", event.get("approved_scope") == [
        "front-end page interaction experience", "short-video workflow interaction and manual editing experience"]
        and event.get("accepted_limitation", "").startswith("Recognition quality")
        and event.get("does_not_approve") == ["V0-S3 or V0.2", "complete V1", "production release", "model recognition quality as complete or mature"],
        "limited human scope; S3/V0.2/full V1/release remain unapproved")
    sync = event.get("git_sync", {})
    expected_sync = {"status": "SYNCED", "branch": "main", "signoff_commit": "1433d65d489b2613481e842dcb183cda33903cd1",
                     "head": "1433d65d489b2613481e842dcb183cda33903cd1", "origin_main": "1433d65d489b2613481e842dcb183cda33903cd1",
                     "signoff_record_tracked_in_commit": True, "product_candidate_is_ancestor_of_head": True}
    report.add("current_event.git_sync", sync == expected_sync, "Git synchronization event matches the observed main/origin commit")
    if root.resolve() == ROOT.resolve():
        commit = expected_sync["signoff_commit"]
        sync_rel = "reports/v0-s2/full-v0-auto-08/human-signoff-2026-12-02.json"
        top = subprocess.run(["git", "-C", str(root), "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True, check=False)
        git_relative_record = None
        if top.returncode == 0:
            try:
                git_relative_record = str((root.resolve() / sync_rel).relative_to(Path(top.stdout.strip()).resolve()))
            except ValueError:
                git_relative_record = None
        checks = [
            subprocess.run(["git", "-C", str(root), "merge-base", "--is-ancestor", S2_MACHINE_CANDIDATE, commit],
                           capture_output=True, check=False).returncode == 0,
            subprocess.run(["git", "-C", str(root), "merge-base", "--is-ancestor", commit, "HEAD"],
                           capture_output=True, check=False).returncode == 0,
            subprocess.run(["git", "-C", str(root), "merge-base", "--is-ancestor", commit, "refs/remotes/origin/main"],
                           capture_output=True, check=False).returncode == 0,
            subprocess.run(["git", "-C", str(root), "cat-file", "-e", commit + ":" + str(git_relative_record)],
                           capture_output=True, check=False).returncode == 0,
        ]
        blob_sha = git_blob_sha256(root, commit, str(git_relative_record)) if git_relative_record else None
        blob_matches = blob_sha == expected_signoff_ref["sha256"]
        checks.append(blob_matches)
        report.add("current_event.git_sync_live_history", all(checks),
                   "signoff commit contains the exact pinned signed-record bytes and is reachable from current HEAD and origin/main")
    else:
        report.add("current_event.git_sync_live_history", True,
                   "not applicable to synthetic fixture; event identity remains hash-bound")
    ref = execution.get("s2_current_signoff_event", {}) if isinstance(execution, dict) else {}
    expected_binding = {
        "event": S2_CURRENT_EVENT_REL,
        "event_sha256": S2_CURRENT_EVENT_SHA256,
        "historical_snapshot_unchanged": True,
        "historical_snapshot": "7/8 WAIT_HUMAN as captured by CHANGE-V1-S2-HANDOFF-01 on 2026-11-11",
        "current_projection": "8/8 scoped human signoff and Git sync complete",
        "recognition_quality_claim": "NOT_ACCEPTED_AS_COMPLETE",
    }
    report.add("current_event.execution_binding", ref == expected_binding,
               "execution-control binds the new event separately from the historical snapshot")
    current_event_checks = [c for c in report.checks if c["id"].startswith("current_event.")]
    return {"event": event, "ok": all(c["passed"] for c in current_event_checks)}

def evaluate(root: Path = None, pins: dict = None) -> dict:
    """Evaluate the handoff predicate under ``root``.

    ``pins`` defaults to the frozen owner pins.  Tests may inject a different
    pin mapping; such a run is explicitly labelled non-authority.
    """
    root = Path(root) if root is not None else ROOT
    pins = pins if pins is not None else PRODUCTION_PINS
    report = Report()

    check_source_fence(root, pins, report)
    check_stage_packet(root, pins, report)

    tasks = load_json(root, "plans/tasks.json", report, "plans.tasks")
    v1plan = load_json(root, "plans/v1-revised-plan.json", report, "plans.v1plan")
    execution = load_json(root, "plans/execution-control.json", report, "plans.execution")
    if tasks is not None and v1plan is not None and execution is not None:
        found = extract_predicates(tasks, v1plan, execution, report)
        if len(found) == 3:
            report.add(
                "predicate.equality",
                found[0][1] == found[1][1] == found[2][1],
                "the predicate snapshot must be identical in tasks.json, v1-revised-plan.json "
                "and execution-control.json",
            )
            for label, predicate in found:
                check_predicate_shape(predicate, report, "predicate." + label, pins)

    check_scope_approval(root, pins, report)
    check_s2_machine(root, pins, report)
    check_s2_independent(root, pins, report)
    check_unified_media(root, pins, report)
    check_capability_map(root, pins, report)

    # The current S2 event is distinct from the immutable 2026-11-11 snapshot.
    actual = check_actual_s2_projection(execution if execution is not None else {}, report)
    current_s2_event = check_current_s2_signoff_event(
        root, execution if execution is not None else {}, report
    )
    observed_projection = actual["projection"]

    failed = report.failed
    canonical = root.resolve() == ROOT.resolve()
    overridden = pins != PRODUCTION_PINS
    if not canonical and overridden:
        authority = "FIXTURE_NON_AUTHORITY_COPY_AND_PIN_OVERRIDE"
    elif not canonical:
        authority = "FIXTURE_NON_AUTHORITY_COPY"
    elif overridden:
        authority = "FIXTURE_NON_AUTHORITY_PIN_OVERRIDE"
    else:
        authority = "AUTHORITATIVE"

    result = {
        "kind": "S3_V1_HANDOFF_READINESS_VALIDATION",
        "scope": "HANDOFF_READINESS_ONLY",
        "authority": authority,
        "evaluated_root_is_canonical": canonical,
        "pins_overridden": overridden,
        "predicate_id": PREDICATE_ID,
        "approved_change": CHANGE_ID,
        "eligible_edge": {
            "consumer_stage": CONSUMER_STAGE,
            "dependency_stage": DEPENDENCY_STAGE,
            "purpose": PURPOSE,
        },
        "historical_s2_projection": dict(HISTORICAL_S2_PROJECTION),
        "current_s2_projection": dict(observed_projection),
        "historical_s2_declared_expected_state": dict(HISTORICAL_S2_PROJECTION),
        "current_s2_signoff_event": current_s2_event.get("event"),
        "historical_s2_projection_source": "plans/execution-control.json#/v1_only_s2_handoff/historical_s2_required_state",
        "historical_s2_coordinate_observed": actual["coordinate"],
        "product_gate0": False,
        "stage_pass_claim": False,
        "product_execution_authorized": False,
        "authorizes_model_execution": False,
        "authorizes_any_other_stage": False,
        "execution_coordinates_frozen": False,
        "historical_s2_coordinate_snapshot_enforced": True,
        "notes": [
            "HANDOFF_READINESS_ONLY: this validator proves the approved V1-only dependency predicate only.",
            "It never authorises model execution, product Gate0, a Stage PASS or any other dependency edge.",
            "The current S2 projection and signoff event are read from plans/execution-control.json and the appended event record.",
            "The historical 7/8 WAIT_HUMAN handoff snapshot remains immutable and is reported separately from the current 8/8 scoped signoff.",
            "The mutable live coordinate (coordinate / current_blocking_gate / updated_at) stays free to advance.",
            "The retained historical_s2_coordinate snapshot must stay V0-S2 / WP-S2-06 / "
            "GATE5_HUMAN_EXPERIENCE_SIGNOFF / WAIT_HUMAN.",
        ]
        + (
            [
                "Observed current V0-S2 projection: 8/8 with scope-limited human signoff; "
                "the historical handoff snapshot remains 7/8 and PENDING."
            ]
            if actual["ok"]
            else [
                "Observed current V0-S2 projection in plans/execution-control.json does NOT match "
                "the declared expectation; see the failed actual.* checks (no 7/8 is asserted here)."
            ]
        ),
        "summary": {
            "checks": len(report.checks),
            "passed": len(report.checks) - len(failed),
            "failed": len(failed),
        },
        "checks": report.checks,
    }
    result["decision"] = "HANDOFF_READINESS_VERIFIED" if not failed else "HANDOFF_READINESS_REJECTED"
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate the approved V1-only S2->S3 handoff predicate (readiness only)."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=ROOT,
        help="LVW package root to validate (default: the directory holding tools/)",
    )
    args = parser.parse_args(argv)
    result = evaluate(args.root)
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=False))
    if result["decision"] != "HANDOFF_READINESS_VERIFIED":
        for item in result["checks"]:
            if not item["passed"]:
                print("FAIL %s: %s" % (item["id"], item["detail"]), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
