"""Protocol tests plus an ACK-gated finite fixture process class."""
import json
import hashlib
import io
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

from tools.v0_s3_supervisor import (
    SCHEMA, ParentSupervisor, SupervisionProtocol, SupervisionProtocolError,
)
from tools.v0_s3_quality_worker import ProtocolWriter, WorkerContext, WorkerError


# The separately guarded CPU runner sets these only after verifying the exact
# candidate-bound machine ACK. Direct unittest discovery must never start a
# fixture process.
FIXTURE_PROCESS_ACK_VALIDATED = False
FIXTURE_RUNTIME_ROOT = None
FIXTURE_PROCESS_RUNS = []


def row_plan():
    return [{"asset_id": f"SYN-I{i:02d}", "ordinal": i} for i in range(1, 17)]


def message(sequence, event, payload, *, run="s3-test", candidate="a" * 40,
            authorization="b" * 64):
    return (json.dumps({"schema": SCHEMA, "run_id": run,
        "candidate_sha": candidate, "authorization_sha256": authorization,
        "sequence": sequence, "event": event, "payload": payload},
        allow_nan=False, separators=(",", ":")).encode() + b"\n")


def completed_protocol(terminal_reference="temp/s3-quality/canonical.json"):
    protocol = SupervisionProtocol(run_id="s3-test", candidate_sha="a" * 40,
        authorization_sha256="b" * 64, row_plan=row_plan())
    protocol.accept(message(1, "STARTED", {"worker_entry_sha256": "c" * 64,
        "request_sha256": "d" * 64}))
    sequence = 2
    for row in row_plan():
        protocol.accept(message(sequence, "ROW_STARTED", row)); sequence += 1
        protocol.accept(message(sequence, "HISTORY_WAIT_STARTED",
            {**row, "prompt_id": f"prompt-{row['ordinal']}"})); sequence += 1
        protocol.accept(message(sequence, "ROW_FINISHED",
            {**row, "status": "BLOCKED"})); sequence += 1
    protocol.accept(message(sequence, "TERMINAL", {
        "receipt_reference": terminal_reference,
        "receipt_sha256": "e" * 64, "receipt_bytes": 1024}))
    return protocol


class SupervisionProtocolTests(unittest.TestCase):
    def new_protocol(self):
        return SupervisionProtocol(run_id="s3-test", candidate_sha="a" * 40,
            authorization_sha256="b" * 64, row_plan=row_plan())

    def start(self, protocol):
        protocol.accept(message(1, "STARTED", {"worker_entry_sha256": "c" * 64,
            "request_sha256": "d" * 64}))

    def test_complete_fixed_sixteen_row_stream_is_terminal_not_stage_pass(self):
        protocol = completed_protocol()
        state = protocol.snapshot()
        self.assertTrue(state["terminal"])
        self.assertEqual(state["row_finished"], list(range(1, 17)))
        self.assertFalse(state["stage_pass_claim"])

    def test_duplicate_json_key_is_rejected(self):
        protocol = self.new_protocol()
        with self.assertRaises(SupervisionProtocolError):
            protocol.accept(b'{"schema":"x","schema":"y"}\n')

    def test_unknown_message_field_is_rejected(self):
        protocol = self.new_protocol()
        value = {"schema": SCHEMA, "run_id": "s3-test", "candidate_sha": "a" * 40,
            "authorization_sha256": "b" * 64, "sequence": 1,
            "event": "STARTED", "payload": {}, "extra": True}
        with self.assertRaises(SupervisionProtocolError):
            protocol.accept(json.dumps(value).encode() + b"\n")

    def test_wrong_identity_and_sequence_are_rejected(self):
        protocol = self.new_protocol()
        with self.assertRaises(SupervisionProtocolError):
            protocol.accept(message(1, "STARTED", {"worker_entry_sha256": "c" * 64,
                "request_sha256": "d" * 64}, candidate="0" * 40))
        with self.assertRaises(SupervisionProtocolError):
            protocol.accept(message(2, "STARTED", {"worker_entry_sha256": "c" * 64,
                "request_sha256": "d" * 64}))

    def test_rows_cannot_be_reordered_or_substituted(self):
        protocol = self.new_protocol(); self.start(protocol)
        with self.assertRaises(SupervisionProtocolError):
            protocol.accept(message(2, "ROW_STARTED", {"asset_id": "SYN-I02", "ordinal": 2}))
        with self.assertRaises(SupervisionProtocolError):
            protocol.accept(message(2, "ROW_STARTED", {"asset_id": "OTHER", "ordinal": 1}))

    def test_history_start_is_single_and_requires_row_start(self):
        protocol = self.new_protocol(); self.start(protocol)
        row = {"asset_id": "SYN-I01", "ordinal": 1}
        with self.assertRaises(SupervisionProtocolError):
            protocol.accept(message(2, "HISTORY_WAIT_STARTED", {**row, "prompt_id": "p1"}))
        protocol.accept(message(2, "ROW_STARTED", row))
        protocol.accept(message(3, "HISTORY_WAIT_STARTED", {**row, "prompt_id": "p1"}))
        with self.assertRaises(SupervisionProtocolError):
            protocol.accept(message(4, "HISTORY_WAIT_STARTED", {**row, "prompt_id": "p2"}))

    def test_terminal_cannot_claim_before_all_rows_or_escape_root(self):
        protocol = self.new_protocol(); self.start(protocol)
        payload = {"receipt_reference": "temp/receipt.json",
            "receipt_sha256": "e" * 64, "receipt_bytes": 64}
        with self.assertRaises(SupervisionProtocolError):
            protocol.accept(message(2, "TERMINAL", payload))
        with self.assertRaises(SupervisionProtocolError):
            completed_protocol("../../foreign.json")

    def test_message_limit_and_nonfinite_json_are_rejected(self):
        protocol = self.new_protocol()
        with self.assertRaises(SupervisionProtocolError):
            protocol.accept(b" " * (32 * 1024 + 1))
        with self.assertRaises(SupervisionProtocolError):
            protocol.accept(b'{"schema":NaN}\n')

    def test_exact_message_count_and_one_over(self):
        protocol = self.new_protocol(); self.start(protocol)
        for sequence in range(2, 1025):
            protocol.accept(message(sequence, "PROGRESS",
                {"completed_rows": 0, "current_ordinal": None}))
        with self.assertRaises(SupervisionProtocolError):
            protocol.accept(message(1025, "PROGRESS",
                {"completed_rows": 0, "current_ordinal": None}))


class ParentWorkerCompositionTests(unittest.TestCase):
    def context_value(self, root):
        info = root.stat()
        dependency_dir = root / "deps"
        dependency_dir.mkdir()
        dependency = dependency_dir / "bound.py"
        dependency.write_bytes(b"# fixed dependency\n")
        manifest = {"schema": "lvw.s3-dependency-path-manifest/1",
            "scope": "named_files_only_not_a_transitive_seal",
            "path": str(dependency_dir), "files": [{"path": str(dependency),
                "sha256": hashlib.sha256(dependency.read_bytes()).hexdigest()}]}
        manifest_path = root / "dependency-manifest.json"
        manifest_raw = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
        manifest_path.write_bytes(manifest_raw)
        return {"schema": "lvw.s3-quality-worker-context/1", "run_id": "s3-test",
            "candidate_sha": "a" * 40, "authorization_sha256": "b" * 64,
            "root": str(root), "root_identity": [info.st_dev, info.st_ino],
            "projection_path": str(root / "projection.json"), "projection_sha256": "c" * 64,
            "source_identity_path": str(root / "sources.json"), "source_identity_sha256": "d" * 64,
            "parent_budget_path": str(root / "budget.json"), "parent_budget_sha256": "e" * 64,
            "binding_path": str(root / "binding.json"), "binding_sha256": "f" * 64,
            "dependency_manifest_path": str(manifest_path),
            "dependency_manifest_sha256": hashlib.sha256(manifest_raw).hexdigest(),
            "dependency_path": str(dependency_dir), "driver": "native",
            "driver_arguments": {key: "/fixed/" + key for key in (
                "powershell", "comfy_main", "comfy_python", "ollama_exe",
                "ffmpeg_exe", "nvidia_exe")},
            "listener_bindings": [
                {"port": port, "pid": port, "start_ticks": 10,
                 "wrapper_pid": port + 1, "wrapper_start_ticks": 11,
                 "executable_path": "/fixed/executable.exe"}
                for port in (8191, 11434)],
            "sampler_binding": {"directory": str(root / "resource-sampler"),
                "identity": [1, 2], "pid": 123, "start_ticks": 456,
                "scope": "COMFY_AND_OLLAMA"},
            "canonical_receipt_reference": "temp/s3-quality/qd-receipt.json",
            "context_sha256": "0" * 64}

    def test_context_rejects_root_replacement_and_extra_keys(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            value = self.context_value(root)
            self.assertEqual(WorkerContext(value).value["run_id"], "s3-test")
            value["extra"] = True
            with self.assertRaises(WorkerError):
                WorkerContext(value)
            value.pop("extra")
            value["root_identity"] = [0, 0]
            with self.assertRaises(WorkerError):
                WorkerContext(value)

    def test_dependency_manifest_is_explicit_and_confined(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            value = self.context_value(root)
            context = WorkerContext(value)
            self.assertEqual(context.dependencies()["scope"],
                             "named_files_only_not_a_transitive_seal")
            outside = root.parent / (root.name + "-outside.py")
            try:
                outside.write_bytes(b"outside")
                manifest = json.loads(Path(value["dependency_manifest_path"]).read_text())
                manifest["files"][0] = {"path": str(outside),
                    "sha256": hashlib.sha256(b"outside").hexdigest()}
                raw = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
                Path(value["dependency_manifest_path"]).write_bytes(raw)
                value["dependency_manifest_sha256"] = hashlib.sha256(raw).hexdigest()
                with self.assertRaises(WorkerError):
                    WorkerContext(value).dependencies()
            finally:
                outside.unlink(missing_ok=True)

    def test_worker_fixed_rows_drive_parent_protocol(self):
        with tempfile.TemporaryDirectory() as temporary:
            value = self.context_value(Path(temporary))
            value["context_sha256"] = "d" * 64
            context = WorkerContext(value)
            output = io.BytesIO()
            writer = ProtocolWriter(output, context=context, entry_sha256="c" * 64)
            writer.emit("STARTED", {"worker_entry_sha256": "c" * 64,
                "request_sha256": "d" * 64})
            rows = [{"asset_id": row["asset_id"], "ordinal": row["ordinal"],
                     "execution_status": "BLOCKED"} for row in row_plan()]
            writer.complete_unreported_rows(rows)
            protocol = SupervisionProtocol(run_id="s3-test", candidate_sha="a" * 40,
                authorization_sha256="b" * 64, row_plan=row_plan())
            for line in output.getvalue().splitlines(keepends=True):
                protocol.accept(line)
            self.assertEqual(protocol.snapshot()["row_finished"], list(range(1, 17)))
            self.assertFalse(protocol.snapshot()["stage_pass_claim"])

    def test_parent_reads_only_sealed_regular_receipt_relative_to_root(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            directory = root / "temp" / "s3-quality"
            directory.mkdir(parents=True)
            receipt = directory / "qd-receipt.json"
            raw = b'{"decision":"NOT_STAGE_PASS"}\n'
            receipt.write_bytes(raw)
            root_info = root.stat()
            supervisor = ParentSupervisor(run_id="s3-test", candidate_sha="a" * 40,
                authorization_sha256="b" * 64, row_plan=row_plan(),
                python_path="/unused", python_sha256="c" * 64,
                worker_path="/unused", worker_sha256="d" * 64,
                context_path="/unused", context_sha256="e" * 64,
                root=str(root), journal_path=str(root / "temp" / "s3-supervision" / "journal.jsonl"),
                root_identity=[root_info.st_dev, root_info.st_ino],
                child_deadline=100)
            supervisor._verify_terminal_receipt({
                "receipt_reference": "temp/s3-quality/qd-receipt.json",
                "receipt_sha256": hashlib.sha256(raw).hexdigest(),
                "receipt_bytes": len(raw)})
            self.assertTrue(supervisor.terminal_receipt["read_by_parent"])
            link = directory / "linked.json"
            link.symlink_to(receipt)
            with self.assertRaises(SupervisionProtocolError):
                supervisor._verify_terminal_receipt({
                    "receipt_reference": "temp/s3-quality/linked.json",
                    "receipt_sha256": hashlib.sha256(raw).hexdigest(),
                    "receipt_bytes": len(raw)})

    def test_parent_persists_fixed_plan_and_raw_stream_files_before_spawn(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "temp").mkdir()
            root_info = root.stat()
            supervisor = ParentSupervisor(run_id="s3-test", candidate_sha="a" * 40,
                authorization_sha256="b" * 64, row_plan=row_plan(),
                python_path="/unused", python_sha256="c" * 64,
                worker_path="/unused", worker_sha256="d" * 64,
                context_path="/unused", context_sha256="e" * 64,
                root=str(root),
                journal_path=str(root / "temp" / "s3-supervision" / "journal.jsonl"),
                root_identity=[root_info.st_dev, root_info.st_ino], child_deadline=100)
            supervisor._open_journal()
            evidence = root / "temp" / "s3-supervision"
            self.assertIsNone(supervisor.process)
            self.assertTrue((evidence / "worker.stdout.jsonl").is_file())
            self.assertTrue((evidence / "worker.stderr.log").is_file())
            supervisor._journal_fd and os.fsync(supervisor._journal_fd)
            plan = json.loads((evidence / "journal.jsonl").read_text().splitlines()[0])
            self.assertEqual(plan["event"], "PLAN_SEALED")
            self.assertEqual(plan["payload"]["fixed_denominator"], 16)
            supervisor._close_evidence_handles()

    def test_parent_defers_journal_and_stream_persistence_until_worker_exit(self):
        class ProcessState:
            returncode = None
            def poll(self): return self.returncode

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "temp").mkdir()
            root_info = root.stat()
            supervisor = ParentSupervisor(run_id="s3-test", candidate_sha="a" * 40,
                authorization_sha256="b" * 64, row_plan=row_plan(),
                python_path="/unused", python_sha256="c" * 64,
                worker_path="/unused", worker_sha256="d" * 64,
                context_path="/unused", context_sha256="e" * 64,
                root=str(root),
                journal_path=str(root / "temp" / "s3-supervision" / "journal.jsonl"),
                root_identity=[root_info.st_dev, root_info.st_ino], child_deadline=100)
            supervisor._open_journal()
            evidence = root / "temp" / "s3-supervision"
            before = (evidence / "journal.jsonl").read_bytes()
            process = ProcessState()
            supervisor.process = process
            with self.assertRaisesRegex(SupervisionProtocolError,
                                        "PARENT_EVIDENCE_FLUSH_WHILE_WORKER_ACTIVE"):
                supervisor._journal("WORKER_STARTED", {"stage_pass_claim": False}, flush=True)
            supervisor._stdout_capture.extend(b'{"event":"ROW_STARTED"}\n')
            self.assertEqual((evidence / "journal.jsonl").read_bytes(), before)
            self.assertEqual((evidence / "worker.stdout.jsonl").read_bytes(), b"")
            process.returncode = 0
            supervisor._flush_evidence()
            rows = [json.loads(line) for line in (evidence / "journal.jsonl").read_text().splitlines()]
            self.assertEqual([row["event"] for row in rows], ["PLAN_SEALED", "WORKER_STARTED"])
            self.assertIn(b"ROW_STARTED", (evidence / "worker.stdout.jsonl").read_bytes())
            supervisor._close_evidence_handles()

    def test_production_command_refuses_nonproduction_fixture_worker(self):
        fixture = Path(__file__).parent / "fixtures" / "v0_s3_supervisor_fixture.py"
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "temp").mkdir()
            context = root / "fixture-context.json"
            context.write_bytes(b"{}")
            root_info = root.stat()
            supervisor = ParentSupervisor(run_id="s3-test", candidate_sha="a" * 40,
                authorization_sha256="b" * 64, row_plan=row_plan(),
                python_path=str(Path(sys.executable).resolve(strict=True)),
                python_sha256=hashlib.sha256(
                    Path(sys.executable).resolve(strict=True).read_bytes()).hexdigest(),
                worker_path=str(fixture),
                worker_sha256=hashlib.sha256(fixture.read_bytes()).hexdigest(),
                context_path=str(context),
                context_sha256=hashlib.sha256(context.read_bytes()).hexdigest(),
                root=str(root),
                journal_path=str(root / "temp" / "s3-supervision" / "journal.jsonl"),
                root_identity=[root_info.st_dev, root_info.st_ino], child_deadline=100)
            with self.assertRaisesRegex(SupervisionProtocolError,
                                        "FIXED_QUALITY_WORKER_REQUIRED"):
                supervisor._command()


class _FixtureParentSupervisor(ParentSupervisor):
    """Test-only command seam; production ParentSupervisor never permits it."""
    def _command(self):
        python = self._sealed_file(*self.paths["python"], limit=64 * 1024 * 1024)
        fixture = self._sealed_file(*self.paths["worker"], limit=2 * 1024 * 1024)
        context = self._sealed_file(*self.paths["context"], limit=1024 * 1024)
        expected = (Path(__file__).parent / "fixtures" /
                    "v0_s3_supervisor_fixture.py").resolve(strict=True)
        if fixture != expected:
            raise SupervisionProtocolError("TEST_FIXTURE_PATH_MISMATCH")
        if not self.root.is_absolute() or not self.root.is_dir() or self.root.is_symlink():
            raise SupervisionProtocolError("RUN_ROOT_INVALID")
        return [str(python), "-I", "-S", "-B", str(fixture), "--context",
                str(context), "--context-sha256", self.paths["context"][1]]


class FiniteFixtureProcessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not FIXTURE_PROCESS_ACK_VALIDATED:
            raise unittest.SkipTest("finite S3 fixture process ACK required")

    def make_case(self, scenario):
        if FIXTURE_RUNTIME_ROOT is None or not FIXTURE_PROCESS_ACK_VALIDATED:
            raise RuntimeError("S3_FIXTURE_PROCESS_ACK_REQUIRED")
        base = Path(FIXTURE_RUNTIME_ROOT).resolve(strict=True)
        root = base / scenario
        root.mkdir(mode=0o700)
        (root / "temp" / "s3-quality").mkdir(parents=True)
        receipt_path = root / "temp" / "s3-quality" / "qd-receipt.json"
        receipt_raw = b'{"decision":"FIXTURE_NOT_STAGE_PASS"}\n'
        if scenario != "blocking_persistence":
            receipt_path.write_bytes(receipt_raw)
        fixture = Path(__file__).parent / "fixtures" / "v0_s3_supervisor_fixture.py"
        fixture_sha = hashlib.sha256(fixture.read_bytes()).hexdigest()
        rows = row_plan()
        value = {
            "schema": "lvw.s3-supervisor-fixture/1",
            "scenario": scenario,
            "run_id": "s3-fixture-" + scenario,
            "candidate_sha": "a" * 40,
            "authorization_sha256": "b" * 64,
            "run_root": str(root),
            "worker_sha256": fixture_sha,
            "rows": rows,
            "receipt_reference": "temp/s3-quality/qd-receipt.json",
            "receipt_sha256": hashlib.sha256(receipt_raw).hexdigest(),
            "receipt_bytes": len(receipt_raw),
        }
        context_path = root / "temp" / "worker-context.json"
        context_raw = json.dumps(value, sort_keys=True, separators=(",", ":"),
                                 allow_nan=False).encode("utf-8")
        context_path.write_bytes(context_raw)
        info = root.stat()
        supervisor = _FixtureParentSupervisor(
            run_id=value["run_id"], candidate_sha=value["candidate_sha"],
            authorization_sha256=value["authorization_sha256"], row_plan=rows,
            python_path=str(Path(sys.executable).resolve(strict=True)),
            python_sha256=hashlib.sha256(
                Path(sys.executable).resolve(strict=True).read_bytes()).hexdigest(),
            worker_path=str(fixture), worker_sha256=fixture_sha,
            context_path=str(context_path),
            context_sha256=hashlib.sha256(context_raw).hexdigest(),
            root=str(root), root_identity=[info.st_dev, info.st_ino],
            journal_path=str(root / "temp" / "s3-supervision" / "journal.jsonl"),
            child_deadline=time.monotonic() + 5.0,
            phase_timeout_seconds=(1.0 if scenario in {
                "blocking_callback", "blocking_persistence"} else 4.0),
            history_timeout_seconds=0.25,
            grace_seconds=0.15)
        FIXTURE_PROCESS_RUNS.append({"scenario": scenario, "root": str(root),
                                     "supervisor": supervisor})
        return root, supervisor

    def test_real_fixture_completes_bound_protocol_not_stage_pass(self):
        root, supervisor = self.make_case("complete")
        result = supervisor.run()
        self.assertEqual(result["exit_code"], 0)
        self.assertEqual(result["decision"], "WORKER_TERMINAL_RECEIPT_VERIFIED_NOT_STAGE_PASS")
        self.assertTrue(supervisor._terminal_verified)
        self.assertEqual(supervisor.protocol.row_finished, set(range(1, 17)))
        self.assertFalse(supervisor.protocol.snapshot()["stage_pass_claim"])
        self.assertTrue((root / "temp" / "s3-supervision" / "journal.jsonl").is_file())

    def test_real_fixture_history_timeout_kills_held_child(self):
        _root, supervisor = self.make_case("hang_after_history")
        with self.assertRaisesRegex(SupervisionProtocolError, "HISTORY_DEADLINE_EXCEEDED"):
            supervisor.run()
        self.assertTrue(supervisor.termination["requested"])
        self.assertTrue(supervisor.termination["exit_confirmed"])
        self.assertEqual(supervisor.termination["external_native_cleanup"], "UNPROVEN")
        self.assertFalse(supervisor._terminal_verified)

    def test_blocking_quality_authorize_callback_is_stopped_in_held_child(self):
        """I08: the production QualityPhase callback is invoked, then held."""
        root, supervisor = self.make_case("blocking_callback")
        with self.assertRaisesRegex(SupervisionProtocolError,
                                    "WORKER_DEADLINE_EXCEEDED"):
            supervisor.run()
        self.assertTrue(supervisor.termination["requested"])
        self.assertTrue(supervisor.termination["exit_confirmed"])
        self.assertFalse(supervisor._terminal_verified)
        stderr = (root / "temp" / "s3-supervision" / "worker.stderr.log").read_bytes()
        self.assertIn(b"S3_FIXTURE_BLOCKED_QUALITY_CALLBACK_ENTERED", stderr)

    def test_blocked_quality_receipt_fsync_is_stopped_in_held_child(self):
        """I09: the production receipt staging path reaches blocked fsync."""
        root, supervisor = self.make_case("blocking_persistence")
        with self.assertRaisesRegex(SupervisionProtocolError,
                                    "WORKER_DEADLINE_EXCEEDED"):
            supervisor.run()
        self.assertTrue(supervisor.termination["requested"])
        self.assertTrue(supervisor.termination["exit_confirmed"])
        self.assertFalse(supervisor._terminal_verified)
        stderr = (root / "temp" / "s3-supervision" / "worker.stderr.log").read_bytes()
        self.assertIn(b"S3_FIXTURE_BLOCKED_RECEIPT_FSYNC_ENTERED", stderr)
        staged = root / "temp" / "s3-quality" / "qd-receipt.staging"
        canonical = root / "temp" / "s3-quality" / "qd-receipt.json"
        self.assertTrue(staged.is_file())
        self.assertGreater(staged.stat().st_size, 0)
        self.assertFalse(canonical.exists())

    def test_real_fixture_wrong_identity_is_refused_and_exit_recorded(self):
        _root, supervisor = self.make_case("wrong_identity")
        with self.assertRaisesRegex(SupervisionProtocolError,
                                    "WORKER_START_BINDING_MISMATCH"):
            supervisor.run()
        self.assertIsNotNone(supervisor.process.poll())
        self.assertFalse(supervisor._terminal_verified)


if __name__ == "__main__":
    unittest.main()
