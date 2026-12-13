#!/usr/bin/env python3
"""Tests for tools/verify_s3_handoff.py (V0-S3 preparation, ADR-14).

Every negative test builds a *synthetic* package tree under pytest's
``tmp_path`` by copying the frozen authority files and then mutating only that
copy.  The canonical plans, packets and evidence in this repository are never
written to.

The positive test runs against the real repository tree and asserts the real
owner proof, so a broken authority file is a test failure, not a silent pass.

The ``actual.*`` regressions mutate ONLY the live old-S2 projection carried by
``plans/execution-control.json`` (``development_outline`` entry ``V0-S2`` and
the retained ``historical_s2_coordinate`` snapshot).  Every frozen proof file,
the declared predicate snapshot and the owner approval record stay byte
identical, so a refusal can only come from the semantic reading of the actual
authority -- never from a generic checksum failure.

Run: python3 -B -m pytest tools/test_verify_s3_handoff.py -q
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import verify_s3_handoff as checker  # noqa: E402

PACKET_REL = ".agent-governance/stages/V0-S3"
APPROVAL_REL = "reports/v1-next-stage-readiness/change-v1-s2-handoff-01.approval.json"
REQUEST_REL = "reports/v1-next-stage-readiness/change-v1-s2-handoff-01.request.json"
S2_MACHINE_REL = "reports/v0-s2/full-v0-auto-08/receipt.json"
UM_COVERAGE_REL = "reports/unified-media/independent-live-15/coverage.json"
CAPABILITY_MAP_REL = "reports/v0-s3/handoff-capability-map-01.json"
EXECUTION_REL = "plans/execution-control.json"
TASKS_REL = "plans/tasks.json"
V1PLAN_REL = "plans/v1-revised-plan.json"


def authority_files() -> list:
    """Every file the checker reads, derived from the frozen packet manifests."""
    files = set(json.loads((ROOT / PACKET_REL / "spec-manifest.json").read_text(encoding="utf-8"))["files"])
    for line in (ROOT / PACKET_REL / "PAYLOAD_MANIFEST.sha256").read_text(encoding="utf-8").splitlines():
        if line.strip():
            files.add(PACKET_REL + "/" + line.split("  ", 1)[1].strip())
    files.add(EXECUTION_REL)
    files.add(PACKET_REL + "/PAYLOAD_MANIFEST.sha256")
    files.add("reports/unified-media/independent-live-15/receipt.json")
    files.add(checker.SOURCE_ALIGNMENT_REL)
    files.add(checker.PREVIOUS_SOURCE_ALIGNMENT_REL)
    files.add(checker.LEGACY_SOURCE_ALIGNMENT_REL)
    files.add(checker.RESOURCE_POLICY_OVERRIDE_REL)
    files.add(checker.S2_CURRENT_EVENT_REL)
    files.add(checker.COMFY_ROUTE_ADR_PIN["path"])
    files.add(checker.COMFY_ROUTE_APPROVAL_PIN["path"])
    files.add("reports/formal-route-resumption-2026-12-05/coordinate-event.json")
    files.add(".agent-governance/stages/V0-S3/overlays/V0-S3-PORTABILITY-DEFERRAL-OVERLAY-01.json")
    files.add("reports/plan-change-portability-v3-2026-12-03/decision-record.json")
    files.add("reports/v0-s2/full-v0-auto-08/human-signoff-2026-12-02.json")
    return sorted(files)


AUTHORITY_FILES = authority_files()


def build_tree(root: Path) -> Path:
    """Copy the frozen authority files into a synthetic package tree."""
    for relative in AUTHORITY_FILES:
        source = ROOT / relative
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    return root


def read_json(root: Path, relative: str):
    return json.loads((root / relative).read_text(encoding="utf-8"))


def write_json(root: Path, relative: str, payload) -> None:
    (root / relative).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def failed_ids(result: dict) -> set:
    return {item["id"] for item in result["checks"] if not item["passed"]}


def evaluate_tree(root: Path) -> dict:
    return checker.evaluate(root)


# Check families that can only fail on a *checksum* or on the frozen proof
# set.  A semantic refusal must leave every one of them green.
CHECKSUM_CHECK_PREFIXES = (
    "fence.",
    "predicate.",
    "approval.",
    "request.",
    "decision.",
    "evidence.",
    "map.",
    "packet.",
    "plans.",
)


def assert_semantically_refused(result: dict, identifier: str) -> set:
    """Assert the run was refused for a semantic reason, not a checksum one."""
    identifiers = failed_ids(result)
    assert result["decision"] == "HANDOFF_READINESS_REJECTED", identifiers
    assert identifier in identifiers, identifiers
    noisy = sorted(
        item for item in identifiers if item.startswith(CHECKSUM_CHECK_PREFIXES)
    )
    assert not noisy, "the refusal must be semantic, but these proof checks failed: %r" % (noisy,)
    return identifiers


def v0_s2_entry(payload: dict) -> dict:
    entries = [
        item
        for item in payload["development_outline"]
        if item.get("stage_id") == "V0-S2"
    ]
    assert len(entries) == 1, entries
    return entries[0]


def human_substep(entry: dict) -> dict:
    steps = [
        step
        for step in entry["substeps"]
        if step.get("name") == "S2 人工签署与Git同步"
    ]
    assert len(steps) == 1, steps
    return steps[0]


# --------------------------------------------------------------------------
# positive owner proof
# --------------------------------------------------------------------------


def test_real_repository_authority_verifies():
    result = checker.evaluate(ROOT)
    assert result["decision"] == "HANDOFF_READINESS_VERIFIED", failed_ids(result)
    assert result["summary"]["failed"] == 0
    assert result["summary"]["checks"] > 50
    assert result["authority"] == "AUTHORITATIVE"


def test_report_states_readiness_only_and_never_a_stage_pass():
    result = checker.evaluate(ROOT)
    assert result["scope"] == "HANDOFF_READINESS_ONLY"
    assert result["product_gate0"] is False
    assert result["stage_pass_claim"] is False
    assert result["product_execution_authorized"] is False
    assert result["authorizes_model_execution"] is False
    assert result["authorizes_any_other_stage"] is False
    assert result["historical_s2_projection"] == {
        "completed_substeps": 7,
        "total_substeps": 8,
        "human_signoff": "PENDING",
    }


def test_public_cli_exits_zero_and_emits_one_json_object():
    process = subprocess.run(
        [sys.executable, "-B", "tools/verify_s3_handoff.py"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert process.returncode == 0, process.stderr
    payload = json.loads(process.stdout)
    assert payload["decision"] == "HANDOFF_READINESS_VERIFIED"
    assert payload["scope"] == "HANDOFF_READINESS_ONLY"
    assert payload["product_gate0"] is False


def test_synthetic_copy_of_the_authority_verifies_and_is_labelled(tmp_path):
    tree = build_tree(tmp_path / "package")
    result = evaluate_tree(tree)
    assert result["decision"] == "HANDOFF_READINESS_VERIFIED", failed_ids(result)
    assert result["authority"] == "FIXTURE_NON_AUTHORITY_COPY"


# --------------------------------------------------------------------------
# the predicate itself
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "field,value",
    [
        ("purpose", "V1_FULL_ACCEPTANCE"),
        ("consumer_stage", "V0-S2"),
        ("dependency_stage", "R1"),
        ("id", "ANY_STAGE_HANDOFF"),
    ],
)
def test_wrong_purpose_consumer_dependency_or_alias_is_rejected(tmp_path, field, value):
    tree = build_tree(tmp_path / "package")
    for relative in (TASKS_REL, V1PLAN_REL, EXECUTION_REL):
        payload = read_json(tree, relative)
        if relative == TASKS_REL:
            payload["dependency_gate_overrides"][0][field] = value
        else:
            payload["v1_only_s2_handoff"][field] = value
        write_json(tree, relative, payload)
    result = evaluate_tree(tree)
    assert result["decision"] == "HANDOFF_READINESS_REJECTED"
    identifiers = failed_ids(result)
    assert any(identifier.endswith("." + field) for identifier in identifiers), identifiers


def test_an_extra_generic_alias_entry_is_rejected(tmp_path):
    tree = build_tree(tmp_path / "package")
    payload = read_json(tree, TASKS_REL)
    alias = dict(payload["dependency_gate_overrides"][0])
    alias["id"] = "GENERIC_V1_HANDOFF"
    payload["dependency_gate_overrides"].append(alias)
    write_json(tree, TASKS_REL, payload)
    result = evaluate_tree(tree)
    assert result["decision"] == "HANDOFF_READINESS_REJECTED"
    assert "predicate.tasks.no_unsanctioned_alias" in failed_ids(result)


def test_predicate_must_be_identical_in_all_three_plans(tmp_path):
    tree = build_tree(tmp_path / "package")
    payload = read_json(tree, EXECUTION_REL)
    payload["v1_only_s2_handoff"]["s2_machine_candidate"] = "0" * 40
    write_json(tree, EXECUTION_REL, payload)
    result = evaluate_tree(tree)
    assert result["decision"] == "HANDOFF_READINESS_REJECTED"
    assert "predicate.equality" in failed_ids(result)


def test_a_shrunk_case_list_is_rejected(tmp_path):
    tree = build_tree(tmp_path / "package")
    for relative in (TASKS_REL, V1PLAN_REL, EXECUTION_REL):
        payload = read_json(tree, relative)
        if relative == TASKS_REL:
            payload["dependency_gate_overrides"][0]["required_s2_case_ids"].remove("V0-A07")
        else:
            payload["v1_only_s2_handoff"]["required_s2_case_ids"].remove("V0-A07")
        write_json(tree, relative, payload)
    result = evaluate_tree(tree)
    assert result["decision"] == "HANDOFF_READINESS_REJECTED"
    assert any(identifier.endswith(".required_s2_case_ids") for identifier in failed_ids(result))


def test_fake_old_s2_signoff_is_rejected(tmp_path):
    tree = build_tree(tmp_path / "package")
    for relative in (TASKS_REL, V1PLAN_REL, EXECUTION_REL):
        payload = read_json(tree, relative)
        if relative == TASKS_REL:
            payload["dependency_gate_overrides"][0]["historical_s2_required_state"] = {
                "completed_substeps": 8,
                "total_substeps": 8,
                "human_signoff": "SIGNED",
            }
        else:
            payload["v1_only_s2_handoff"]["historical_s2_required_state"] = {
                "completed_substeps": 8,
                "total_substeps": 8,
                "human_signoff": "SIGNED",
            }
        write_json(tree, relative, payload)
    result = evaluate_tree(tree)
    assert result["decision"] == "HANDOFF_READINESS_REJECTED"
    assert any(
        identifier.endswith(".historical_s2_projection") for identifier in failed_ids(result)
    )


def test_approval_claiming_an_old_s2_signature_is_rejected(tmp_path):
    tree = build_tree(tmp_path / "package")
    payload = read_json(tree, APPROVAL_REL)
    payload["historical_s2_native_human_approved"] = True
    payload["historical_s2_completed_substeps"] = 8
    write_json(tree, APPROVAL_REL, payload)
    result = evaluate_tree(tree)
    assert result["decision"] == "HANDOFF_READINESS_REJECTED"
    assert "approval.historical_s2_not_signed" in failed_ids(result)


def test_approval_that_does_not_bind_the_exact_request_is_rejected(tmp_path):
    tree = build_tree(tmp_path / "package")
    payload = read_json(tree, APPROVAL_REL)
    payload["request_sha256"] = "0" * 64
    write_json(tree, APPROVAL_REL, payload)
    result = evaluate_tree(tree)
    assert result["decision"] == "HANDOFF_READINESS_REJECTED"
    assert "approval.binds_exact_request" in failed_ids(result)


def test_a_missing_capability_map_is_rejected(tmp_path):
    tree = build_tree(tmp_path / "package")
    (tree / CAPABILITY_MAP_REL).unlink()
    result = evaluate_tree(tree)
    assert result["decision"] == "HANDOFF_READINESS_REJECTED"
    identifiers = failed_ids(result)
    assert "map.sha256" in identifiers
    assert "map.present" in identifiers


def test_a_wrong_machine_candidate_is_rejected(tmp_path):
    tree = build_tree(tmp_path / "package")
    payload = read_json(tree, S2_MACHINE_REL)
    payload["candidate_sha"] = "0" * 40
    write_json(tree, S2_MACHINE_REL, payload)
    result = evaluate_tree(tree)
    assert result["decision"] == "HANDOFF_READINESS_REJECTED"
    assert "evidence.s2_machine.candidate" in failed_ids(result)


def test_a_non_pass_machine_case_is_rejected(tmp_path):
    tree = build_tree(tmp_path / "package")
    payload = read_json(tree, S2_MACHINE_REL)
    payload["cases"]["V0-A03"] = "SKIPPED"
    write_json(tree, S2_MACHINE_REL, payload)
    result = evaluate_tree(tree)
    assert result["decision"] == "HANDOFF_READINESS_REJECTED"
    assert "evidence.s2_machine.case_status" in failed_ids(result)


def test_a_missing_um_case_is_rejected(tmp_path):
    tree = build_tree(tmp_path / "package")
    payload = read_json(tree, UM_COVERAGE_REL)
    payload["rows"] = [row for row in payload["rows"] if row.get("id") != "UM-05"]
    write_json(tree, UM_COVERAGE_REL, payload)
    result = evaluate_tree(tree)
    assert result["decision"] == "HANDOFF_READINESS_REJECTED"
    identifiers = failed_ids(result)
    assert "evidence.um_coverage.case_set" in identifiers
    assert "evidence.um_coverage.all_pass" in identifiers


def test_malformed_json_in_a_plan_is_rejected(tmp_path):
    tree = build_tree(tmp_path / "package")
    (tree / TASKS_REL).write_text("{ this is not json", encoding="utf-8")
    result = evaluate_tree(tree)
    assert result["decision"] == "HANDOFF_READINESS_REJECTED"
    assert "plans.tasks.malformed_json" in failed_ids(result)


def test_a_malformed_payload_manifest_is_rejected(tmp_path):
    tree = build_tree(tmp_path / "package")
    (tree / PACKET_REL / "PAYLOAD_MANIFEST.sha256").write_text("garbage\n", encoding="utf-8")
    result = evaluate_tree(tree)
    assert result["decision"] == "HANDOFF_READINESS_REJECTED"
    assert "fence.payload_files" in failed_ids(result)


def test_a_missing_approval_is_rejected(tmp_path):
    tree = build_tree(tmp_path / "package")
    (tree / APPROVAL_REL).unlink()
    result = evaluate_tree(tree)
    assert result["decision"] == "HANDOFF_READINESS_REJECTED"
    assert "approval.present" in failed_ids(result)


def test_a_tampered_source_fence_file_is_rejected(tmp_path):
    tree = build_tree(tmp_path / "package")
    target = tree / "docs/24_EXECUTION_MASTER_PLAN.md"
    target.write_text(target.read_text(encoding="utf-8") + "\nlocal edit\n", encoding="utf-8")
    result = evaluate_tree(tree)
    assert result["decision"] == "HANDOFF_READINESS_REJECTED"
    assert "fence.source_files" in failed_ids(result)


# --------------------------------------------------------------------------
# what must NOT be frozen
# --------------------------------------------------------------------------


def test_execution_coordinates_may_advance(tmp_path):
    tree = build_tree(tmp_path / "package")
    payload = read_json(tree, EXECUTION_REL)
    payload["coordinate"] = {
        "stage_id": "R1",
        "workpack_id": "WP-R1-U3",
        "gate": "S3_GATE0_INPUTS_AND_EXECUTION_PACKET_READINESS",
        "state": "ADVANCED",
    }
    payload["current_blocking_gate"] = "SOMETHING_ELSE"
    payload["updated_at"] = "2026-12-31"
    write_json(tree, EXECUTION_REL, payload)
    result = evaluate_tree(tree)
    assert result["decision"] == "HANDOFF_READINESS_VERIFIED", failed_ids(result)
    assert result["execution_coordinates_frozen"] is False


@pytest.mark.parametrize(
    "field,value",
    [
        ("stage_id", "V0-S3"),
        ("workpack_id", "WP-S2-07"),
        ("gate", "GATE6_MACHINE_ACCEPTANCE"),
        ("state", "ADVANCED_BY_OWNER"),
    ],
)
def test_the_historical_s2_coordinate_snapshot_must_not_be_rewritten(tmp_path, field, value):
    """Owner re-decision of the former permissive oracle.

    The old oracle asserted that ``historical_s2_coordinate.state`` was free
    to change.  ``historical_s2_coordinate`` is a *retained snapshot* of the
    old S2 coordinate, not a second live coordinate: rewriting it must be
    refused.  The live coordinate stays free -- see
    ``test_execution_coordinates_may_advance`` and
    ``test_the_live_coordinate_may_advance_while_the_historical_snapshot_is_retained``.
    """
    tree = build_tree(tmp_path / "package")
    payload = read_json(tree, EXECUTION_REL)
    payload["historical_s2_coordinate"][field] = value
    write_json(tree, EXECUTION_REL, payload)
    result = evaluate_tree(tree)
    assert_semantically_refused(result, "actual.historical_s2_coordinate.%s" % field)


# --------------------------------------------------------------------------
# the ACTUAL old-S2 projection carried by the live execution authority
#
# Every case below mutates ONLY ``plans/execution-control.json`` in a
# synthetic copy.  Every frozen proof file, the declared predicate snapshot in
# ``plans/tasks.json`` and ``plans/v1-revised-plan.json`` and the owner
# approval record stay byte identical.
# --------------------------------------------------------------------------


def test_the_real_owner_preserves_historical_s2_and_records_current_scoped_signoff():
    result = checker.evaluate(ROOT)
    assert result["decision"] == "HANDOFF_READINESS_VERIFIED", failed_ids(result)
    assert result["historical_s2_projection"] == {
        "completed_substeps": 7,
        "total_substeps": 8,
        "human_signoff": "PENDING",
    }
    assert result["current_s2_projection"] == {
        "completed_substeps": 8,
        "total_substeps": 8,
        "human_signoff": "APPROVED_SCOPE_LIMITED",
    }
    assert result["current_s2_signoff_event"]["event_id"] == "V0-S2-CURRENT-HUMAN-SIGNOFF-GIT-SYNC-2026-12-02"
    assert result["historical_s2_coordinate_observed"] == {
        "stage_id": "V0-S2",
        "workpack_id": "WP-S2-06",
        "gate": "GATE5_HUMAN_EXPERIENCE_SIGNOFF",
        "state": "WAIT_HUMAN",
    }
    assert result["historical_s2_projection_source"] == (
        "plans/execution-control.json#/v1_only_s2_handoff/historical_s2_required_state"
    )


def test_the_live_coordinate_may_advance_while_the_historical_snapshot_is_retained(tmp_path):
    tree = build_tree(tmp_path / "package")
    payload = read_json(tree, EXECUTION_REL)
    payload["coordinate"] = {
        "stage_id": "R1",
        "workpack_id": "WP-R1-U3",
        "gate": "S3_PREP_GUARD_LIVE_OLD_S2_PROJECTION",
        "state": "ADVANCED",
    }
    payload["current_blocking_gate"] = "SOMETHING_ELSE"
    payload["updated_at"] = "2026-12-31"
    write_json(tree, EXECUTION_REL, payload)
    result = evaluate_tree(tree)
    assert result["decision"] == "HANDOFF_READINESS_VERIFIED", failed_ids(result)
    assert result["execution_coordinates_frozen"] is False
    assert result["historical_s2_projection"]["completed_substeps"] == 7
    assert result["historical_s2_coordinate_observed"]["state"] == "WAIT_HUMAN"


def test_actual_outline_current_signoff_missing_is_rejected(tmp_path):
    tree = build_tree(tmp_path / "package")
    payload = read_json(tree, EXECUTION_REL)
    v0_s2_entry(payload)["completed_substeps"] = 7
    write_json(tree, EXECUTION_REL, payload)
    result = evaluate_tree(tree)
    assert_semantically_refused(result, "actual.outline.completed_substeps")
    assert result["current_s2_projection"]["completed_substeps"] == 7
    assert result["historical_s2_projection"]["completed_substeps"] == 7


def test_actual_outline_human_signoff_cannot_be_reset_to_pending(tmp_path):
    tree = build_tree(tmp_path / "package")
    payload = read_json(tree, EXECUTION_REL)
    v0_s2_entry(payload)["human_signoff"] = "PENDING"
    write_json(tree, EXECUTION_REL, payload)
    result = evaluate_tree(tree)
    assert_semantically_refused(result, "actual.outline.human_signoff")
    assert result["current_s2_projection"]["human_signoff"] == "PENDING"


def test_actual_outline_current_human_substep_cannot_be_reset_to_pending(tmp_path):
    tree = build_tree(tmp_path / "package")
    payload = read_json(tree, EXECUTION_REL)
    human_substep(v0_s2_entry(payload))["status"] = "PENDING"
    write_json(tree, EXECUTION_REL, payload)
    result = evaluate_tree(tree)
    identifiers = assert_semantically_refused(result, "actual.outline.human_substep_done")
    assert "actual.outline.done_count" in identifiers
    assert "actual.outline.pending_count" in identifiers


def test_actual_outline_human_substep_renamed_is_rejected(tmp_path):
    tree = build_tree(tmp_path / "package")
    payload = read_json(tree, EXECUTION_REL)
    human_substep(v0_s2_entry(payload))["name"] = "S2 人工签署与Git同步（代签）"
    write_json(tree, EXECUTION_REL, payload)
    result = evaluate_tree(tree)
    assert_semantically_refused(result, "actual.outline.human_substep_present")


def test_actual_outline_human_substep_missing_is_rejected(tmp_path):
    tree = build_tree(tmp_path / "package")
    payload = read_json(tree, EXECUTION_REL)
    entry = v0_s2_entry(payload)
    step = human_substep(entry)
    entry["substeps"][entry["substeps"].index(step)] = {
        "name": "S2 其他待办",
        "status": "PENDING",
        "evidence": None,
    }
    write_json(tree, EXECUTION_REL, payload)
    result = evaluate_tree(tree)
    assert_semantically_refused(result, "actual.outline.human_substep_present")


def test_actual_outline_duplicate_human_substep_is_rejected(tmp_path):
    tree = build_tree(tmp_path / "package")
    payload = read_json(tree, EXECUTION_REL)
    entry = v0_s2_entry(payload)
    entry["substeps"].append(dict(human_substep(entry)))
    write_json(tree, EXECUTION_REL, payload)
    result = evaluate_tree(tree)
    identifiers = assert_semantically_refused(result, "actual.outline.human_substep_present")
    assert "actual.outline.substep_count" in identifiers
    assert "actual.outline.done_count" in identifiers


def test_actual_outline_substep_count_not_eight_is_rejected(tmp_path):
    tree = build_tree(tmp_path / "package")
    payload = read_json(tree, EXECUTION_REL)
    entry = v0_s2_entry(payload)
    step = human_substep(entry)
    entry["substeps"].remove(step)
    write_json(tree, EXECUTION_REL, payload)
    result = evaluate_tree(tree)
    identifiers = assert_semantically_refused(result, "actual.outline.substep_count")
    assert "actual.outline.done_count" in identifiers


def test_actual_outline_without_a_v0_s2_entry_is_rejected(tmp_path):
    tree = build_tree(tmp_path / "package")
    payload = read_json(tree, EXECUTION_REL)
    payload["development_outline"] = [
        item for item in payload["development_outline"] if item.get("stage_id") != "V0-S2"
    ]
    write_json(tree, EXECUTION_REL, payload)
    result = evaluate_tree(tree)
    identifiers = assert_semantically_refused(result, "actual.outline.v0_s2_occurrence")
    assert "actual.outline.completed_substeps" in identifiers


def test_actual_outline_with_a_duplicate_v0_s2_entry_is_rejected(tmp_path):
    tree = build_tree(tmp_path / "package")
    payload = read_json(tree, EXECUTION_REL)
    entry = v0_s2_entry(payload)
    payload["development_outline"].append(json.loads(json.dumps(entry)))
    write_json(tree, EXECUTION_REL, payload)
    result = evaluate_tree(tree)
    identifiers = assert_semantically_refused(result, "actual.outline.v0_s2_occurrence")
    assert "actual.outline.completed_substeps" in identifiers


def test_actual_outline_with_malformed_stage_value_types_is_rejected(tmp_path):
    tree = build_tree(tmp_path / "package")
    payload = read_json(tree, EXECUTION_REL)
    entry = v0_s2_entry(payload)
    entry["completed_substeps"] = "7"
    entry["total_substeps"] = True
    write_json(tree, EXECUTION_REL, payload)
    result = evaluate_tree(tree)
    identifiers = assert_semantically_refused(result, "actual.outline.completed_substeps")
    assert "actual.outline.total_substeps" in identifiers


def test_actual_outline_with_a_done_substep_without_evidence_is_rejected(tmp_path):
    tree = build_tree(tmp_path / "package")
    payload = read_json(tree, EXECUTION_REL)
    entry = v0_s2_entry(payload)
    done = [step for step in entry["substeps"] if step.get("status") == "DONE"][0]
    done["evidence"] = None
    write_json(tree, EXECUTION_REL, payload)
    result = evaluate_tree(tree)
    assert_semantically_refused(result, "actual.outline.done_substep_evidence")


def test_public_cli_rejects_a_faked_actual_outline(tmp_path):
    tree = build_tree(tmp_path / "package")
    payload = read_json(tree, EXECUTION_REL)
    entry = v0_s2_entry(payload)
    entry["completed_substeps"] = 9
    entry["total_substeps"] = 8
    entry["human_signoff"] = "APPROVED"
    human_substep(entry)["status"] = "DONE"
    write_json(tree, EXECUTION_REL, payload)
    process = subprocess.run(
        [sys.executable, "-B", "tools/verify_s3_handoff.py", "--root", str(tree)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert process.returncode == 1, process.stdout
    emitted = json.loads(process.stdout)
    assert emitted["decision"] == "HANDOFF_READINESS_REJECTED"
    assert emitted["current_s2_projection"]["completed_substeps"] == 9
    assert emitted["historical_s2_projection"]["completed_substeps"] == 7
    assert emitted["historical_s2_projection"]["human_signoff"] == "PENDING"
    assert emitted["current_s2_projection"]["human_signoff"] == "APPROVED"
    assert emitted["historical_s2_declared_expected_state"]["completed_substeps"] == 7
    assert "actual.outline.completed_substeps" in process.stderr
    assert "fence.source_files" not in process.stderr


def test_current_signoff_event_candidate_tampering_is_rejected(tmp_path):
    tree = build_tree(tmp_path / "package")
    relative = checker.S2_CURRENT_EVENT_REL
    event = read_json(tree, relative)
    event["product_candidate_sha"] = "0" * 40
    write_json(tree, relative, event)
    result = evaluate_tree(tree)
    assert "current_event.file_sha256" in failed_ids(result)
    assert "current_event.untrusted_event_not_followed" in failed_ids(result)
    assert "current_event.candidate" not in failed_ids(result)


def test_current_signoff_event_hash_failure_never_follows_its_signoff_path(tmp_path, monkeypatch):
    tree = build_tree(tmp_path / "package")
    event_path = tree / checker.S2_CURRENT_EVENT_REL
    event = read_json(tree, checker.S2_CURRENT_EVENT_REL)
    event["signoff_record"]["path"] = str(tmp_path / "outside-secret.json")
    write_json(tree, checker.S2_CURRENT_EVENT_REL, event)
    secret = tmp_path / "outside-secret.json"
    secret.write_text('{"should_not_be_read": true}', encoding="utf-8")

    original_read = Path.read_bytes
    opened = []

    def recording_read(path):
        opened.append(Path(path).resolve())
        return original_read(path)

    monkeypatch.setattr(Path, "read_bytes", recording_read)
    result = evaluate_tree(tree)
    assert event_path.resolve() in opened
    assert secret.resolve() not in opened
    assert "current_event.file_sha256" in failed_ids(result)
    assert "current_event.untrusted_event_not_followed" in failed_ids(result)


@pytest.mark.parametrize(
    "relative",
    [checker.S2_CURRENT_EVENT_REL,
     "reports/v0-s2/full-v0-auto-08/human-signoff-2026-12-02.json"],
)
def test_pinned_json_hash_and_parse_use_the_same_bytes(tmp_path, monkeypatch, relative):
    tree = build_tree(tmp_path / "package")
    target = (tree / relative).resolve()
    original_read = Path.read_bytes
    swapped = []

    def replace_after_read(path):
        payload = original_read(path)
        if Path(path).resolve() == target and not swapped:
            Path(path).write_bytes(b'{"tampered_after_read": true}')
            swapped.append(True)
        return payload

    monkeypatch.setattr(Path, "read_bytes", replace_after_read)
    result = evaluate_tree(tree)
    assert swapped == [True]
    assert result["decision"] == "HANDOFF_READINESS_VERIFIED", failed_ids(result)


def test_execution_binding_rejects_unreviewed_s3_claims(tmp_path):
    tree = build_tree(tmp_path / "package")
    payload = read_json(tree, EXECUTION_REL)
    payload["s2_current_signoff_event"]["product_gate0"] = True
    write_json(tree, EXECUTION_REL, payload)
    result = evaluate_tree(tree)
    assert "current_event.execution_binding" in failed_ids(result)


def test_route_approval_evidence_is_required_and_hash_bound(tmp_path):
    tree = build_tree(tmp_path / "package")
    (tree / checker.COMFY_ROUTE_APPROVAL_PIN["path"]).unlink()
    result = evaluate_tree(tree)
    assert "route_evidence.approval.sha256" in failed_ids(result)
    assert "route_evidence.approval_semantics" in failed_ids(result)


def test_route_approval_change_id_cannot_be_replaced(tmp_path):
    tree = build_tree(tmp_path / "package")
    relative = checker.SOURCE_ALIGNMENT_REL
    overlay = read_json(tree, relative)
    overlay["route_decision_evidence"]["change_id"] = "UNAPPROVED"
    write_json(tree, relative, overlay)
    result = evaluate_tree(tree)
    assert "fence.source_alignment.sha256" in failed_ids(result)
    assert "fence.source_alignment.route_evidence_binding" in failed_ids(result)


def test_git_blob_digest_helper_matches_committed_signoff_bytes():
    commit = "1433d65d489b2613481e842dcb183cda33903cd1"
    package_relative = "reports/v0-s2/full-v0-auto-08/human-signoff-2026-12-02.json"
    top = Path(subprocess.run(
        ["git", "-C", str(ROOT), "rev-parse", "--show-toplevel"],
        capture_output=True, text=True, check=True,
    ).stdout.strip())
    relative = str((ROOT / package_relative).relative_to(top))
    assert checker.git_blob_sha256(ROOT, commit, relative) == (
        "87f79abba69438f0582b2ce8ee7c3beab5509738d6eec2de44996f6ebb989787"
    )
    assert checker.git_blob_sha256(ROOT, commit, relative) != "0" * 64


def test_source_alignment_overlay_cannot_change_the_fixed_denominator(tmp_path):
    tree = build_tree(tmp_path / "package")
    relative = checker.SOURCE_ALIGNMENT_REL
    overlay = read_json(tree, relative)
    overlay["preserved_invariants"]["s3_fixed_denominator"].pop()
    write_json(tree, relative, overlay)
    result = evaluate_tree(tree)
    assert "fence.source_alignment.sha256" in failed_ids(result)
    assert "fence.source_alignment.no_product_gate_change" in failed_ids(result)



def test_source_alignment_cannot_misstate_approved_scope_as_never_changed(tmp_path):
    tree = build_tree(tmp_path / "package")
    relative = checker.SOURCE_ALIGNMENT_REL
    overlay = read_json(tree, relative)
    overlay["preserved_invariants"]["scope_changed_by_this_alignment"] = True
    write_json(tree, relative, overlay)
    result = evaluate_tree(tree)
    assert "fence.source_alignment.sha256" in failed_ids(result)
    assert "fence.source_alignment.no_product_gate_change" in failed_ids(result)


def test_source_alignment_must_chain_the_prior_overlay_and_current_sources(tmp_path):
    tree = build_tree(tmp_path / "package")
    relative = checker.SOURCE_ALIGNMENT_REL
    overlay = read_json(tree, relative)
    overlay["previous_source_sha256"]["AGENTS.md"] = "0" * 64
    write_json(tree, relative, overlay)
    result = evaluate_tree(tree)
    assert "fence.source_alignment.sha256" in failed_ids(result)
    assert "fence.source_alignment.previous_pins" in failed_ids(result)


def test_the_2026_12_02_alignment_is_directly_hash_pinned(tmp_path):
    tree = build_tree(tmp_path / "package")
    relative = checker.LEGACY_SOURCE_ALIGNMENT_REL
    document = read_json(tree, relative)
    document["revision_id"] = "ALTERED-HISTORICAL-ALIGNMENT"
    write_json(tree, relative, document)
    result = evaluate_tree(tree)
    assert "fence.legacy_source_alignment.sha256" in failed_ids(result)
    assert "fence.legacy_source_alignment.identity" in failed_ids(result)


def test_source_alignment_rejects_a_modified_approved_resource_event(tmp_path):
    tree = build_tree(tmp_path / "package")
    relative = checker.RESOURCE_POLICY_OVERRIDE_REL
    event = read_json(tree, relative)
    event["effective_policy"]["pre_run_available_vram_floor_mib"] = 19047
    write_json(tree, relative, event)
    result = evaluate_tree(tree)
    assert "resource_policy_override.sha256" in failed_ids(result)
    assert "resource_policy_override.approved_event" in failed_ids(result)


def test_current_resource_override_removes_only_the_pre_run_vram_floor():
    result = evaluate_tree(ROOT)
    assert "resource_policy_override.approved_event" not in failed_ids(result)
    assert result["product_gate0"] is False
    assert result["product_execution_authorized"] is False


def test_formal_route_resumption_is_bound_and_not_personal_mvp_priority(tmp_path):
    tree = build_tree(tmp_path / "package")
    relative = checker.SOURCE_ALIGNMENT_REL
    overlay = read_json(tree, relative)
    overlay["formal_route_resumption"]["sha256"] = "0" * 64
    write_json(tree, relative, overlay)
    result = evaluate_tree(tree)
    assert "fence.source_alignment.sha256" in failed_ids(result)
    assert "fence.source_alignment.formal_route_binding" in failed_ids(result)


def test_approved_scope_overlay_semantics_are_checked_not_only_referenced(tmp_path):
    tree = build_tree(tmp_path / "package")
    relative = ".agent-governance/stages/V0-S3/overlays/V0-S3-PORTABILITY-DEFERRAL-OVERLAY-01.json"
    overlay = read_json(tree, relative)
    overlay["preserved"]["minimum_gpu_free_mib"] = 1
    write_json(tree, relative, overlay)
    result = evaluate_tree(tree)
    assert "scope_overlay.sha256" in failed_ids(result)
    assert "scope_overlay.frozen_obligations" in failed_ids(result)


def test_scope_decision_record_must_remain_approved_plan_only(tmp_path):
    tree = build_tree(tmp_path / "package")
    relative = "reports/plan-change-portability-v3-2026-12-03/decision-record.json"
    decision = read_json(tree, relative)
    decision["decision"] = "STAGE_PASS"
    write_json(tree, relative, decision)
    result = evaluate_tree(tree)
    assert "scope_overlay.decision.sha256" in failed_ids(result)
    assert "scope_overlay.approval_semantics" in failed_ids(result)


def test_formal_route_event_decision_is_semantically_checked(tmp_path):
    tree = build_tree(tmp_path / "package")
    relative = "reports/formal-route-resumption-2026-12-05/coordinate-event.json"
    event = read_json(tree, relative)
    event["decision"] = "RESUME_MVP_ONLY"
    write_json(tree, relative, event)
    result = evaluate_tree(tree)
    assert "formal_route.event.sha256" in failed_ids(result)
    assert "fence.source_alignment.formal_route_binding" in failed_ids(result)

def test_pin_override_is_labelled_non_authority(tmp_path):
    tree = build_tree(tmp_path / "package")
    pins = json.loads(json.dumps(checker.PRODUCTION_PINS))
    pins["proofs"]["scope_approval"]["sha256"] = "0" * 64
    result = checker.evaluate(tree, pins=pins)
    assert result["authority"] == "FIXTURE_NON_AUTHORITY_COPY_AND_PIN_OVERRIDE"
    assert result["pins_overridden"] is True
    assert result["decision"] == "HANDOFF_READINESS_REJECTED"


def test_proof_pins_match_the_predicate_in_the_real_plans():
    tasks = read_json(ROOT, TASKS_REL)
    predicate = tasks["dependency_gate_overrides"][0]
    assert predicate["proofs"] == checker.PROOF_PINS
    assert predicate["id"] == checker.PREDICATE_ID
    assert predicate["purpose"] == checker.PURPOSE
    assert predicate["consumer_stage"] == checker.CONSUMER_STAGE
    assert predicate["dependency_stage"] == checker.DEPENDENCY_STAGE
    for entry in checker.PROOF_PINS.values():
        actual = hashlib.sha256((ROOT / entry["path"]).read_bytes()).hexdigest()
        assert actual == entry["sha256"], entry["path"]
