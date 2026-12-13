from __future__ import annotations

import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from verify_r0_pe_plan_binding import (
    EXPECTED_ARCHIVE_SHA256,
    EXPECTED_ARCHIVE_URL,
    EXPECTED_BUDGETS,
    EXPECTED_CHILD_BUDGET,
    EXPECTED_MAX_ARCHIVE_BYTES,
    EXPECTED_NETWORK_BUDGET,
    EXPECTED_PROCESS_BUDGET,
    module_integer_constant,
    module_function_dict_constant,
    module_string_constant,
    verify_plan,
)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


class PlanBindingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.plan_path, self.ack_path, self.plan = self.make_valid_candidate()

    def tearDown(self) -> None:
        self.temp.cleanup()

    def make_valid_candidate(self):
        files = {
            "runner.py": b"",
            "pe_import_parser.py": b"def read_imported_dlls(path):\n    return []\n",
            "tools/local_program_authority.py": b"APPROVAL = True\n",
            "archive-inventory.json": b"{}\n",
            "checksums.sha256": b"0" * 64 + b"  archive.zip\n",
        }
        for name, data in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        authority_sha = sha(self.root / "tools/local_program_authority.py")
        proxy = {
            "scheme": "http", "host": "127.0.0.1", "port": 10808,
            "process_name": "xray.exe", "pid": 100, "creation_date_raw": "/Date(1)/",
            "executable_path_windows": "C:\\xray.exe", "executable_path_wsl": "/mnt/c/xray.exe",
            "executable_sha256": "a" * 64, "powershell_path_wsl": "/mnt/c/powershell.exe",
            "powershell_sha256": "b" * 64,
            "action": "use exact pre-existing listener only; do not start/stop/reconfigure",
        }
        runner_source = (
            "from pathlib import Path\n"
            "MAX_ARCHIVE_BYTES = 82792908\nMAX_UNPACKED_BYTES = 314572800\n"
            "MAX_PROCESS_OUTPUT = 2097152\nMAX_TOTAL_PROCESS_OUTPUT = 12582912\n"
            "MAX_PE_PROCESSES = 0\nMAX_PE_SECONDS = 20\nMAX_WALL_SECONDS = 600\n"
            "CLEANUP_RESERVE_SECONDS = 30\nMAX_NETWORK_CALL_SECONDS = 3\n"
            "MAX_GITHUB_REDIRECTS = 2\nMAX_DNS_CALLS = 3\nMAX_DNS_ADDRESSES_PER_HOST = 2\n"
            "MAX_OPEN_SETUP_SECONDS = (2 + 1) * (3 + (2 + 2) * 3)\n"
            f"EXPECTED_AUTHORITY_SHA256 = '{authority_sha}'\n"
            "EXPECTED_RUNTIME_ROOT = Path('/tmp/lvw-r0-test-plan-01')\n"
            "EXPECTED_PROXY = 'http://127.0.0.1:10808'\n"
            "def check_proxy_process(plan, receipt):\n"
            f"    expected = {proxy!r}\n"
            "    binding = plan.get('proxy_binding', {})\n"
            "    if binding != expected:\n        raise RuntimeError('LOOPBACK_PROXY_BINDING_MISMATCH')\n"
            "    return True\n"
        ).encode()
        (self.root / "runner.py").write_bytes(runner_source)
        request_path = self.root / "reports/authorization-program-v1-complete-03.request.json"
        approval_path = self.root / "reports/authorization-program-v1-complete-03.approval.json"
        request_path.parent.mkdir(parents=True, exist_ok=True)
        request = {
            "authorization_id": "AUTH-PROGRAM-V1-COMPLETE-03",
            "global_only": True,
            "stages": ["R0"],
            "build_only_dependency_acquisition": {
                "allowed": True,
                "aggregate_download_bytes_limit": 2_147_483_648,
            },
        }
        write_json(request_path, request)
        write_json(approval_path, {
            "authorization_id": "AUTH-PROGRAM-V1-COMPLETE-03",
            "status": "ACTIVE",
            "decision": "APPROVED",
            "request_sha256": sha(request_path),
        })
        files.update({
            "reports/authorization-program-v1-complete-03.request.json": request_path.read_bytes(),
            "reports/authorization-program-v1-complete-03.approval.json": approval_path.read_bytes(),
        })
        execution_tool = self.root / "powershell.exe"
        execution_tool.write_bytes(b"offline tool identity fixture\n")
        frozen = []
        for name in files:
            path = self.root / name
            frozen.append({"path": name, "bytes": path.stat().st_size, "sha256": sha(path)})
        scope = {
            "url": EXPECTED_ARCHIVE_URL,
            "artifact_sha256": EXPECTED_ARCHIVE_SHA256,
            "max_bytes": EXPECTED_MAX_ARCHIVE_BYTES,
            "purpose": "required FFmpeg build/test dependency bounded static inspection",
        }
        network = {
            **EXPECTED_NETWORK_BUDGET,
            "proxy": {
                "scheme": "http", "host": "127.0.0.1", "port": 10808,
                "connections": 1, "process_pid": proxy["pid"],
                "process_executable_sha256": proxy["executable_sha256"],
            },
            "remote_destination": "pinned HTTPS GitHub URL and allowlisted redirect hosts only",
        }
        manifest = {
            "schema": "lvw.r0.pe-import-run-candidate-manifest/1",
            "candidate_id": "TEST-R0-PLAN-01",
            "source_files": frozen,
        }
        manifest_path = self.root / "candidate-manifest.json"
        write_json(manifest_path, manifest)
        manifest_sha = sha(manifest_path)
        index = self.root / "archive-inventory.json"
        checksums = self.root / "checksums.sha256"
        plan = {
            "schema": "lvw.r0.ffmpeg-pe-import-plan/4",
            "run_id": "TEST-R0-PLAN-01",
            "stage_id": "R0",
            "candidate_archive_sha256": EXPECTED_ARCHIVE_SHA256,
            "candidate_fingerprint": manifest_sha,
            "candidate_manifest_path": "candidate-manifest.json",
            "candidate_manifest_sha256": manifest_sha,
            "runner_path": "runner.py",
            "runner_sha256": sha(self.root / "runner.py"),
            "frozen_files": frozen,
            "download_scope": scope,
            "child_budget": EXPECTED_CHILD_BUDGET,
            "budgets": EXPECTED_BUDGETS,
            "process_budget": EXPECTED_PROCESS_BUDGET,
            "network_budget": network,
            "proxy_binding": proxy,
            "evidence_root": ".",
            "raw_output_root": "raw",
            "runtime_root": "/tmp/lvw-r0-test-plan-01",
            "allowed_operations": ["zero objdump invocations; candidate binaries remain unexecuted"],
            "archive_inventory_path": "archive-inventory.json",
            "archive_inventory_sha256": sha(index),
            "checksum_path": "checksums.sha256",
            "checksum_sha256": sha(checksums),
            "execution_tools": [{"path": str(execution_tool), "sha256": sha(execution_tool)}],
        }
        plan_path = self.root / "plan.json"
        write_json(plan_path, plan)
        ack_path = self.root / "authorization-child.json"
        ack = {
            "schema_version": "lvw.local-child/1",
            "status": "ISSUED_WITHIN_PARENT_AUTHORITY",
            "authorization_id": "AUTH-PROGRAM-V1-COMPLETE-03",
            "run_id": plan["run_id"],
            "stage_id": "R0",
            "candidate_sha": manifest_sha,
            "candidate_manifest_sha256": manifest_sha,
            "plan_path": "plan.json",
            "plan_sha256": sha(plan_path),
            "runner_sha256": plan["runner_sha256"],
            "download_scope": scope,
            "budget": EXPECTED_CHILD_BUDGET,
            "process_budget": EXPECTED_PROCESS_BUDGET,
            "network_budget": network,
            "proxy_binding": proxy,
            "frozen_files": frozen,
        }
        write_json(ack_path, ack)
        return plan_path, ack_path, plan

    def test_valid_plan_and_exact_ack_pass(self):
        result = verify_plan(self.plan_path, self.root, self.ack_path)
        self.assertEqual(result["status"], "PASS", result["errors"])
        self.assertEqual(result["side_effects"]["processes_started"], 0)
        self.assertFalse(result["side_effects"]["ledger_accessed"])

    def test_process_budget_counts_runner_and_live_powershell_child(self):
        self.assertEqual(EXPECTED_PROCESS_BUDGET["runner_starts"], 1)
        self.assertEqual(EXPECTED_PROCESS_BUDGET["powershell_starts"], 1)
        self.assertEqual(EXPECTED_PROCESS_BUDGET["total_process_starts"], 2)
        self.assertEqual(EXPECTED_PROCESS_BUDGET["max_concurrent_processes"], 2)

    def test_runner_proxy_binding_is_read_as_one_static_mapping(self):
        runner = self.root / "runner.py"
        self.assertEqual(
            module_function_dict_constant(runner, "check_proxy_process", "expected"),
            self.plan["proxy_binding"],
        )

    def test_runner_proxy_action_drift_is_rejected_before_ack_issuance(self):
        runner = self.root / "runner.py"
        source = runner.read_text(encoding="utf-8")
        source = source.replace(
            "use exact pre-existing listener only; do not start/stop/reconfigure",
            "use existing listener only; do not start/stop/reconfigure",
        )
        runner.write_text(source, encoding="utf-8")
        result = verify_plan(self.plan_path, self.root)
        self.assertEqual(result["status"], "BLOCKED")
        self.assertIn("RUNNER:PROXY_BINDING_PLAN_MISMATCH", result["errors"])
        self.assertFalse(result["side_effects"]["ack_created"])
        self.assertFalse(result["side_effects"]["ledger_accessed"])
        self.assertEqual(result["side_effects"]["processes_started"], 0)
        self.assertEqual(result["side_effects"]["network_calls"], 0)

    def test_runner_proxy_binding_rejects_one_character_plan_drift(self):
        self.plan["proxy_binding"]["action"] = self.plan["proxy_binding"]["action"][:-1] + "!"
        write_json(self.plan_path, self.plan)
        result = verify_plan(self.plan_path, self.root)
        self.assertEqual(result["status"], "BLOCKED")
        self.assertIn("RUNNER:PROXY_BINDING_PLAN_MISMATCH", result["errors"])

    def test_runner_proxy_binding_rejects_ambiguous_or_dynamic_mapping(self):
        runner = self.root / "runner.py"
        runner.write_text(
            runner.read_text(encoding="utf-8")
            + "\ndef check_proxy_process(plan, receipt):\n    expected = {}\n"
        , encoding="utf-8")
        self.assertIsNone(module_function_dict_constant(runner, "check_proxy_process", "expected"))

    def test_runner_proxy_binding_rejects_nested_reassignment(self):
        runner = self.root / "runner.py"
        source = runner.read_text(encoding="utf-8").replace(
            "    return True\n",
            "    if plan.get('replace'):\n        expected = {}\n"
            "    return True\n",
        )
        runner.write_text(source, encoding="utf-8")
        self.assertIsNone(module_function_dict_constant(runner, "check_proxy_process", "expected"))
        result = verify_plan(self.plan_path, self.root)
        self.assertIn("RUNNER:PROXY_BINDING_EXPECTATION_NOT_STATIC_OR_UNIQUE", result["errors"])

    def test_runner_proxy_binding_rejects_named_expression_reassignment(self):
        runner = self.root / "runner.py"
        source = runner.read_text(encoding="utf-8").replace(
            "    return True\n",
            "    return (expected := {}) == plan.get('proxy_binding')\n",
        )
        runner.write_text(source, encoding="utf-8")
        self.assertIsNone(module_function_dict_constant(runner, "check_proxy_process", "expected"))
        result = verify_plan(self.plan_path, self.root)
        self.assertIn("RUNNER:PROXY_BINDING_EXPECTATION_NOT_STATIC_OR_UNIQUE", result["errors"])

    def test_runner_proxy_binding_rejects_string_encoded_python_binders(self):
        runner = self.root / "runner.py"
        baseline = runner.read_text(encoding="utf-8")
        injections = {
            "match capture": "    match receipt:\n        case {'proxy': expected}:\n            pass\n",
            "exception target": "    try:\n        pass\n    except Exception as expected:\n        pass\n",
            "import alias": "    import os as expected\n",
        }
        for label, replacement in injections.items():
            with self.subTest(label=label):
                runner.write_text(baseline.replace(
                    "    if binding != expected:\n", replacement + "    if binding != expected:\n"
                ), encoding="utf-8")
                self.assertIsNone(module_function_dict_constant(runner, "check_proxy_process", "expected"))

    def test_runner_proxy_binding_rejects_scope_declaration(self):
        runner = self.root / "runner.py"
        source = runner.read_text(encoding="utf-8").replace(
            "def check_proxy_process(plan, receipt):\n",
            "def check_proxy_process(plan, receipt):\n    global expected\n",
        )
        runner.write_text(source, encoding="utf-8")
        self.assertIsNone(module_function_dict_constant(runner, "check_proxy_process", "expected"))

    def test_runner_proxy_binding_rejects_mapping_mutation_and_aliasing(self):
        runner = self.root / "runner.py"
        baseline = runner.read_text(encoding="utf-8")
        mutations = {
            "subscript assignment": "    expected['action'] = 'changed'\n",
            "subscript deletion": "    del expected['action']\n",
            "mutator method": "    expected.update({'action': 'changed'})\n",
            "alias": "    alias = expected\n",
        }
        for label, mutation in mutations.items():
            with self.subTest(label=label):
                source = baseline.replace("    if binding != expected:\n", mutation + "    if binding != expected:\n")
                runner.write_text(source, encoding="utf-8")
                self.assertIsNone(module_function_dict_constant(runner, "check_proxy_process", "expected"))

    def test_runner_proxy_binding_rejects_reflective_scope_access(self):
        runner = self.root / "runner.py"
        baseline = runner.read_text(encoding="utf-8")
        source = baseline.replace(
            "    if binding != expected:\n",
            "    locals()\n    if binding != expected:\n",
        )
        runner.write_text(source, encoding="utf-8")
        self.assertIsNone(module_function_dict_constant(runner, "check_proxy_process", "expected"))

    def test_runner_proxy_binding_rejects_vararg_shadow(self):
        runner = self.root / "runner.py"
        source = runner.read_text(encoding="utf-8").replace(
            "def check_proxy_process(plan, receipt):",
            "def check_proxy_process(plan, *expected):",
        )
        runner.write_text(source, encoding="utf-8")
        self.assertIsNone(module_function_dict_constant(runner, "check_proxy_process", "expected"))

    def test_historical_parser_files_do_not_shadow_runner_sibling(self):
        historical = self.root / "history" / "pe_import_parser.py"
        historical.parent.mkdir()
        historical.write_text("# historical parser\n", encoding="utf-8")
        self.plan["frozen_files"].append({
            "path": "history/pe_import_parser.py",
            "bytes": historical.stat().st_size,
            "sha256": sha(historical),
        })
        write_json(self.plan_path, self.plan)
        result = verify_plan(self.plan_path, self.root)
        self.assertNotIn("PARSER:RUNNER_SIBLING_SOURCE_NOT_FROZEN", result["errors"])

    def test_runner_sibling_parser_must_be_frozen(self):
        self.plan["frozen_files"] = [
            item for item in self.plan["frozen_files"] if item["path"] != "pe_import_parser.py"
        ]
        write_json(self.plan_path, self.plan)
        result = verify_plan(self.plan_path, self.root)
        self.assertIn("PARSER:RUNNER_SIBLING_SOURCE_NOT_FROZEN", result["errors"])

    def test_stale_runner_hash_claim_is_rejected_from_actual_bytes(self):
        self.plan["runner_sha256"] = "f" * 64
        write_json(self.plan_path, self.plan)
        result = verify_plan(self.plan_path, self.root, self.ack_path)
        self.assertIn("RUNNER:PLAN_SHA_MISMATCH", result["errors"])
        self.assertIn("ACK:PLAN_SHA256_MISMATCH", result["errors"])

    def test_mutated_frozen_runner_is_rejected(self):
        (self.root / "runner.py").write_bytes(b"MAX_ARCHIVE_BYTES = 1\nMAX_PE_PROCESSES = 10\n")
        result = verify_plan(self.plan_path, self.root, self.ack_path)
        self.assertIn("FROZEN_FILE:runner.py:BYTE_COUNT_MISMATCH", result["errors"])
        self.assertIn("FROZEN_FILE:runner.py:SHA256_MISMATCH", result["errors"])

    def test_manifest_file_tampering_is_rejected(self):
        with (self.root / "candidate-manifest.json").open("ab") as stream:
            stream.write(b" ")
        result = verify_plan(self.plan_path, self.root)
        self.assertIn("MANIFEST:PLAN_HASH_MISMATCH", result["errors"])

    def test_ack_plan_hash_mismatch_is_rejected(self):
        ack = json.loads(self.ack_path.read_text())
        ack["plan_sha256"] = "0" * 64
        write_json(self.ack_path, ack)
        result = verify_plan(self.plan_path, self.root, self.ack_path)
        self.assertIn("ACK:PLAN_SHA256_MISMATCH", result["errors"])

    def test_ack_runner_hash_mismatch_is_rejected(self):
        ack = json.loads(self.ack_path.read_text())
        ack["runner_sha256"] = "0" * 64
        write_json(self.ack_path, ack)
        result = verify_plan(self.plan_path, self.root, self.ack_path)
        self.assertIn("ACK:RUNNER_SHA256_MISMATCH", result["errors"])

    def test_repeated_runner_constant_fails_closed(self):
        runner = self.root / "runner.py"
        runner.write_text(runner.read_text() + "MAX_PE_PROCESSES = 10\n")
        self.assertIsNone(module_integer_constant(runner, "MAX_PE_PROCESSES"))

    def test_repeated_runner_string_constant_fails_closed(self):
        runner = self.root / "runner.py"
        runner.write_text(runner.read_text() + "EXPECTED_PROXY = 'http://example.invalid:9999'\n")
        self.assertIsNone(module_string_constant(runner, "EXPECTED_PROXY"))

    def test_runner_integer_expression_resolves_prior_module_constants(self):
        runner = self.root / "runner.py"
        runner.write_text("A = 2\nB = 3\nLIMIT = (A + 1) * (B + (A + 2) * B)\n")
        self.assertEqual(module_integer_constant(runner, "LIMIT"), 45)

    def test_unexpected_network_budget_field_is_rejected(self):
        self.plan["network_budget"]["unbounded_retry"] = True
        write_json(self.plan_path, self.plan)
        result = verify_plan(self.plan_path, self.root, self.ack_path)
        self.assertIn("NETWORK:BOUNDED_REQUEST_BUDGET_MISMATCH", result["errors"])

    def test_proxy_scheme_and_connection_count_are_checked(self):
        self.plan["network_budget"]["proxy"]["scheme"] = "socks5"
        self.plan["network_budget"]["proxy"]["connections"] = 0
        write_json(self.plan_path, self.plan)
        result = verify_plan(self.plan_path, self.root, self.ack_path)
        self.assertIn("NETWORK:PROXY_PLAN_ACK_IDENTITY_MISMATCH", result["errors"])

    def test_plan_self_hash_placeholder_is_rejected(self):
        self.plan["plan_sha256"] = "PENDING"
        write_json(self.plan_path, self.plan)
        result = verify_plan(self.plan_path, self.root)
        self.assertIn("PLAN:SELF_HASH_FIELD_NOT_AUTHORITATIVE", result["errors"])

    def test_wrong_raw_output_root_is_rejected(self):
        self.plan["raw_output_root"] = "elsewhere/raw"
        write_json(self.plan_path, self.plan)
        result = verify_plan(self.plan_path, self.root, self.ack_path)
        self.assertIn("PLAN:RAW_OUTPUT_ROOT_MISMATCH", result["errors"])

    def test_plan_must_be_at_runner_expected_path(self):
        alternate = self.root / "alternate.json"
        write_json(alternate, self.plan)
        result = verify_plan(alternate, self.root)
        self.assertIn("PLAN:NOT_AT_RUNNER_EXPECTED_PATH", result["errors"])


if __name__ == "__main__":
    unittest.main()
