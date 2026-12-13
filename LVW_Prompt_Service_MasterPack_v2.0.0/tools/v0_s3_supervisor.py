"""Strict parent-side protocol state for the fixed S3 quality worker.

The production parent starts only the fixed S3 quality worker after a sealed
command plan exists. Protocol-only checks remain zero-process; finite fixture
process checks live behind their separately authorized runner.
"""
from __future__ import annotations

import errno
import hashlib
import json
import math
import os
import re
import selectors
import stat
import subprocess
import time
from pathlib import Path


SCHEMA = "lvw.s3-supervision/1"
PROTOCOL_SCHEMA = SCHEMA
MAX_MESSAGE_BYTES = 32 * 1024
MAX_MESSAGES = 1024
MAX_PARENT_EVIDENCE_BYTES = 8 * 1024 * 1024
EVENTS = {"STARTED", "ROW_STARTED", "HISTORY_WAIT_STARTED",
          "ROW_FINISHED", "PROGRESS", "TERMINAL"}
TOP_KEYS = {"schema", "run_id", "candidate_sha", "authorization_sha256",
            "sequence", "event", "payload"}


class SupervisionProtocolError(ValueError):
    pass


def _decode(raw):
    if not isinstance(raw, bytes) or not raw or len(raw) > MAX_MESSAGE_BYTES:
        raise SupervisionProtocolError("MESSAGE_SIZE_INVALID")
    if not raw.endswith(b"\n") or raw.count(b"\n") != 1:
        raise SupervisionProtocolError("MESSAGE_LINE_INVALID")

    def pairs(items):
        value = {}
        for key, item in items:
            if key in value:
                raise SupervisionProtocolError("DUPLICATE_JSON_KEY")
            value[key] = item
        return value

    try:
        value = json.loads(raw[:-1].decode("utf-8", "strict"),
            object_pairs_hook=pairs,
            parse_constant=lambda _value: (_ for _ in ()).throw(
                SupervisionProtocolError("NONFINITE_JSON_VALUE")))
    except SupervisionProtocolError:
        raise
    except (UnicodeError, ValueError, TypeError) as error:
        raise SupervisionProtocolError("MESSAGE_JSON_INVALID") from error
    if not isinstance(value, dict) or set(value) != TOP_KEYS:
        raise SupervisionProtocolError("MESSAGE_SCHEMA_KEYS_INVALID")
    return value


class SupervisionProtocol:
    """Validate ordered messages against the presealed sixteen-row plan."""

    def __init__(self, *, run_id, candidate_sha, authorization_sha256, row_plan):
        if (not isinstance(run_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}", run_id)
                or not isinstance(candidate_sha, str) or not re.fullmatch(r"[0-9a-f]{40}", candidate_sha)
                or not isinstance(authorization_sha256, str)
                or not re.fullmatch(r"[0-9a-f]{64}", authorization_sha256)):
            raise SupervisionProtocolError("IDENTITY_INVALID")
        if not isinstance(row_plan, list) or len(row_plan) != 16:
            raise SupervisionProtocolError("FIXED_ROW_PLAN_INVALID")
        normalized = []
        for ordinal, row in enumerate(row_plan, 1):
            if (not isinstance(row, dict) or set(row) != {"asset_id", "ordinal"}
                    or row.get("ordinal") != ordinal
                    or not isinstance(row.get("asset_id"), str)
                    or not row["asset_id"] or len(row["asset_id"]) > 80):
                raise SupervisionProtocolError("FIXED_ROW_PLAN_INVALID")
            normalized.append(dict(row))
        if len({row["asset_id"] for row in normalized}) != 16:
            raise SupervisionProtocolError("FIXED_ROW_PLAN_DUPLICATE_ASSET")
        self.identity = {"schema": SCHEMA, "run_id": run_id,
            "candidate_sha": candidate_sha,
            "authorization_sha256": authorization_sha256}
        self.row_plan = tuple(normalized)
        self.messages = 0
        self.started = False
        self.terminal = False
        self.next_row = 1
        self.row_started = set()
        self.history_started = set()
        self.row_finished = set()
        self.last_progress = (0, 0)
        self.terminal_payload = None

    @staticmethod
    def _keys(payload, expected, code):
        if not isinstance(payload, dict) or set(payload) != expected:
            raise SupervisionProtocolError(code)

    def _row(self, payload, extra_keys, code):
        expected = {"asset_id", "ordinal"} | extra_keys
        self._keys(payload, expected, code)
        ordinal = payload.get("ordinal")
        if type(ordinal) is not int or not 1 <= ordinal <= 16:
            raise SupervisionProtocolError(code)
        row = self.row_plan[ordinal - 1]
        if payload.get("asset_id") != row["asset_id"]:
            raise SupervisionProtocolError("ROW_IDENTITY_MISMATCH")
        return ordinal

    def accept(self, raw):
        if self.terminal:
            raise SupervisionProtocolError("MESSAGE_AFTER_TERMINAL")
        value = _decode(raw)
        if self.messages >= MAX_MESSAGES:
            raise SupervisionProtocolError("MESSAGE_COUNT_LIMIT")
        sequence = value.get("sequence")
        if type(sequence) is not int or sequence != self.messages + 1:
            raise SupervisionProtocolError("MESSAGE_SEQUENCE_INVALID")
        if any(value.get(key) != expected for key, expected in self.identity.items()):
            raise SupervisionProtocolError("MESSAGE_IDENTITY_MISMATCH")
        event = value.get("event")
        payload = value.get("payload")
        if event not in EVENTS:
            raise SupervisionProtocolError("MESSAGE_EVENT_INVALID")
        if not self.started and event != "STARTED":
            raise SupervisionProtocolError("WORKER_NOT_STARTED")
        if self.started and event == "STARTED":
            raise SupervisionProtocolError("WORKER_START_REPLAY")

        if event == "STARTED":
            self._keys(payload, {"worker_entry_sha256", "request_sha256"}, "STARTED_PAYLOAD_INVALID")
            for key in ("worker_entry_sha256", "request_sha256"):
                if not isinstance(payload[key], str) or not re.fullmatch(r"[0-9a-f]{64}", payload[key]):
                    raise SupervisionProtocolError("STARTED_PAYLOAD_INVALID")
            self.started = True
        elif event == "ROW_STARTED":
            ordinal = self._row(payload, set(), "ROW_STARTED_PAYLOAD_INVALID")
            if ordinal != self.next_row or ordinal in self.row_started:
                raise SupervisionProtocolError("ROW_START_ORDER_INVALID")
            self.row_started.add(ordinal)
        elif event == "HISTORY_WAIT_STARTED":
            ordinal = self._row(payload, {"prompt_id"}, "HISTORY_START_PAYLOAD_INVALID")
            prompt_id = payload.get("prompt_id")
            if (ordinal not in self.row_started or ordinal in self.history_started
                    or not isinstance(prompt_id, str) or not prompt_id or len(prompt_id) > 256):
                raise SupervisionProtocolError("HISTORY_START_ORDER_INVALID")
            self.history_started.add(ordinal)
        elif event == "ROW_FINISHED":
            ordinal = self._row(payload, {"status"}, "ROW_FINISHED_PAYLOAD_INVALID")
            if (ordinal not in self.row_started or ordinal in self.row_finished
                    or payload.get("status") not in {"PASS", "FAIL", "BLOCKED", "UNKNOWN"}):
                raise SupervisionProtocolError("ROW_FINISH_ORDER_INVALID")
            if ordinal < self.next_row:
                raise SupervisionProtocolError("ROW_FINISH_ORDER_INVALID")
            self.row_finished.add(ordinal)
            self.next_row = ordinal + 1
        elif event == "PROGRESS":
            self._keys(payload, {"completed_rows", "current_ordinal"}, "PROGRESS_PAYLOAD_INVALID")
            completed = payload.get("completed_rows")
            current = payload.get("current_ordinal")
            if (type(completed) is not int or not 0 <= completed <= 16
                    or (current is not None and (type(current) is not int or not 1 <= current <= 16))
                    or completed < self.last_progress[0]
                    or (completed == self.last_progress[0] and current is not None
                        and self.last_progress[1] is not None and current < self.last_progress[1])):
                raise SupervisionProtocolError("PROGRESS_REGRESSION")
            self.last_progress = (completed, current)
        elif event == "TERMINAL":
            self._keys(payload, {"receipt_reference", "receipt_sha256", "receipt_bytes"},
                       "TERMINAL_PAYLOAD_INVALID")
            reference = payload.get("receipt_reference")
            digest = payload.get("receipt_sha256")
            size = payload.get("receipt_bytes")
            if (not isinstance(reference, str) or not reference or len(reference) > 512
                    or reference.startswith(("/", "\\")) or ".." in reference.replace("\\", "/").split("/")
                    or "\\" in reference or not re.fullmatch(r"[0-9a-f]{64}", str(digest))
                    or type(size) is not int or not 1 <= size <= 8 * 1024 * 1024
                    or self.row_finished != set(range(1, 17))):
                raise SupervisionProtocolError("TERMINAL_RECEIPT_REFERENCE_INVALID")
            self.terminal = True
            self.terminal_payload = dict(payload)
        self.messages += 1
        return dict(value)

    def snapshot(self):
        return {"messages": self.messages, "started": self.started,
            "row_started": sorted(self.row_started),
            "history_started": sorted(self.history_started),
            "row_finished": sorted(self.row_finished),
            "terminal": self.terminal,
            "stage_pass_claim": False}


class ParentSupervisor:
    """Run only the fixed quality worker and retain its original process handle.

    The worker can observe and report; it cannot select an executable, widen
    the row plan, or authorize native service cleanup. A terminated worker is
    never evidence that the Windows services, their descendants, or GPU work
    have stopped. Those remain with the existing lifecycle owner.
    """

    def __init__(self, *, run_id, candidate_sha, authorization_sha256,
                 row_plan, python_path, python_sha256, worker_path,
                 worker_sha256, context_path, context_sha256, root,
                 root_identity, journal_path,
                 child_deadline, phase_timeout_seconds=10800,
                 history_timeout_seconds=600, grace_seconds=5.0,
                 clock=None, popen=None):
        self.protocol = SupervisionProtocol(run_id=run_id,
            candidate_sha=candidate_sha,
            authorization_sha256=authorization_sha256, row_plan=row_plan)
        self.identity = (run_id, candidate_sha, authorization_sha256)
        self.paths = {
            "python": (python_path, python_sha256),
            "worker": (worker_path, worker_sha256),
            "context": (context_path, context_sha256),
        }
        self.root = Path(root)
        self.journal_path = Path(journal_path)
        if (not isinstance(root_identity, (list, tuple)) or len(root_identity) != 2
                or any(type(value) is not int or value < 0 for value in root_identity)):
            raise SupervisionProtocolError("RUN_ROOT_IDENTITY_INVALID")
        self.root_identity = tuple(root_identity)
        self.clock = clock or time.monotonic
        self.popen = popen or subprocess.Popen
        self.child_deadline = child_deadline
        self.phase_timeout_seconds = phase_timeout_seconds
        self.history_timeout_seconds = history_timeout_seconds
        self.grace_seconds = grace_seconds
        self.process = None
        self.terminal_receipt = None
        self._terminal_verified = False
        self.worker_birth = None
        self.started_at = None
        self.phase_deadline = None
        self.history_deadlines = {}
        self.stdout_bytes = 0
        self.stderr_bytes = 0
        self.stdout_buffer = bytearray()
        self.stderr_prefix = bytearray()
        self.messages = []
        self.termination = {"requested": False, "exit_confirmed": False,
                            "external_native_cleanup": "UNPROVEN"}
        self._journal_fd = None
        self._evidence_dir_fd = None
        self._stdout_log_fd = None
        self._stderr_log_fd = None
        self._stdout_digest = hashlib.sha256()
        self._stderr_digest = hashlib.sha256()
        # Disk persistence is deferred while the worker is live. The fixed
        # plan is flushed before spawn; bounded protocol and stream evidence
        # stays in memory until the held process handle confirms exit.
        self._pending_journal = []
        self._pending_journal_bytes = 0
        self._stdout_capture = bytearray()
        self._stderr_capture = bytearray()

    def _journal(self, event, payload, *, flush=False):
        if self._journal_fd is None:
            raise SupervisionProtocolError("PARENT_JOURNAL_NOT_OPEN")
        record = {"schema": "lvw.s3-parent-journal/1", "run_id": self.identity[0],
                  "candidate_sha": self.identity[1],
                  "authorization_sha256": self.identity[2],
                  "sequence": self._journal_sequence + 1,
                  "event": event, "payload": payload}
        raw = (json.dumps(record, sort_keys=True, separators=(",", ":"),
                          allow_nan=False).encode("utf-8") + b"\n")
        if len(raw) > MAX_MESSAGE_BYTES:
            raise SupervisionProtocolError("PARENT_JOURNAL_RECORD_TOO_LARGE")
        if self._pending_journal_bytes + len(raw) > MAX_PARENT_EVIDENCE_BYTES:
            raise SupervisionProtocolError("PARENT_JOURNAL_MEMORY_LIMIT")
        self._pending_journal.append(raw)
        self._pending_journal_bytes += len(raw)
        self._journal_sequence += 1
        if flush:
            if not self._worker_stopped():
                raise SupervisionProtocolError("PARENT_EVIDENCE_FLUSH_WHILE_WORKER_ACTIVE")
            self._flush_evidence()

    def _worker_stopped(self):
        if self.process is None:
            return True
        try:
            return self.process.poll() is not None
        except Exception:
            return False

    def _flush_evidence(self):
        """Persist bounded evidence only after worker exit is proven."""
        if not self._worker_stopped():
            raise SupervisionProtocolError("PARENT_EVIDENCE_FLUSH_WHILE_WORKER_ACTIVE")
        if self._journal_fd is None:
            raise SupervisionProtocolError("PARENT_JOURNAL_NOT_OPEN")
        for raw in self._pending_journal:
            self._write_all(self._journal_fd, raw)
        if self._pending_journal:
            os.fsync(self._journal_fd)
        if self._stdout_log_fd is not None and self._stdout_capture:
            self._write_all(self._stdout_log_fd, self._stdout_capture)
            os.fsync(self._stdout_log_fd)
        if self._stderr_log_fd is not None and self._stderr_capture:
            self._write_all(self._stderr_log_fd, self._stderr_capture)
            os.fsync(self._stderr_log_fd)
        self._pending_journal.clear()
        self._pending_journal_bytes = 0
        self._stdout_capture.clear()
        self._stderr_capture.clear()

    def _journal_stop(self, reason):
        if self._journal_fd is not None:
            try:
                self._journal("WORKER_STOP", {"reason": str(reason)[:120],
                    "termination": dict(self.termination),
                    "protocol": self.protocol.snapshot(),
                    "worker_pid": getattr(self.process, "pid", None),
                    "worker_birth": self.worker_birth,
                    "worker_stdout_bytes": self.stdout_bytes,
                    "worker_stdout_sha256": self._stdout_digest.hexdigest(),
                    "worker_stderr_bytes": self.stderr_bytes,
                    "worker_stderr_sha256": self._stderr_digest.hexdigest(),
                    "external_native_cleanup": "UNPROVEN",
                    "stage_pass_claim": False})
                if self._worker_stopped():
                    self._flush_evidence()
            except (OSError, SupervisionProtocolError):
                self.termination["journal_finalization"] = "UNPROVEN"

    def _open_journal(self):
        if not self.root.is_absolute() or self.root.is_symlink():
            raise SupervisionProtocolError("RUN_ROOT_INVALID")
        expected_path = self.root / "temp" / "s3-supervision" / "journal.jsonl"
        if self.journal_path != expected_path:
            raise SupervisionProtocolError("PARENT_JOURNAL_PATH_INVALID")
        root_fd = None
        temp_fd = None
        try:
            root_fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            root_info = os.fstat(root_fd)
            if (root_info.st_dev, root_info.st_ino) != self.root_identity:
                raise SupervisionProtocolError("RUN_ROOT_IDENTITY_CHANGED")
            temp_fd = os.open("temp", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                              dir_fd=root_fd)
            os.mkdir("s3-supervision", 0o700, dir_fd=temp_fd)
            self._evidence_dir_fd = os.open("s3-supervision",
                os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=temp_fd)
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
            self._journal_fd = os.open("journal.jsonl", flags, 0o600,
                                       dir_fd=self._evidence_dir_fd)
            self._stdout_log_fd = os.open("worker.stdout.jsonl", flags, 0o600,
                                          dir_fd=self._evidence_dir_fd)
            self._stderr_log_fd = os.open("worker.stderr.log", flags, 0o600,
                                          dir_fd=self._evidence_dir_fd)
        except OSError as error:
            self._close_evidence_handles()
            raise SupervisionProtocolError("PARENT_JOURNAL_CREATE_FAILED") from error
        finally:
            if temp_fd is not None:
                os.close(temp_fd)
            if root_fd is not None:
                os.close(root_fd)
        self._journal_sequence = 0
        rows = [{"ordinal": row["ordinal"], "asset_id": row["asset_id"]}
                for row in self.protocol.row_plan]
        self._journal("PLAN_SEALED", {"rows": rows, "fixed_denominator": 16,
            "phase_deadline_seconds": self.phase_timeout_seconds,
            "history_deadline_seconds": self.history_timeout_seconds,
            "child_deadline": self.child_deadline,
            "stage_pass_claim": False}, flush=True)

    def _close_evidence_handles(self):
        for name in ("_journal_fd", "_stdout_log_fd", "_stderr_log_fd",
                     "_evidence_dir_fd"):
            descriptor = getattr(self, name, None)
            if descriptor is not None:
                try:
                    os.close(descriptor)
                except OSError:
                    pass
                setattr(self, name, None)

    @staticmethod
    def _write_all(descriptor, raw):
        view = memoryview(raw)
        while view:
            count = os.write(descriptor, view)
            if count <= 0:
                raise SupervisionProtocolError("PARENT_LOG_WRITE_STALLED")
            view = view[count:]

    @staticmethod
    def _sealed_file(path, digest, *, limit):
        if (not isinstance(path, str) or not os.path.isabs(path)
                or not isinstance(digest, str)
                or not re.fullmatch(r"[0-9a-f]{64}", digest)):
            raise SupervisionProtocolError("SEALED_PATH_INVALID")
        target = Path(path)
        try:
            before = target.stat(follow_symlinks=False)
            if not target.is_file() or target.is_symlink() or before.st_size > limit:
                raise SupervisionProtocolError("SEALED_FILE_SHAPE_INVALID")
            raw = target.read_bytes()
            after = target.stat(follow_symlinks=False)
        except OSError as error:
            raise SupervisionProtocolError("SEALED_FILE_UNAVAILABLE") from error
        if ((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
                != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)
                or hashlib.sha256(raw).hexdigest() != digest):
            raise SupervisionProtocolError("SEALED_FILE_DRIFT")
        return target.resolve(strict=True)

    def _command(self):
        python = self._sealed_file(*self.paths["python"], limit=64 * 1024 * 1024)
        worker = self._sealed_file(*self.paths["worker"], limit=2 * 1024 * 1024)
        context = self._sealed_file(*self.paths["context"], limit=1024 * 1024)
        expected_worker = Path(__file__).with_name("v0_s3_quality_worker.py").resolve(strict=True)
        if worker != expected_worker:
            raise SupervisionProtocolError("FIXED_QUALITY_WORKER_REQUIRED")
        if not self.root.is_absolute() or not self.root.is_dir() or self.root.is_symlink():
            raise SupervisionProtocolError("RUN_ROOT_INVALID")
        return [str(python), "-I", "-S", "-B", str(worker), "--context",
                str(context), "--context-sha256", self.paths["context"][1]]

    def _start(self):
        if self.process is not None:
            raise SupervisionProtocolError("WORKER_REPLAY_REFUSED")
        command = self._command()
        if os.name != "posix" or not Path("/proc/self/stat").is_file():
            raise SupervisionProtocolError("LINUX_PARENT_PROCESS_IDENTITY_UNAVAILABLE")
        self._open_journal()
        now = self.clock()
        if (type(now) not in (int, float) or not math.isfinite(now)
                or type(self.child_deadline) not in (int, float)
                or not math.isfinite(self.child_deadline) or self.child_deadline <= now
                or type(self.phase_timeout_seconds) not in (int, float)
                or not math.isfinite(self.phase_timeout_seconds)
                or self.phase_timeout_seconds <= 0
                or type(self.grace_seconds) not in (int, float)
                or not math.isfinite(self.grace_seconds)
                or self.grace_seconds < 0):
            raise SupervisionProtocolError("DEADLINE_BINDING_INVALID")
        # No inherited credentials, proxy variables, PYTHONPATH, or arbitrary
        # command switches. The absolute executable and fixed worker are sealed.
        environment = {"PATH": os.defpath, "PYTHONNOUSERSITE": "1",
                       "PYTHONDONTWRITEBYTECODE": "1"}
        self.process = self.popen(command, cwd=str(self.root), env=environment,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, bufsize=0, start_new_session=True)
        if not isinstance(self.process, subprocess.Popen):
            # A test seam may provide a compatible real handle, but arbitrary
            # PID-like objects cannot be used to gain stop rights.
            required = ("pid", "stdout", "stderr", "poll", "terminate", "kill", "wait")
            if any(not hasattr(self.process, key) for key in required):
                raise SupervisionProtocolError("PROCESS_HANDLE_INVALID")
        self.worker_birth = self._process_birth(self.process.pid)
        if self.worker_birth is None:
            self._terminate_owned("WORKER_BIRTH_UNPROVEN")
            raise SupervisionProtocolError("WORKER_BIRTH_UNPROVEN")
        self.started_at = now
        self.phase_deadline = min(now + self.phase_timeout_seconds,
                                  self.child_deadline)
        if self.process.stdout is None or self.process.stderr is None:
            raise SupervisionProtocolError("WORKER_PIPE_UNAVAILABLE")
        os.set_blocking(self.process.stdout.fileno(), False)
        os.set_blocking(self.process.stderr.fileno(), False)
        self._journal("WORKER_STARTED", {"pid": self.process.pid,
            "linux_start_ticks": self.worker_birth["linux_start_ticks"],
            "argv": command, "argv_sha256": hashlib.sha256(
                json.dumps(command, separators=(",", ":")).encode()).hexdigest(),
            "stage_pass_claim": False})

    @staticmethod
    def _process_birth(pid):
        if type(pid) is not int or pid <= 0:
            return None
        try:
            fields = Path(f"/proc/{pid}/stat").read_text(encoding="ascii").rsplit(")", 1)[1].split()
            start_ticks = int(fields[19])
            return {"linux_start_ticks": start_ticks} if start_ticks > 0 else None
        except (OSError, IndexError, ValueError):
            return None

    def _terminate_owned(self, reason):
        if self.process is None:
            return
        self.termination["reason"] = reason
        self.termination["requested"] = True
        current_birth = self._process_birth(getattr(self.process, "pid", None))
        if self.process.poll() is None and current_birth != self.worker_birth:
            self.termination.update(exit_confirmed=False,
                error="WORKER_PROCESS_BIRTH_CHANGED", external_native_cleanup="UNPROVEN")
            self._journal_stop(reason)
            return
        try:
            self.process.terminate()
        except OSError:
            pass
        deadline = min(self.clock() + self.grace_seconds, self.child_deadline)
        while self.process.poll() is None and self.clock() < deadline:
            time.sleep(min(0.05, max(0.0, deadline - self.clock())))
        if self.process.poll() is None:
            try:
                # Terminate only the child launched by the held handle. A
                # process-group kill is deliberately not claimed to stop
                # Windows-native descendants created through WSL interop.
                self.process.kill()
            except OSError:
                pass
        try:
            self.process.wait(timeout=max(0.05, min(1.0,
                max(0.05, self.child_deadline - self.clock()))))
            self.termination["exit_confirmed"] = self.process.poll() is not None
            self.termination["exit_code"] = self.process.returncode
        except (subprocess.TimeoutExpired, OSError):
            self.termination["exit_confirmed"] = False
        self.termination["external_native_cleanup"] = "UNPROVEN"

    def _consume_line(self, raw):
        value = self.protocol.accept(raw)
        event = value["event"]
        payload = value["payload"]
        if event == "STARTED":
            expected_worker = self.paths["worker"][1]
            expected_context = self.paths["context"][1]
            if (payload.get("worker_entry_sha256") != expected_worker
                    or payload.get("request_sha256") != expected_context):
                raise SupervisionProtocolError("WORKER_START_BINDING_MISMATCH")
        now = self.clock()
        if event == "HISTORY_WAIT_STARTED":
            ordinal = payload["ordinal"]
            if ordinal in self.history_deadlines:
                raise SupervisionProtocolError("HISTORY_DEADLINE_REPLAY")
            self.history_deadlines[ordinal] = min(
                now + self.history_timeout_seconds, self.phase_deadline,
                self.child_deadline)
        self.messages.append(value)
        self._journal("WORKER_MESSAGE_ACCEPTED", value)

    def run(self):
        """Pump bounded stdout/stderr until verified terminal or a hard stop."""
        selector = selectors.DefaultSelector()
        try:
            self._start()
            selector.register(self.process.stdout, selectors.EVENT_READ, "stdout")
            selector.register(self.process.stderr, selectors.EVENT_READ, "stderr")
            while True:
                now = self.clock()
                if now >= min(self.phase_deadline, self.child_deadline):
                    self._terminate_owned("PHASE_OR_CHILD_DEADLINE")
                    raise SupervisionProtocolError("WORKER_DEADLINE_EXCEEDED")
                expired_history = [ordinal for ordinal, deadline in self.history_deadlines.items()
                                   if now >= deadline and ordinal not in self.protocol.row_finished]
                if expired_history:
                    self._terminate_owned("FIXED_HISTORY_DEADLINE")
                    raise SupervisionProtocolError("HISTORY_DEADLINE_EXCEEDED")
                ready = selector.select(timeout=min(0.05,
                    max(0.0, min(self.phase_deadline, self.child_deadline) - now)))
                for key, _mask in ready:
                    try:
                        block = os.read(key.fileobj.fileno(), 65536)
                    except OSError as error:
                        raise SupervisionProtocolError("WORKER_STREAM_READ_FAILED") from error
                    name = key.data
                    if not block:
                        selector.unregister(key.fileobj)
                        continue
                    if name == "stdout":
                        self.stdout_bytes += len(block)
                        if self.stdout_bytes > 256 * 1024:
                            raise SupervisionProtocolError("STDOUT_STREAM_LIMIT_EXCEEDED")
                        self._stdout_capture.extend(block)
                        self._stdout_digest.update(block)
                        self.stdout_buffer.extend(block)
                        while b"\n" in self.stdout_buffer:
                            index = self.stdout_buffer.index(b"\n") + 1
                            frame = bytes(self.stdout_buffer[:index])
                            del self.stdout_buffer[:index]
                            if len(frame) > MAX_MESSAGE_BYTES:
                                raise SupervisionProtocolError("MESSAGE_SIZE_INVALID")
                            self._consume_line(frame)
                        if len(self.stdout_buffer) > MAX_MESSAGE_BYTES:
                            raise SupervisionProtocolError("MESSAGE_SIZE_INVALID")
                    else:
                        self.stderr_bytes += len(block)
                        if self.stderr_bytes > 256 * 1024:
                            raise SupervisionProtocolError("STDERR_STREAM_LIMIT_EXCEEDED")
                        self._stderr_capture.extend(block)
                        self._stderr_digest.update(block)
                        if len(self.stderr_prefix) < 64 * 1024:
                            self.stderr_prefix.extend(block[:64 * 1024 - len(self.stderr_prefix)])
                code = self.process.poll()
                if code is not None and not selector.get_map():
                    if self.stdout_buffer:
                        raise SupervisionProtocolError("MESSAGE_INCOMPLETE_FRAME")
                    if (code != 0 or not self.protocol.terminal
                            or self.protocol.row_finished != set(range(1, 17))):
                        raise SupervisionProtocolError("WORKER_EXIT_WITHOUT_COMPLETE_TERMINAL")
                    terminal = self.protocol.terminal_payload
                    self._verify_terminal_receipt(terminal)
                    self._terminal_verified = True
                    self._journal("PARENT_TERMINAL_VERIFIED", {
                        "receipt": dict(self.terminal_receipt),
                        "exit_code": code, "protocol": self.protocol.snapshot(),
                        "worker_stdout_bytes": self.stdout_bytes,
                        "worker_stdout_sha256": self._stdout_digest.hexdigest(),
                        "worker_stderr_bytes": self.stderr_bytes,
                        "worker_stderr_sha256": self._stderr_digest.hexdigest(),
                        "stage_pass_claim": False}, flush=True)
                    return {"decision": "WORKER_TERMINAL_RECEIPT_VERIFIED_NOT_STAGE_PASS",
                            "exit_code": code, "protocol": self.protocol.snapshot(),
                            "worker_birth": self.worker_birth,
                            "message_count": len(self.messages),
                            "stdout_bytes": self.stdout_bytes,
                            "stderr_bytes": self.stderr_bytes,
                            "terminal_receipt": dict(self.terminal_receipt),
                            "journal_path": str(self.journal_path),
                            "worker_stdout_sha256": self._stdout_digest.hexdigest(),
                            "worker_stderr_sha256": self._stderr_digest.hexdigest(),
                            "external_native_cleanup": "UNPROVEN"}
                if code is not None and selector.get_map():
                    # Drain both streams to EOF under the same remaining child
                    # deadline; never infer an empty stream from a read error.
                    continue
        except BaseException as error:
            if self.process is not None and self.process.poll() is None:
                self._terminate_owned(getattr(error, "args", ["SUPERVISION_FAILURE"])[0])
            self._journal_stop(getattr(error, "args", ["SUPERVISION_FAILURE"])[0])
            raise
        finally:
            selector.close()
            self._close_evidence_handles()

    def _verify_terminal_receipt(self, payload):
        reference = payload.get("receipt_reference")
        target = Path(reference)
        if (not isinstance(reference, str) or not reference or target.is_absolute()
                or ".." in target.parts or "\\" in reference
                or any(part in {"", "."} for part in target.parts)):
            raise SupervisionProtocolError("TERMINAL_RECEIPT_PATH_INVALID")
        root_fd = None
        current_fd = None
        try:
            root_fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            current_fd = os.dup(root_fd)
            for part in target.parts[:-1]:
                child_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                                   dir_fd=current_fd)
                os.close(current_fd)
                current_fd = child_fd
            receipt_fd = os.open(target.parts[-1], os.O_RDONLY | os.O_NOFOLLOW,
                                 dir_fd=current_fd)
            try:
                info = os.fstat(receipt_fd)
                if not stat.S_ISREG(info.st_mode) or info.st_size > 8 * 1024 * 1024:
                    raise SupervisionProtocolError("TERMINAL_RECEIPT_SHAPE_INVALID")
                chunks = []
                remaining = 8 * 1024 * 1024 + 1
                while remaining:
                    block = os.read(receipt_fd, min(65536, remaining))
                    if not block:
                        break
                    chunks.append(block)
                    remaining -= len(block)
                raw = b"".join(chunks)
                after = os.fstat(receipt_fd)
                if ((info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)
                        != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)):
                    raise SupervisionProtocolError("TERMINAL_RECEIPT_CHANGED_DURING_READ")
            finally:
                os.close(receipt_fd)
        except OSError as error:
            raise SupervisionProtocolError("TERMINAL_RECEIPT_UNAVAILABLE") from error
        finally:
            if current_fd is not None:
                os.close(current_fd)
            if root_fd is not None:
                os.close(root_fd)
        if (info.st_size != payload["receipt_bytes"] or info.st_size > 8 * 1024 * 1024
                or len(raw) != info.st_size
                or hashlib.sha256(raw).hexdigest() != payload["receipt_sha256"]):
            raise SupervisionProtocolError("TERMINAL_RECEIPT_MISMATCH")
        self.terminal_receipt = {"reference": reference, "bytes": len(raw),
                                 "sha256": hashlib.sha256(raw).hexdigest(),
                                 "read_by_parent": True}
