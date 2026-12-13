#!/usr/bin/env python3
"""Read-only verifier for exact R0 PE-import plans and child ACK bindings.

The verifier computes hashes from files on disk. It never reserves budget,
creates an ACK, launches a process, opens a network connection, or accesses a
media file. A successful result is a plan-integrity check only.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import operator
from pathlib import Path
import re
from typing import Any
from urllib.parse import urlsplit


EXPECTED_PLAN_SCHEMA = "lvw.r0.ffmpeg-pe-import-plan/4"
EXPECTED_PROGRAM_AUTHORIZATION = "AUTH-PROGRAM-V1-COMPLETE-03"
EXPECTED_ARCHIVE_SHA256 = "5f152750d3d12fe64f80c370be7b20846f5fb1f623e5fd114f3529fd21b31361"
EXPECTED_ARCHIVE_URL = "https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/download/autobuild-2026-11-29-12-41/ffmpeg-n9.1-7-gb19b76de55-win64-lgpl-shared-9.1.zip"
EXPECTED_MAX_ARCHIVE_BYTES = 82_792_908
EXPECTED_PROCESS_BUDGET = {
    "runner_starts": 1,
    "powershell_start_attempts": 1,
    "powershell_starts": 1,
    "objdump_start_attempts": 0,
    "objdump_starts": 0,
    "total_process_starts": 2,
    # The runner remains alive while waiting for its one PowerShell child.
    "max_concurrent_processes": 2,
}
EXPECTED_BUDGETS = {
    "downloads": 1,
    "download_bytes": EXPECTED_MAX_ARCHIVE_BYTES,
    "total_wall_seconds": 600,
    "per_pe_parse_seconds": 20,
    "cleanup_reserve_seconds": 30,
    "max_uncompressed_archive_bytes": 314_572_800,
    "max_parser_record_bytes_per_pe": 2_097_152,
    "max_parser_record_bytes_total": 12_582_912,
    "model_actions": 0,
    "gpu_actions": 0,
    "services": 0,
    "ports": 1,
    "media_inputs": 0,
    "other_network_requests": 0,
    "model_downloads": 0,
}
EXPECTED_RUNNER_CONSTANTS = {
    "MAX_ARCHIVE_BYTES": EXPECTED_MAX_ARCHIVE_BYTES,
    "MAX_UNPACKED_BYTES": 314_572_800,
    "MAX_PROCESS_OUTPUT": 2_097_152,
    "MAX_TOTAL_PROCESS_OUTPUT": 12_582_912,
    "MAX_PE_PROCESSES": 0,
    "MAX_PE_SECONDS": 20,
    "MAX_WALL_SECONDS": 600,
    "CLEANUP_RESERVE_SECONDS": 30,
    "MAX_NETWORK_CALL_SECONDS": 3,
    "MAX_GITHUB_REDIRECTS": 2,
    "MAX_DNS_CALLS": 3,
    "MAX_DNS_ADDRESSES_PER_HOST": 2,
    "MAX_OPEN_SETUP_SECONDS": 45,
}
EXPECTED_CHILD_BUDGET = {
    "downloads": 1,
    "download_bytes": EXPECTED_MAX_ARCHIVE_BYTES,
    "api_starts": 0,
    "ollama_starts": 0,
    "comfy_starts": 0,
    "headless_browser_starts": 0,
    "provider_calls": 0,
    "full_checkpoints": 0,
    "model_calls": 0,
    "cloud_calls": 0,
    "paid_calls": 0,
    "holdout_model_calls": 0,
}
EXPECTED_NETWORK_BUDGET = {
    "archive_gets": 1,
    "max_redirects": 2,
    "max_connect_or_read_seconds": 3,
    "max_dns_calls": 3,
    "max_dns_seconds_per_call": 3,
    "max_dns_addresses_per_host": 2,
    "max_open_setup_seconds": 45,
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_json(path: Path, code: str, errors: list[str]) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        errors.append(f"{code}:{type(exc).__name__}")
        return None
    if not isinstance(value, dict):
        errors.append(f"{code}:NOT_OBJECT")
        return None
    return value


def resolve_repo_file(root: Path, relative: Any, code: str, errors: list[str]) -> Path | None:
    if not isinstance(relative, str) or not relative or Path(relative).is_absolute():
        errors.append(f"{code}:INVALID_RELATIVE_PATH")
        return None
    path = root / relative
    try:
        resolved = path.resolve(strict=True)
        resolved.relative_to(root)
    except (OSError, ValueError):
        errors.append(f"{code}:MISSING_OR_OUTSIDE_ROOT")
        return None
    current = root
    for part in Path(relative).parts:
        current = current / part
        if current.is_symlink():
            errors.append(f"{code}:SYMLINK_PATH")
            return None
    if not resolved.is_file():
        errors.append(f"{code}:NOT_REGULAR_FILE")
        return None
    return resolved


def frozen_entries(plan: dict[str, Any], errors: list[str]) -> dict[str, dict[str, Any]]:
    raw = plan.get("frozen_files")
    if not isinstance(raw, list) or not raw:
        errors.append("FROZEN_FILES:EMPTY_OR_INVALID")
        return {}
    entries: dict[str, dict[str, Any]] = {}
    for item in raw:
        if not isinstance(item, dict):
            errors.append("FROZEN_FILES:ENTRY_NOT_OBJECT")
            continue
        relative = item.get("path")
        if not isinstance(relative, str) or relative in entries:
            errors.append("FROZEN_FILES:DUPLICATE_OR_INVALID_PATH")
            continue
        entries[relative] = item
    return entries


def verify_frozen_files(root: Path, entries: dict[str, dict[str, Any]], errors: list[str]) -> None:
    for relative, item in entries.items():
        path = resolve_repo_file(root, relative, f"FROZEN_FILE:{relative}", errors)
        if path is None:
            continue
        try:
            expected_bytes = item.get("bytes")
            expected_sha = item.get("sha256")
            actual_size = path.stat().st_size
            actual_sha = sha256_file(path)
        except OSError as exc:
            errors.append(f"FROZEN_FILE:{relative}:READ_ERROR:{type(exc).__name__}")
            continue
        if type(expected_bytes) is not int or actual_size != expected_bytes:
            errors.append(f"FROZEN_FILE:{relative}:BYTE_COUNT_MISMATCH")
        if not isinstance(expected_sha, str) or actual_sha != expected_sha:
            errors.append(f"FROZEN_FILE:{relative}:SHA256_MISMATCH")


def static_integer(node: ast.AST, constants: dict[str, int | None] | None = None) -> int | None:
    if isinstance(node, ast.Constant) and type(node.value) is int:
        return node.value
    if isinstance(node, ast.Name) and constants is not None:
        return constants.get(node.id)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        value = static_integer(node.operand, constants)
        if value is None:
            return None
        return value if isinstance(node.op, ast.UAdd) else -value
    operations = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.FloorDiv: operator.floordiv,
    }
    if isinstance(node, ast.BinOp) and type(node.op) in operations:
        left = static_integer(node.left, constants)
        right = static_integer(node.right, constants)
        if left is None or right is None:
            return None
        try:
            return operations[type(node.op)](left, right)
        except (ArithmeticError, ValueError):
            return None
    return None


def module_integer_constant(path: Path, name: str) -> int | None:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, SyntaxError):
        return None
    constants: dict[str, int | None] = {}
    counts: dict[str, int] = {}
    for node in tree.body:
        targets: list[ast.Name] = []
        value: ast.AST | None = None
        if isinstance(node, ast.Assign):
            targets = [target for target in node.targets if isinstance(target, ast.Name)]
            value = node.value
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            targets = [node.target]
            value = node.value
        for target in targets:
            counts[target.id] = counts.get(target.id, 0) + 1
            if counts[target.id] > 1:
                constants[target.id] = None
            else:
                constants[target.id] = static_integer(value, constants) if value is not None else None
    # Ambiguous or repeated assignments must fail closed. Returning the first
    # value would let a later runtime assignment silently change the limit.
    return constants.get(name) if counts.get(name) == 1 else None


def module_string_constant(path: Path, name: str) -> str | None:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, SyntaxError):
        return None
    found: list[str | None] = []
    for node in tree.body:
        value_node: ast.AST | None = None
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == name for target in node.targets
        ):
            value_node = node.value
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id == name:
            value_node = node.value
        if value_node is not None:
            try:
                value = ast.literal_eval(value_node)
            except (ValueError, TypeError):
                if (
                    isinstance(value_node, ast.Call)
                    and isinstance(value_node.func, ast.Name)
                    and value_node.func.id == "Path"
                    and len(value_node.args) == 1
                ):
                    try:
                        value = ast.literal_eval(value_node.args[0])
                    except (ValueError, TypeError):
                        value = None
                else:
                    value = None
            found.append(value if isinstance(value, str) else None)
    # The runner module executes top-to-bottom; checking only the first value
    # can approve a binding that a later assignment replaces at runtime.
    return found[0] if len(found) == 1 else None


def module_function_dict_constant(path: Path, function_name: str, name: str) -> dict[str, Any] | None:
    """Read one literal dictionary binding from a top-level function without executing it.

    The runtime proxy guard keeps its exact expected identity as a local mapping.
    Plan preflight must compare that full mapping with the reviewed plan; checking
    only the module-level proxy URL or matching the plan to its ACK misses fields
    such as the guard's action string.
    """
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, SyntaxError):
        return None
    functions = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                 and node.name == function_name]
    if len(functions) != 1:
        return None
    function = functions[0]
    assignments: list[ast.AST] = []
    direct_targets: list[ast.Name] = []
    for node in function.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == name for target in node.targets
        ):
            assignments.append(node.value)
            direct_targets.extend(target for target in node.targets
                                  if isinstance(target, ast.Name) and target.id == name)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id == name:
            assignments.append(node.value)
            direct_targets.append(node.target)
    # Conservatively count every construct that can bind/shadow the local name.
    # Some Python binders are strings in the AST rather than ast.Name(Store):
    # exception targets, pattern captures, imports, declarations and defs.
    bindings: list[ast.AST] = []
    expected_loads: list[ast.Name] = []
    for node in ast.walk(function):
        if isinstance(node, ast.Name) and node.id == name and isinstance(node.ctx, (ast.Store, ast.Del)):
            bindings.append(node)
        elif isinstance(node, ast.Name) and node.id == name and isinstance(node.ctx, ast.Load):
            expected_loads.append(node)
        elif isinstance(node, ast.arg) and node.arg == name:
            bindings.append(node)
        elif isinstance(node, ast.ExceptHandler) and node.name == name:
            bindings.append(node)
        elif isinstance(node, (ast.Global, ast.Nonlocal)) and name in node.names:
            bindings.append(node)
        elif isinstance(node, ast.alias):
            bound = node.asname or node.name.split(".")[0]
            if bound == name:
                bindings.append(node)
        elif isinstance(node, ast.MatchAs) and node.name == name:
            bindings.append(node)
        elif isinstance(node, ast.MatchStar) and node.name == name:
            bindings.append(node)
        elif isinstance(node, ast.MatchMapping) and node.rest == name:
            bindings.append(node)
        elif node is not function and isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) \
                and node.name == name:
            bindings.append(node)
        elif type(node).__name__ in {"TypeVar", "ParamSpec", "TypeVarTuple"} \
                and getattr(node, "name", None) == name:
            # Python 3.12+ generic type parameters also create local bindings.
            bindings.append(node)
    # The frozen runner only reads this mapping in one exact guard comparison.
    # Requiring that one use rejects aliasing, subscript mutation, mutator calls,
    # reflective access, and other uses that could diverge from the extracted
    # literal without rebinding the local name.
    guard_reads = [node.comparators[0]
                   for node in ast.walk(function)
                   if isinstance(node, ast.Compare)
                   and isinstance(node.left, ast.Name) and node.left.id == "binding"
                   and len(node.ops) == 1 and isinstance(node.ops[0], ast.NotEq)
                   and len(node.comparators) == 1
                   and isinstance(node.comparators[0], ast.Name)
                   and node.comparators[0].id == name]
    reflective_calls = {"locals", "globals", "vars", "eval", "exec"}
    uses_reflection = any(isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                          and node.func.id in reflective_calls for node in ast.walk(function))
    if (len(assignments) != 1 or assignments[0] is None or len(bindings) != 1
            or len(direct_targets) != 1 or bindings[0] is not direct_targets[0]
            or len(expected_loads) != 1 or len(guard_reads) != 1
            or expected_loads[0] is not guard_reads[0] or uses_reflection):
        return None
    try:
        value = ast.literal_eval(assignments[0])
    except (ValueError, TypeError, SyntaxError):
        return None
    if not isinstance(value, dict) or any(not isinstance(key, str) for key in value):
        return None
    return value


def verify_ack(
    root: Path,
    ack_path: Path,
    plan_path: Path,
    plan: dict[str, Any],
    plan_sha: str,
    manifest_sha: str,
    runner_sha: str,
    errors: list[str],
) -> None:
    ack = read_json(ack_path, "ACK", errors)
    if ack is None:
        return
    expected = {
        "schema_version": "lvw.local-child/1",
        "status": "ISSUED_WITHIN_PARENT_AUTHORITY",
        "authorization_id": EXPECTED_PROGRAM_AUTHORIZATION,
        "run_id": plan.get("run_id"),
        "stage_id": "R0",
        "candidate_sha": manifest_sha,
        "candidate_manifest_sha256": manifest_sha,
        "plan_sha256": plan_sha,
        "runner_sha256": runner_sha,
        "download_scope": plan.get("download_scope"),
        "budget": plan.get("child_budget"),
        "process_budget": plan.get("process_budget"),
        "network_budget": plan.get("network_budget"),
        "proxy_binding": plan.get("proxy_binding"),
        "frozen_files": plan.get("frozen_files"),
    }
    try:
        ack_plan = Path(ack.get("plan_path", ""))
        ack_plan_path = (root / ack_plan).resolve(strict=True)
    except (OSError, ValueError):
        ack_plan_path = None
    if ack_plan_path != plan_path.resolve():
        errors.append("ACK:PLAN_PATH_MISMATCH")
    for key, value in expected.items():
        if ack.get(key) != value:
            errors.append(f"ACK:{key.upper()}_MISMATCH")


def verify_plan(plan_path: Path, root: Path, ack_path: Path | None = None) -> dict[str, Any]:
    errors: list[str] = []
    root = root.resolve()
    try:
        plan_path = plan_path.resolve(strict=True)
        plan_path.relative_to(root)
        plan_bytes = plan_path.read_bytes()
    except (OSError, ValueError):
        return {"status": "BLOCKED", "errors": ["PLAN:MISSING_OR_OUTSIDE_ROOT"]}
    plan_sha = sha256_bytes(plan_bytes)
    plan = read_json(plan_path, "PLAN", errors)
    if plan is None:
        return {"status": "BLOCKED", "plan_sha256": plan_sha, "errors": errors}

    if plan.get("schema") != EXPECTED_PLAN_SCHEMA:
        errors.append("PLAN:SCHEMA_MISMATCH")
    if plan.get("stage_id") != "R0":
        errors.append("PLAN:STAGE_MISMATCH")
    if "plan_sha256" in plan:
        errors.append("PLAN:SELF_HASH_FIELD_NOT_AUTHORITATIVE")

    manifest_path = resolve_repo_file(root, plan.get("candidate_manifest_path"), "MANIFEST", errors)
    manifest_sha = None
    manifest = None
    if manifest_path:
        manifest_sha = sha256_file(manifest_path)
        manifest = read_json(manifest_path, "MANIFEST", errors)
        if manifest_sha != plan.get("candidate_manifest_sha256"):
            errors.append("MANIFEST:PLAN_HASH_MISMATCH")
        if manifest_sha != plan.get("candidate_fingerprint"):
            errors.append("MANIFEST:CANDIDATE_FINGERPRINT_MISMATCH")
        if manifest is not None and manifest.get("candidate_id") != plan.get("run_id"):
            errors.append("MANIFEST:RUN_ID_MISMATCH")

    entries = frozen_entries(plan, errors)
    verify_frozen_files(root, entries, errors)

    runner_rel = plan.get("runner_path")
    runner_path = resolve_repo_file(root, runner_rel, "RUNNER", errors)
    runner_sha = sha256_file(runner_path) if runner_path else None
    if runner_path and isinstance(runner_rel, str):
        runner_dir_rel = Path(runner_rel).parent.as_posix()
        if plan_path != runner_path.parent / "plan.json":
            errors.append("PLAN:NOT_AT_RUNNER_EXPECTED_PATH")
        if plan.get("evidence_root") != runner_dir_rel:
            errors.append("PLAN:EVIDENCE_ROOT_MISMATCH")
        if plan.get("raw_output_root") != (Path(runner_dir_rel) / "raw").as_posix():
            errors.append("PLAN:RAW_OUTPUT_ROOT_MISMATCH")
    runner_entry = entries.get(runner_rel) if isinstance(runner_rel, str) else None
    if not runner_entry:
        errors.append("RUNNER:NOT_IN_FROZEN_FILES")
    if runner_sha != plan.get("runner_sha256"):
        errors.append("RUNNER:PLAN_SHA_MISMATCH")
    if runner_entry and runner_sha != runner_entry.get("sha256"):
        errors.append("RUNNER:FROZEN_SHA_MISMATCH")

    # Historical candidate sources may be frozen alongside the current plan.
    # Bind the parser imported by this runner, rather than requiring there to
    # be exactly one parser anywhere in the complete historical evidence set.
    if isinstance(runner_rel, str):
        parser_rel = (Path(runner_rel).parent / "pe_import_parser.py").as_posix()
        if parser_rel not in entries:
            errors.append("PARSER:RUNNER_SIBLING_SOURCE_NOT_FROZEN")
    else:
        errors.append("PARSER:RUNNER_PATH_UNAVAILABLE")
    authority_path = "tools/local_program_authority.py"
    if authority_path not in entries:
        errors.append("AUTHORITY:SOURCE_NOT_FROZEN")
    for required in (
        "reports/authorization-program-v1-complete-03.request.json",
        "reports/authorization-program-v1-complete-03.approval.json",
    ):
        if required not in entries:
            errors.append(f"AUTHORITY:{required}:NOT_FROZEN")

    if manifest is not None and manifest.get("source_files") != plan.get("frozen_files"):
        errors.append("MANIFEST:SOURCE_FILE_SET_MISMATCH")

    request_path = resolve_repo_file(
        root, "reports/authorization-program-v1-complete-03.request.json", "AUTHORITY_REQUEST", errors
    )
    approval_path = resolve_repo_file(
        root, "reports/authorization-program-v1-complete-03.approval.json", "AUTHORITY_APPROVAL", errors
    )
    request = read_json(request_path, "AUTHORITY_REQUEST", errors) if request_path else None
    approval = read_json(approval_path, "AUTHORITY_APPROVAL", errors) if approval_path else None
    if request is not None and (
        request.get("authorization_id") != EXPECTED_PROGRAM_AUTHORIZATION
        or request.get("build_only_dependency_acquisition", {}).get("allowed") is not True
        or "R0" not in request.get("stages", [])
        or request.get("build_only_dependency_acquisition", {}).get("aggregate_download_bytes_limit") != 2_147_483_648
    ):
        errors.append("AUTHORITY:REQUEST_SCOPE_MISMATCH")
    request_sha = sha256_file(request_path) if request_path else None
    if approval is not None and (
        approval.get("authorization_id") != EXPECTED_PROGRAM_AUTHORIZATION
        or approval.get("status") != "ACTIVE"
        or approval.get("decision") != "APPROVED"
        or approval.get("request_sha256") != request_sha
    ):
        errors.append("AUTHORITY:APPROVAL_BINDING_OR_STATUS_MISMATCH")

    scope = plan.get("download_scope")
    if not isinstance(scope, dict):
        errors.append("DOWNLOAD:SCOPE_INVALID")
    else:
        if scope.get("artifact_sha256") != EXPECTED_ARCHIVE_SHA256:
            errors.append("DOWNLOAD:ARCHIVE_SHA_MISMATCH")
        if scope.get("max_bytes") != EXPECTED_MAX_ARCHIVE_BYTES:
            errors.append("DOWNLOAD:MAX_BYTES_MISMATCH")
        if plan.get("candidate_archive_sha256") != scope.get("artifact_sha256"):
            errors.append("DOWNLOAD:CANDIDATE_SHA_MISMATCH")
    if plan.get("child_budget", {}).get("downloads") != 1:
        errors.append("DOWNLOAD:COUNT_BUDGET_MISMATCH")
    if plan.get("child_budget", {}).get("download_bytes") != EXPECTED_MAX_ARCHIVE_BYTES:
        errors.append("DOWNLOAD:CHILD_BYTE_BUDGET_MISMATCH")
    if plan.get("child_budget") != EXPECTED_CHILD_BUDGET:
        errors.append("DOWNLOAD:CHILD_SCOPE_MISMATCH")

    if plan.get("process_budget") != EXPECTED_PROCESS_BUDGET:
        errors.append("PROCESS:BUDGET_MISMATCH")
    if plan.get("budgets") != EXPECTED_BUDGETS:
        errors.append("BUDGETS:LIMITS_MISMATCH")
    network = plan.get("network_budget")
    expected_network_keys = set(EXPECTED_NETWORK_BUDGET) | {"proxy", "remote_destination"}
    if (
        not isinstance(network, dict)
        or set(network) != expected_network_keys
        or any(network.get(key) != value for key, value in EXPECTED_NETWORK_BUDGET.items())
        or network.get("remote_destination") != "pinned HTTPS GitHub URL and allowlisted redirect hosts only"
    ):
        errors.append("NETWORK:BOUNDED_REQUEST_BUDGET_MISMATCH")
    if isinstance(scope, dict):
        parsed_url = urlsplit(scope.get("url", ""))
        if (
            scope.get("url") != EXPECTED_ARCHIVE_URL
            or parsed_url.scheme != "https"
            or parsed_url.hostname != "github.com"
            or parsed_url.username
            or parsed_url.password
            or parsed_url.query
            or parsed_url.fragment
        ):
            errors.append("NETWORK:ARCHIVE_DESTINATION_NOT_PINNED_GITHUB_HTTPS")
    proxy = plan.get("proxy_binding")
    network_proxy = network.get("proxy") if isinstance(network, dict) else None
    expected_proxy_keys = {
        "scheme", "host", "port", "process_name", "pid", "creation_date_raw",
        "executable_path_windows", "executable_path_wsl", "executable_sha256",
        "powershell_path_wsl", "powershell_sha256", "action",
    }
    expected_network_proxy_keys = {
        "scheme", "host", "port", "connections", "process_pid", "process_executable_sha256",
    }
    if (
        not isinstance(proxy, dict)
        or not isinstance(network_proxy, dict)
        or set(proxy) != expected_proxy_keys
        or set(network_proxy) != expected_network_proxy_keys
    ):
        errors.append("NETWORK:PROXY_BINDING_MISSING")
    elif (
        proxy.get("scheme") != "http"
        or proxy.get("process_name") != "xray.exe"
        or type(proxy.get("pid")) is not int
        or proxy.get("pid", 0) <= 0
        or proxy.get("action") != "use exact pre-existing listener only; do not start/stop/reconfigure"
        or not re.fullmatch(r"[0-9a-f]{64}", str(proxy.get("executable_sha256", "")))
        or not re.fullmatch(r"[0-9a-f]{64}", str(proxy.get("powershell_sha256", "")))
        or proxy.get("host") != "127.0.0.1"
        or proxy.get("port") != 10808
        or network_proxy.get("scheme") != "http"
        or network_proxy.get("connections") != 1
        or network_proxy.get("host") != proxy.get("host")
        or network_proxy.get("port") != proxy.get("port")
        or network_proxy.get("process_pid") != proxy.get("pid")
        or network_proxy.get("process_executable_sha256") != proxy.get("executable_sha256")
    ):
        errors.append("NETWORK:PROXY_PLAN_ACK_IDENTITY_MISMATCH")
    operations = plan.get("allowed_operations")
    if not isinstance(operations, list) or not any(
        isinstance(op, str) and "zero objdump" in op.lower() for op in operations
    ):
        errors.append("OPERATIONS:OBJDUMP_ZERO_NOT_EXPLICIT")
    if isinstance(operations, list) and any(
        isinstance(op, str) and re.search(r"\b(?:one|two|ten|\d+)\b.*objdump", op, re.I)
        for op in operations
    ):
        errors.append("OPERATIONS:OBJDUMP_INVOCATION_ALLOWED")

    archive_inventory = plan.get("archive_inventory_path")
    checksum = plan.get("checksum_path")
    for label, relative, expected_sha in (
        ("ARCHIVE_INVENTORY", archive_inventory, plan.get("archive_inventory_sha256")),
        ("CHECKSUM", checksum, plan.get("checksum_sha256")),
    ):
        path = resolve_repo_file(root, relative, label, errors)
        if path and sha256_file(path) != expected_sha:
            errors.append(f"{label}:SHA256_MISMATCH")
        if isinstance(relative, str) and relative not in entries:
            errors.append(f"{label}:NOT_IN_FROZEN_FILES")

    if runner_path:
        for name, expected in EXPECTED_RUNNER_CONSTANTS.items():
            if module_integer_constant(runner_path, name) != expected:
                errors.append(f"RUNNER:{name}_MISMATCH")
        authority_sha = entries.get(authority_path, {}).get("sha256")
        if module_string_constant(runner_path, "EXPECTED_AUTHORITY_SHA256") != authority_sha:
            errors.append("RUNNER:AUTHORITY_SHA256_CONSTANT_MISMATCH")
        if module_string_constant(runner_path, "EXPECTED_RUNTIME_ROOT") != plan.get("runtime_root"):
            errors.append("RUNNER:RUNTIME_ROOT_CONSTANT_MISMATCH")
        if module_string_constant(runner_path, "EXPECTED_PROXY") != "http://127.0.0.1:10808":
            errors.append("RUNNER:PROXY_CONSTANT_MISMATCH")
        runner_proxy_binding = module_function_dict_constant(
            runner_path, "check_proxy_process", "expected"
        )
        if runner_proxy_binding is None:
            errors.append("RUNNER:PROXY_BINDING_EXPECTATION_NOT_STATIC_OR_UNIQUE")
        elif plan.get("proxy_binding") != runner_proxy_binding:
            errors.append("RUNNER:PROXY_BINDING_PLAN_MISMATCH")

    execution_tools = plan.get("execution_tools")
    if not isinstance(execution_tools, list) or not execution_tools:
        errors.append("EXECUTION_TOOLS:EMPTY_OR_INVALID")
    else:
        for tool in execution_tools:
            if not isinstance(tool, dict) or not isinstance(tool.get("path"), str):
                errors.append("EXECUTION_TOOLS:INVALID_ENTRY")
                continue
            tool_path = Path(tool["path"])
            try:
                if tool_path.is_symlink() or not tool_path.is_file():
                    raise OSError("not a regular file")
                actual_tool_sha = sha256_file(tool_path)
            except OSError:
                errors.append("EXECUTION_TOOLS:MISSING_OR_LINKED")
                continue
            if actual_tool_sha != tool.get("sha256"):
                errors.append("EXECUTION_TOOLS:SHA256_MISMATCH")

    if ack_path is not None and manifest_sha is not None and runner_sha is not None:
        verify_ack(root, ack_path, plan_path, plan, plan_sha, manifest_sha, runner_sha, errors)

    return {
        "status": "PASS" if not errors else "BLOCKED",
        "plan_path": plan_path.relative_to(root).as_posix(),
        "plan_sha256_computed_from_bytes": plan_sha,
        "manifest_sha256_computed_from_bytes": manifest_sha,
        "runner_sha256_computed_from_bytes": runner_sha,
        "frozen_file_count": len(entries),
        "ack_checked": ack_path is not None,
        "self_hash_placeholder": plan.get("plan_sha256") if plan.get("plan_sha256") == "PENDING" else None,
        "errors": errors,
        "side_effects": {"ack_created": False, "ledger_accessed": False, "processes_started": 0, "network_calls": 0},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", required=True, type=Path, help="repo-relative plan JSON")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--ack", type=Path, help="optional repo-relative child ACK JSON")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    plan_path = args.plan if args.plan.is_absolute() else root / args.plan
    ack_path = args.ack if args.ack is None or args.ack.is_absolute() else root / args.ack
    result = verify_plan(plan_path, root, ack_path)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
