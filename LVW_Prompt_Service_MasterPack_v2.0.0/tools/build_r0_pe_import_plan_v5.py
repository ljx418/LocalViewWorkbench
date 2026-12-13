#!/usr/bin/env python3
"""Deterministically bind a frozen R0 PE-import plan to current file bytes.

CPU-only preparation utility. It does not inspect runtime processes, reserve
budget, issue an ACK, start a subprocess, open a socket, or access media.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


class PlanBuildError(ValueError):
    pass


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def repo_file(root: Path, relative: Any) -> Path:
    if not isinstance(relative, str) or not relative or Path(relative).is_absolute():
        raise PlanBuildError("FROZEN_PATH_INVALID")
    current = root
    for part in Path(relative).parts:
        current = current / part
        if current.is_symlink():
            raise PlanBuildError("FROZEN_PATH_SYMLINK")
    try:
        resolved = current.resolve(strict=True)
        resolved.relative_to(root)
    except (OSError, ValueError) as exc:
        raise PlanBuildError("FROZEN_PATH_MISSING_OR_OUTSIDE_ROOT") from exc
    if not resolved.is_file():
        raise PlanBuildError("FROZEN_PATH_NOT_REGULAR_FILE")
    return resolved


def write_new(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")
        stream.flush()


def build(root: Path, template_path: Path) -> tuple[Path, Path]:
    root = root.resolve(strict=True)
    template_path = template_path.resolve(strict=True)
    try:
        template_path.relative_to(root)
    except ValueError as exc:
        raise PlanBuildError("TEMPLATE_OUTSIDE_ROOT") from exc
    template = json.loads(template_path.read_text(encoding="utf-8"))
    if not isinstance(template, dict) or set(template) != {
        "schema", "run_id", "plan_path", "candidate_manifest_path", "candidate_manifest_meta",
        "plan_fields", "frozen_paths",
    }:
        raise PlanBuildError("TEMPLATE_SCHEMA_OR_FIELDS_INVALID")
    if template["schema"] != "lvw.r0.pe-import-plan-template/1":
        raise PlanBuildError("TEMPLATE_SCHEMA_MISMATCH")
    run_id = template["run_id"]
    if not isinstance(run_id, str) or not run_id.startswith("R0-FFMPEG-PE-IMPORTS-"):
        raise PlanBuildError("RUN_ID_INVALID")
    plan_path = root / template["plan_path"]
    manifest_path = root / template["candidate_manifest_path"]
    resolved_outputs = []
    for output in (plan_path, manifest_path):
        try:
            resolved = output.resolve(strict=False)
            resolved.relative_to(root)
        except ValueError as exc:
            raise PlanBuildError("OUTPUT_OUTSIDE_ROOT") from exc
        resolved_outputs.append(resolved)
        if output.exists() or output.is_symlink():
            raise PlanBuildError("OUTPUT_ALREADY_EXISTS")
    if resolved_outputs[0] == resolved_outputs[1]:
        raise PlanBuildError("OUTPUT_PATH_COLLISION")
    raw_paths = template["frozen_paths"]
    if not isinstance(raw_paths, list) or not raw_paths:
        raise PlanBuildError("FROZEN_PATHS_EMPTY_OR_INVALID")
    if any(not isinstance(item, str) for item in raw_paths):
        raise PlanBuildError("FROZEN_PATH_INVALID")
    if len(raw_paths) != len(set(raw_paths)):
        raise PlanBuildError("FROZEN_PATHS_DUPLICATE")
    frozen = []
    for relative in raw_paths:
        path = repo_file(root, relative)
        frozen.append({"path": relative, "bytes": path.stat().st_size, "sha256": digest(path)})
    frozen.sort(key=lambda item: item["path"])
    plan_fields = template["plan_fields"]
    if not isinstance(plan_fields, dict) or "plan_sha256" in plan_fields:
        raise PlanBuildError("PLAN_FIELDS_INVALID_OR_SELF_HASH_PRESENT")
    runner_rel = plan_fields.get("runner_path")
    runner_item = next((item for item in frozen if item["path"] == runner_rel), None)
    if runner_item is None:
        raise PlanBuildError("RUNNER_NOT_FROZEN")
    if not isinstance(template["candidate_manifest_meta"], dict):
        raise PlanBuildError("MANIFEST_META_INVALID")
    manifest = dict(template["candidate_manifest_meta"])
    if manifest.get("candidate_id") != run_id:
        raise PlanBuildError("MANIFEST_RUN_ID_MISMATCH")
    manifest["source_files"] = frozen
    manifest["schema"] = "lvw.r0.pe-import-run-candidate-manifest/1"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    write_new(manifest_path, manifest)
    manifest_sha = digest(manifest_path)
    plan = dict(plan_fields)
    plan.update({
        "schema": "lvw.r0.ffmpeg-pe-import-plan/5",
        "run_id": run_id,
        "stage_id": "R0",
        "candidate_manifest_path": str(manifest_path.relative_to(root)).replace("\\", "/"),
        "candidate_manifest_sha256": manifest_sha,
        "candidate_fingerprint": manifest_sha,
        "frozen_files": frozen,
        "runner_sha256": runner_item["sha256"],
    })
    plan_path.parent.mkdir(parents=True, exist_ok=True)
    write_new(plan_path, plan)
    return plan_path, manifest_path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--template", type=Path, required=True)
    args = parser.parse_args()
    try:
        plan, manifest = build(args.root, args.template)
    except (OSError, json.JSONDecodeError, PlanBuildError) as exc:
        print(json.dumps({"status": "BLOCKED", "error": str(exc)}, sort_keys=True))
        return 2
    print(json.dumps({
        "status": "PREPARED_ONLY",
        "plan_path": str(plan),
        "plan_sha256": digest(plan),
        "candidate_manifest_path": str(manifest),
        "candidate_manifest_sha256": digest(manifest),
        "child_ack_created": False,
        "ledger_accessed": False,
        "network_calls": 0,
        "processes_started": 0,
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
