"""Fixed S3 quality worker entry; context contains sealed data, never code."""
from __future__ import annotations

import hashlib
import importlib.abc
import importlib.machinery
import json
import math
import os
import re
import signal
import sys
import stat
import time
from pathlib import Path

PACK_ROOT = Path(__file__).resolve().parents[1]
if str(PACK_ROOT) not in sys.path:
    sys.path.insert(0, str(PACK_ROOT))

from tools.v0_s3_supervisor import PROTOCOL_SCHEMA


CONTEXT_SCHEMA = "lvw.s3-quality-worker-context/1"
CONTEXT_KEYS = {
    "schema", "run_id", "candidate_sha", "authorization_sha256", "root",
    "root_identity",
    "projection_path", "projection_sha256", "source_identity_path",
    "source_identity_sha256", "parent_budget_path", "parent_budget_sha256",
    "binding_path", "binding_sha256", "dependency_manifest_path",
    "dependency_manifest_sha256", "dependency_path",
    "driver", "driver_arguments", "listener_bindings", "sampler_binding",
    "canonical_receipt_reference", "context_sha256",
}
DEPENDENCY_SCHEMA = "lvw.s3-dependency-path-manifest/1"
DEPENDENCY_SCOPE = "named_files_only_not_a_transitive_seal"
ARGUMENT_KEYS = {"powershell", "comfy_main", "comfy_python", "ollama_exe",
                 "ffmpeg_exe", "nvidia_exe"}
LISTENER_KEYS = {"port", "pid", "start_ticks", "wrapper_pid",
                 "wrapper_start_ticks", "executable_path"}
SAMPLER_KEYS = {"directory", "identity", "pid", "start_ticks", "scope"}
MAX_CONTEXT_BYTES = 1024 * 1024
MAX_SEALED_BYTES = 8 * 1024 * 1024
MAX_DEPENDENCY_FILES = 512
MAX_DEPENDENCY_BYTES = 256 * 1024 * 1024
MAX_TRACE_BYTES = 8 * 1024 * 1024
MAX_LOG_BYTES = 16 * 1024 * 1024
CANONICAL_RECEIPT = "temp/s3-quality/qd-receipt.json"


class WorkerError(ValueError):
    pass


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise WorkerError("DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def _constant(_value):
    raise WorkerError("NONFINITE_JSON_VALUE")


def _decode(raw, *, maximum):
    if not isinstance(raw, bytes) or not raw or len(raw) > maximum:
        raise WorkerError("SEALED_INPUT_SIZE_INVALID")
    try:
        return json.loads(raw.decode("utf-8", "strict"), object_pairs_hook=_pairs,
                          parse_constant=_constant)
    except WorkerError:
        raise
    except (UnicodeError, ValueError, TypeError) as error:
        raise WorkerError("SEALED_INPUT_NOT_JSON") from error


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _read_regular(path, *, maximum):
    target = Path(path)
    if not target.is_absolute():
        raise WorkerError("SEALED_PATH_INVALID")
    try:
        descriptor = os.open(target, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        try:
            before = os.fstat(descriptor)
            if not stat.S_ISREG(before.st_mode) or before.st_size > maximum:
                raise WorkerError("SEALED_FILE_SHAPE_INVALID")
            chunks = []
            remaining = maximum + 1
            while remaining:
                block = os.read(descriptor, min(65536, remaining))
                if not block:
                    break
                chunks.append(block)
                remaining -= len(block)
            raw = b"".join(chunks)
            after = os.fstat(descriptor)
        finally:
            os.close(descriptor)
    except WorkerError:
        raise
    except OSError as error:
        raise WorkerError("SEALED_FILE_UNAVAILABLE") from error
    if (len(raw) > maximum
            or (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
            != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)):
        raise WorkerError("SEALED_FILE_CHANGED_DURING_READ")
    return raw


def _sealed_file(path, digest, *, maximum=MAX_SEALED_BYTES):
    if (not isinstance(path, str) or not os.path.isabs(path)
            or not isinstance(digest, str)
            or not re.fullmatch(r"[0-9a-f]{64}", digest)):
        raise WorkerError("SEALED_PATH_INVALID")
    raw = _read_regular(path, maximum=maximum)
    if _sha(raw) != digest:
        raise WorkerError("SEALED_FILE_DRIFT")
    return raw


class WorkerContext:
    def __init__(self, value):
        if not isinstance(value, dict) or set(value) != CONTEXT_KEYS:
            raise WorkerError("CONTEXT_KEY_SET_INVALID")
        if value["schema"] != CONTEXT_SCHEMA:
            raise WorkerError("CONTEXT_SCHEMA_INVALID")
        if (not isinstance(value["run_id"], str)
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}", value["run_id"])
                or not isinstance(value["candidate_sha"], str)
                or not re.fullmatch(r"[0-9a-f]{40}", value["candidate_sha"])
                or not isinstance(value["authorization_sha256"], str)
                or not re.fullmatch(r"[0-9a-f]{64}", value["authorization_sha256"])):
            raise WorkerError("CONTEXT_IDENTITY_INVALID")
        for key in ("projection_sha256", "source_identity_sha256",
                    "parent_budget_sha256", "binding_sha256",
                    "dependency_manifest_sha256", "context_sha256"):
            if not isinstance(value[key], str) or not re.fullmatch(r"[0-9a-f]{64}", value[key]):
                raise WorkerError("CONTEXT_DIGEST_INVALID:" + key)
        if value["driver"] != "native":
            raise WorkerError("CONTEXT_DRIVER_INVALID")
        args = value["driver_arguments"]
        if (not isinstance(args, dict) or set(args) != ARGUMENT_KEYS
                or any(not isinstance(path, str) or not path for path in args.values())):
            raise WorkerError("CONTEXT_ARGUMENTS_INVALID")
        if not isinstance(value["root"], str) or not os.path.isabs(value["root"]):
            raise WorkerError("CONTEXT_ROOT_INVALID")
        root = Path(value["root"])
        identity = value["root_identity"]
        if (not isinstance(identity, list) or len(identity) != 2
                or any(type(part) is not int or part < 0 for part in identity)):
            raise WorkerError("CONTEXT_ROOT_IDENTITY_INVALID")
        try:
            root_info = root.stat(follow_symlinks=False)
        except OSError as error:
            raise WorkerError("CONTEXT_ROOT_UNAVAILABLE") from error
        if (root.is_symlink() or not root.is_dir()
                or [root_info.st_dev, root_info.st_ino] != identity):
            raise WorkerError("CONTEXT_ROOT_IDENTITY_CHANGED")
        if value["canonical_receipt_reference"] != CANONICAL_RECEIPT:
            raise WorkerError("CONTEXT_RECEIPT_PATH_INVALID")
        listeners = value["listener_bindings"]
        if not isinstance(listeners, list) or len(listeners) != 2:
            raise WorkerError("CONTEXT_LISTENER_BINDINGS_INVALID")
        normalized = {}
        for item in listeners:
            if not isinstance(item, dict) or set(item) != LISTENER_KEYS:
                raise WorkerError("CONTEXT_LISTENER_BINDING_INVALID")
            if (item["port"] not in (8191, 11434)
                    or any(type(item[key]) is not int or item[key] <= 0
                           for key in ("pid", "start_ticks", "wrapper_pid", "wrapper_start_ticks"))
                    or not isinstance(item["executable_path"], str)
                    or not item["executable_path"] or item["port"] in normalized):
                raise WorkerError("CONTEXT_LISTENER_BINDING_INVALID")
            normalized[item["port"]] = dict(item)
        if set(normalized) != {8191, 11434}:
            raise WorkerError("CONTEXT_LISTENER_BINDINGS_INCOMPLETE")
        sample = value["sampler_binding"]
        if not isinstance(sample, dict) or set(sample) != SAMPLER_KEYS:
            raise WorkerError("CONTEXT_SAMPLER_BINDING_INVALID")
        if (not isinstance(sample["directory"], str) or not os.path.isabs(sample["directory"])
                or not isinstance(sample["identity"], list) or len(sample["identity"]) != 2
                or any(type(v) is not int or v < 0 for v in sample["identity"])
                or type(sample["pid"]) is not int or sample["pid"] <= 0
                or type(sample["start_ticks"]) is not int or sample["start_ticks"] <= 0
                or sample["scope"] not in {"COMFY_AND_OLLAMA", "COMFY_ONLY_FAULT"}):
            raise WorkerError("CONTEXT_SAMPLER_BINDING_INVALID")
        self.value = dict(value)
        self.listeners = normalized
        self.root = Path(value["root"])

    @classmethod
    def load(cls, path, expected_sha256):
        raw = _sealed_file(path, expected_sha256, maximum=MAX_CONTEXT_BYTES)
        value = _decode(raw, maximum=MAX_CONTEXT_BYTES)
        context = cls(value)
        context._context_raw = raw
        if context.value["context_sha256"] != expected_sha256:
            raise WorkerError("CONTEXT_SELF_SEAL_MISMATCH")
        return context

    def read_json(self, path_key, hash_key, *, maximum=MAX_SEALED_BYTES):
        return _decode(_sealed_file(self.value[path_key], self.value[hash_key], maximum=maximum),
                       maximum=maximum)

    def dependencies(self):
        manifest = self.read_json("dependency_manifest_path", "dependency_manifest_sha256")
        if (not isinstance(manifest, dict) or set(manifest) != {"schema", "scope", "path", "files"}
                or manifest.get("schema") != DEPENDENCY_SCHEMA
                or manifest.get("scope") != DEPENDENCY_SCOPE
                or manifest.get("path") != self.value["dependency_path"]
                or not os.path.isabs(manifest["path"])
                or not isinstance(manifest["files"], list)
                or not 1 <= len(manifest["files"]) <= MAX_DEPENDENCY_FILES):
            raise WorkerError("DEPENDENCY_MANIFEST_INVALID")
        total_bytes = 0
        for item in manifest["files"]:
            if not isinstance(item, dict) or set(item) != {"path", "sha256"}:
                raise WorkerError("DEPENDENCY_ENTRY_INVALID")
            try:
                Path(item["path"]).resolve(strict=True).relative_to(
                    Path(manifest["path"]).resolve(strict=True))
            except (OSError, ValueError):
                raise WorkerError("DEPENDENCY_ENTRY_OUTSIDE_BOUND_ROOT")
            raw = _sealed_file(item["path"], item["sha256"], maximum=64 * 1024 * 1024)
            total_bytes += len(raw)
            if total_bytes > MAX_DEPENDENCY_BYTES:
                raise WorkerError("DEPENDENCY_MANIFEST_TOTAL_BYTES_EXCEEDED")
            del raw
        return manifest


class ProtocolWriter:
    def __init__(self, stream, *, context, entry_sha256):
        self.stream = stream
        self.context = context
        self.sequence = 0
        self.started_rows = set()
        self.finished_rows = set()
        self.entry_sha256 = entry_sha256

    def emit(self, event, payload):
        self.sequence += 1
        value = {"schema": PROTOCOL_SCHEMA,
                 "run_id": self.context.value["run_id"],
                 "candidate_sha": self.context.value["candidate_sha"],
                 "authorization_sha256": self.context.value["authorization_sha256"],
                 "sequence": self.sequence, "event": event, "payload": dict(payload)}
        raw = json.dumps(value, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False, allow_nan=False).encode("utf-8")
        if len(raw) + 1 > 32 * 1024:
            raise WorkerError("PROTOCOL_MESSAGE_TOO_LARGE")
        self.stream.write(raw + b"\n")
        self.stream.flush()
        if event == "ROW_STARTED":
            self.started_rows.add(payload["ordinal"])
        elif event == "ROW_FINISHED":
            self.finished_rows.add(payload["ordinal"])
        return value

    def progress(self, event, payload):
        if event == "ROW_STARTED":
            self.emit(event, payload)
        elif event == "HISTORY_WAIT_STARTED":
            self.emit(event, payload)
        elif event == "ROW_FINISHED":
            self.emit(event, payload)
        elif event == "PROGRESS":
            self.emit(event, payload)
        else:
            raise WorkerError("PROGRESS_EVENT_INVALID")

    def complete_unreported_rows(self, rows):
        """Persist the exact fixed denominator even when QualityPhase exits early."""
        for row in rows:
            ordinal = row["ordinal"]
            if ordinal not in self.started_rows:
                self.emit("ROW_STARTED", {"asset_id": row["asset_id"], "ordinal": ordinal})
            if ordinal not in self.finished_rows:
                status = row.get("execution_status")
                if status not in {"PASS", "FAIL", "BLOCKED", "UNKNOWN"}:
                    status = "UNKNOWN"
                self.emit("ROW_FINISHED", {"asset_id": row["asset_id"],
                                            "ordinal": ordinal, "status": status})
        self.emit("PROGRESS", {"completed_rows": 16, "current_ordinal": None})


class ReadOnlySamplerView:
    """Read the parent-owned sampler trace; never starts or stops its worker."""
    def __init__(self, directory, expected_identity, pid, start_ticks, scope):
        self.directory = Path(directory)
        self.expected_identity = tuple(expected_identity)
        self.pid, self.start_ticks, self.scope = pid, start_ticks, scope
        self.path = self.directory / "resource-trace.jsonl"
        self.last_time = None
        self.birth_probe = None

    def _verify_birth(self):
        if not callable(self.birth_probe):
            raise WorkerError("SAMPLER_PROCESS_PROOF_UNAVAILABLE")
        raw = self.birth_probe(
            f"$p=Get-CimInstance Win32_Process -Filter 'ProcessId = {self.pid}';"
            "if(!$p){throw 'SAMPLER_ABSENT'};"
            "[ordered]@{pid=[int]$p.ProcessId;"
            "start_ticks=[long]$p.CreationDate.ToUniversalTime().Ticks}|ConvertTo-Json -Compress")
        try:
            value = json.loads(raw)
        except (UnicodeError, ValueError, TypeError) as error:
            raise WorkerError("SAMPLER_PROCESS_PROOF_INVALID") from error
        if value != {"pid": self.pid, "start_ticks": self.start_ticks}:
            raise WorkerError("SAMPLER_PROCESS_IDENTITY_CHANGED")

    def points(self):
        directory_fd = None
        trace_fd = None
        try:
            directory_fd = os.open(self.directory,
                os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_NOFOLLOW", 0))
            before = os.fstat(directory_fd)
            if (before.st_dev, before.st_ino) != self.expected_identity:
                raise WorkerError("SAMPLER_ROOT_IDENTITY_CHANGED")
            trace_fd = os.open("resource-trace.jsonl",
                os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0), dir_fd=directory_fd)
            file_before = os.fstat(trace_fd)
            if not stat.S_ISREG(file_before.st_mode) or file_before.st_size > MAX_TRACE_BYTES:
                raise WorkerError("SAMPLER_TRACE_SHAPE_INVALID")
            chunks = []
            remaining = MAX_TRACE_BYTES + 1
            while remaining:
                block = os.read(trace_fd, min(65536, remaining))
                if not block:
                    break
                chunks.append(block)
                remaining -= len(block)
            raw = b"".join(chunks)
            file_after = os.fstat(trace_fd)
            path_after = os.stat("resource-trace.jsonl", dir_fd=directory_fd,
                                 follow_symlinks=False)
            after = os.fstat(directory_fd)
            if (len(raw) > MAX_TRACE_BYTES
                    or (file_before.st_dev, file_before.st_ino)
                       != (file_after.st_dev, file_after.st_ino)
                    or (file_after.st_dev, file_after.st_ino)
                       != (path_after.st_dev, path_after.st_ino)
                    or (before.st_dev, before.st_ino)
                       != (after.st_dev, after.st_ino)):
                raise WorkerError("SAMPLER_TRACE_READ_UNPROVEN")
        except WorkerError:
            raise
        except OSError as error:
            raise WorkerError("SAMPLER_TRACE_UNAVAILABLE") from error
        finally:
            if trace_fd is not None:
                os.close(trace_fd)
            if directory_fd is not None:
                os.close(directory_fd)
        result = []
        lines = raw.splitlines()
        if raw and not raw.endswith(b"\n"):
            lines = lines[:-1]
        for line in lines[-4096:]:
            value = _decode(line, maximum=32 * 1024)
            if not isinstance(value, dict):
                raise WorkerError("SAMPLER_TRACE_RECORD_INVALID")
            result.append(value)
        return result

    def wait_point(self, *, after=None, timeout=3):
        deadline = time.monotonic() + min(max(float(timeout), 0.0), 30.0)
        while time.monotonic() < deadline:
            self._verify_birth()
            values = self.points()
            if values:
                point = values[-1]
                stamp = point.get("monotonic_seconds")
                if (type(stamp) not in (int, float) or not math.isfinite(stamp)
                        or type(point.get("gpu_used_mib")) is not int
                        or type(point.get("available_ram_mib")) is not int):
                    raise WorkerError("SAMPLER_POINT_INVALID")
                if after is None or stamp > after:
                    return point
            time.sleep(min(0.05, max(0.0, deadline - time.monotonic())))
        raise WorkerError("SAMPLER_COVERAGE_TIMEOUT")

    def observe(self):
        point = self.wait_point(timeout=0.05)
        stamp = point["monotonic_seconds"]
        if self.last_time is not None and stamp < self.last_time:
            raise WorkerError("SAMPLER_CLOCK_REVERSED")
        self.last_time = stamp
        return point


def _quality_phase_class(dependency_manifest):
    dependency_path = dependency_manifest["path"]
    search_root = Path(dependency_path)
    if not search_root.is_absolute() or not search_root.is_dir() or search_root.is_symlink():
        raise WorkerError("DEPENDENCY_DIRECTORY_INVALID")

    bound = {str(Path(item["path"]).resolve(strict=True)): item["sha256"]
             for item in dependency_manifest["files"]}

    class BoundDependencyFinder(importlib.abc.MetaPathFinder):
        def find_spec(self, fullname, path=None, target=None):
            spec = importlib.machinery.PathFinder.find_spec(fullname, path)
            origin = getattr(spec, "origin", None) if spec is not None else None
            if not isinstance(origin, str) or origin in {"built-in", "frozen"}:
                return spec
            try:
                resolved = Path(origin).resolve(strict=True)
                resolved.relative_to(search_root.resolve(strict=True))
            except (OSError, ValueError):
                return spec
            expected = bound.get(str(resolved))
            if expected is None or _sha(_read_regular(resolved,
                    maximum=64 * 1024 * 1024)) != expected:
                raise ImportError("WORKER_DEPENDENCY_NOT_HASH_BOUND:" + fullname)
            return spec

    sys.meta_path.insert(0, BoundDependencyFinder())
    sys.path.append(str(search_root))
    from tools.v0_s3_quality_phase import QualityPhase
    return QualityPhase


def _build_runtime(context, sampler):
    from types import SimpleNamespace
    from tools.v0_s2_runtime import NativeRuntime, base

    class WorkerRuntime(NativeRuntime):
        def __init__(self):
            values = context.value["driver_arguments"]
            args = SimpleNamespace(run_id=context.value["run_id"],
                max_public_submissions=45, max_loopback_requests=8192,
                max_native_clock_reads=128, warm_benchmark=False,
                native_audit=True, ffprobe_exe=None, **values)
            evidence = {"owned_run_root": str(context.root)}
            super().__init__(args, evidence)
            self._resource_worker = sampler
            self.resource_observer = self.observe_resources
            self.listener_bindings = context.listeners
            self.ollama_log = context.root / "ollama.log"
            self.bind_video_snapshot_root(context.root)
            self.binding_value = context.read_json("binding_path", "binding_sha256")

        def _emergency_cleanup(self):
            # The parent factory is the only service cleanup owner.
            self.evidence["worker_cleanup_delegated_to_parent"] = True

        def video_snapshot_residue(self):
            proof = super().video_snapshot_residue()
            if not isinstance(proof, dict) or proof.get("status") not in {
                    "OBSERVED_EMPTY", "OBSERVED_RESIDUES"}:
                raise base.StopProbe("VIDEO_SNAPSHOT_RESIDUE_UNPROVEN")
            return proof.get("residues")

        def owned_listener_birth(self, port):
            item = self.listener_bindings.get(port)
            if item is None:
                raise base.StopProbe("WORKER_LISTENER_BINDING_MISSING")
            pid = item["pid"]
            wrapper = item["wrapper_pid"]
            raw = self._powershell(
                f"$p=Get-CimInstance Win32_Process -Filter 'ProcessId = {pid}';"
                f"$w=Get-CimInstance Win32_Process -Filter 'ProcessId = {wrapper}';"
                f"$l=Get-NetTCPConnection -State Listen -LocalPort {port} -ErrorAction SilentlyContinue;"
                "[ordered]@{listener_pid=[int]$p.ProcessId;"
                "listener_ticks=[long]$p.CreationDate.ToUniversalTime().Ticks;"
                "listener_executable=[string]$p.ExecutablePath;"
                "wrapper_pid=[int]$w.ProcessId;"
                "wrapper_ticks=[long]$w.CreationDate.ToUniversalTime().Ticks;"
                "listener_owner_pid=[int]$l.OwningProcess}|ConvertTo-Json -Compress")
            proof = json.loads(raw)
            if (proof.get("listener_pid") != pid or proof.get("listener_owner_pid") != pid
                    or proof.get("listener_ticks") != item["start_ticks"]
                    or proof.get("wrapper_pid") != wrapper
                    or proof.get("wrapper_ticks") != item["wrapper_start_ticks"]
                    or base.normalized_windows_path(proof.get("listener_executable", "")).casefold()
                    != base.normalized_windows_path(item["executable_path"]).casefold()):
                raise base.StopProbe("WORKER_LISTENER_IDENTITY_CHANGED")
            return {"pid": pid, "start_ticks": item["start_ticks"]}

    return WorkerRuntime()


def run_worker(context, writer):
    manifest = context.dependencies()
    projection_raw = _sealed_file(context.value["projection_path"],
                                  context.value["projection_sha256"])
    source_identity_raw = _sealed_file(context.value["source_identity_path"],
                                       context.value["source_identity_sha256"])
    source_identity = _decode(source_identity_raw, maximum=MAX_SEALED_BYTES)
    parent_budget_raw = _sealed_file(context.value["parent_budget_path"],
                                     context.value["parent_budget_sha256"])
    parent_budget = _decode(parent_budget_raw, maximum=MAX_SEALED_BYTES)
    binding = context.read_json("binding_path", "binding_sha256")
    sampler_binding = context.value["sampler_binding"]
    sampler = ReadOnlySamplerView(sampler_binding["directory"],
        sampler_binding["identity"], sampler_binding["pid"],
        sampler_binding["start_ticks"], sampler_binding["scope"])
    driver = _build_runtime(context, sampler)
    sampler.birth_probe = driver._powershell
    writer.emit("STARTED", {"worker_entry_sha256": writer.entry_sha256,
                             "request_sha256": context.value["context_sha256"]})
    QualityPhase = _quality_phase_class(manifest)

    def authorize(action, subject):
        allowed = {"quality_row_begin", "quality_public_submit", "quality_public_history",
                   "quality_provider_before", "quality_provider_after", "quality_release",
                   "quality_residue"}
        if (action not in allowed or not isinstance(subject, str)
                or not subject or len(subject) > 128
                or time.time() >= binding.get("expires_at", 0)):
            raise WorkerError("WORKER_ACTION_REFUSED")

    phase = QualityPhase(driver, context.root,
        run_id=context.value["run_id"], candidate_sha=context.value["candidate_sha"],
        authorization_sha256=context.value["authorization_sha256"],
        projection=projection_raw,
        projection_sha256=context.value["projection_sha256"],
        source_identity=source_identity, authorize=authorize, binding=binding,
        parent_budget=parent_budget, progress_sink=writer.progress)
    receipt = phase.run()
    rows = receipt.get("rows")
    if not isinstance(rows, list) or len(rows) != 16:
        raise WorkerError("QUALITY_PHASE_FIXED_ROWS_MISSING")
    writer.complete_unreported_rows(rows)
    path = context.root / context.value["canonical_receipt_reference"]
    raw = _read_regular(path, maximum=MAX_SEALED_BYTES)
    digest = _sha(raw)
    writer.emit("TERMINAL", {"receipt_reference": context.value["canonical_receipt_reference"],
                             "receipt_sha256": digest, "receipt_bytes": len(raw)})
    return receipt


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 4 or args[0] != "--context" or args[2] != "--context-sha256":
        sys.stderr.write("S3_WORKER_REFUSED ARGUMENTS\n")
        return 2
    context_path, context_sha = args[1], args[3]

    def cancel(_signum, _frame):
        raise WorkerError("WORKER_CANCEL_REQUESTED")

    signal.signal(signal.SIGTERM, cancel)
    try:
        raw = _sealed_file(context_path, context_sha, maximum=MAX_CONTEXT_BYTES)
        value = _decode(raw, maximum=MAX_CONTEXT_BYTES)
        value["context_sha256"] = context_sha
        context = WorkerContext(value)
        # The serialized document's context hash is supplied independently
        # through argv; do not accept a self-asserted replacement.
        if _sha(raw) != context_sha:
            raise WorkerError("CONTEXT_SEAL_MISMATCH")
        entry_path = Path(__file__).resolve(strict=True)
        writer = ProtocolWriter(sys.stdout.buffer, context=context,
                                entry_sha256=_sha(entry_path.read_bytes()))
        run_worker(context, writer)
    except Exception as error:  # stable, redacted refusal; no path or payload
        sys.stderr.write("S3_WORKER_REFUSED " + type(error).__name__ + "\n")
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
