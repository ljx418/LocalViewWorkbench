"""Small, enumerated child for the separately authorized S3 supervisor tests.

This is not a production worker or a command runner. It installs network and
descendant-process denials before reading its sealed scenario document, accepts
only the fixed protocol cases below, and never reads media or calls a service.
"""
import hashlib
import json
import os
import signal
import socket
import stat
import subprocess
import sys
import time
from pathlib import Path
from pathlib import Path


def _deny(*_args, **_kwargs):
    raise RuntimeError("S3_FIXTURE_ACTION_DENIED")


for _name in ("socket", "create_connection", "create_server", "fromfd"):
    if hasattr(socket, _name):
        setattr(socket, _name, _deny)
for _name in ("connect", "connect_ex", "bind", "listen", "getaddrinfo",
              "gethostbyname", "gethostbyname_ex", "create_connection"):
    if hasattr(socket, _name):
        setattr(socket, _name, _deny)
for _name in ("Popen", "run", "call", "check_call", "check_output"):
    if hasattr(subprocess, _name):
        setattr(subprocess, _name, _deny)
for _name in ("system", "popen", "fork", "forkpty", "posix_spawn",
              "posix_spawnp", "execv", "execve", "execvp", "execvpe",
              "spawnv", "spawnve", "spawnvp", "spawnvpe"):
    if hasattr(os, _name):
        setattr(os, _name, _deny)


SCHEMA = "lvw.s3-supervisor-fixture/1"
CONTEXT_KEYS = {
    "schema", "scenario", "run_id", "candidate_sha", "authorization_sha256",
    "run_root", "worker_sha256", "rows", "receipt_reference",
    "receipt_sha256", "receipt_bytes",
}
SCENARIOS = {
    "complete", "hang_after_history", "wrong_identity", "early_exit",
    "blocking_callback", "blocking_persistence",
}
MAX_CONTEXT_BYTES = 1024 * 1024

PACK_ROOT = Path(__file__).resolve().parents[2]
if str(PACK_ROOT) not in sys.path:
    sys.path.insert(0, str(PACK_ROOT))


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def _read_context(path, expected_sha256):
    if (not isinstance(path, str) or not os.path.isabs(path)
            or not isinstance(expected_sha256, str) or len(expected_sha256) != 64):
        raise ValueError("CONTEXT_BINDING_INVALID")
    descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        before = os.fstat(descriptor)
        if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_CONTEXT_BYTES:
            raise ValueError("CONTEXT_SHAPE_INVALID")
        chunks = []
        remaining = MAX_CONTEXT_BYTES + 1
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
    if (len(raw) > MAX_CONTEXT_BYTES
            or (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
            != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)
            or hashlib.sha256(raw).hexdigest() != expected_sha256):
        raise ValueError("CONTEXT_SEAL_MISMATCH")
    value = json.loads(raw.decode("utf-8", "strict"), object_pairs_hook=_pairs,
                       parse_constant=lambda _value: (_ for _ in ()).throw(
                           ValueError("NONFINITE_JSON_VALUE")))
    if not isinstance(value, dict) or set(value) != CONTEXT_KEYS:
        raise ValueError("CONTEXT_KEYS_INVALID")
    if (value.get("schema") != SCHEMA or value.get("scenario") not in SCENARIOS
            or value.get("run_root") != os.getcwd()
            or value.get("receipt_reference") != "temp/s3-quality/qd-receipt.json"
            or not isinstance(value.get("rows"), list) or len(value["rows"]) != 16):
        raise ValueError("CONTEXT_VALUE_INVALID")
    for index, row in enumerate(value["rows"], 1):
        if (not isinstance(row, dict) or set(row) != {"asset_id", "ordinal"}
                or row.get("ordinal") != index
                or row.get("asset_id") != f"SYN-I{index:02d}"):
            raise ValueError("ROW_PLAN_INVALID")
    for name, length in (("candidate_sha", 40), ("authorization_sha256", 64),
                         ("worker_sha256", 64), ("receipt_sha256", 64)):
        digest = value.get(name)
        if (not isinstance(digest, str) or len(digest) != length
                or any(char not in "0123456789abcdef" for char in digest)):
            raise ValueError("CONTEXT_DIGEST_INVALID")
    if type(value.get("receipt_bytes")) is not int or value["receipt_bytes"] < 1:
        raise ValueError("RECEIPT_SIZE_INVALID")
    return value, expected_sha256


def _emit(value, sequence, event, payload):
    message = {
        "schema": "lvw.s3-supervision/1",
        "run_id": value["run_id"],
        "candidate_sha": value["candidate_sha"],
        "authorization_sha256": value["authorization_sha256"],
        "sequence": sequence,
        "event": event,
        "payload": payload,
    }
    raw = (json.dumps(message, ensure_ascii=False, separators=(",", ":"),
                      allow_nan=False).encode("utf-8") + b"\n")
    if len(raw) > 32 * 1024:
        raise ValueError("MESSAGE_TOO_LARGE")
    view = memoryview(raw)
    while view:
        count = os.write(sys.stdout.fileno(), view)
        if count <= 0:
            raise OSError("STDOUT_WRITE_STALLED")
        view = view[count:]


def _start(value, request_sha256, *, wrong_identity=False):
    _emit(value, 1, "STARTED", {
        "worker_entry_sha256": value["worker_sha256"],
        "request_sha256": "0" * 64 if wrong_identity else request_sha256,
    })


def _block_with_marker(marker):
    """Block at a declared fault point until the held parent stops this child."""
    os.write(sys.stderr.fileno(), marker + b"\n")
    while True:
        time.sleep(1)


def _quality_phase_types():
    """Load the real phase code without a model/schema dependency action.

    ``jsonschema`` is imported by an unrelated validation helper at module
    load time.  These two scenarios call only ``_authorize`` and
    ``_write_receipt``; neither invokes that validator.  Under ``-S`` install
    a fail-on-use placeholder so the fixture cannot silently depend on a
    user's site package or pretend to validate a schema.
    """
    if "jsonschema" not in sys.modules:
        import types

        class UnusedSchemaDependency:
            def __init__(self, *_args, **_kwargs):
                raise RuntimeError("UNEXPECTED_SCHEMA_VALIDATION_IN_FIXTURE")

        schema_module = types.ModuleType("jsonschema")
        schema_module.Draft202012Validator = UnusedSchemaDependency
        schema_module.ValidationError = Exception
        sys.modules["jsonschema"] = schema_module
    from tools.v0_s3_quality_phase import QualityPhase, _OwnedDirectory
    return QualityPhase, _OwnedDirectory


def _blocking_quality_callback():
    # Exercise the real P3B callback boundary inside the owned child process.
    QualityPhase, _OwnedDirectory = _quality_phase_types()

    phase = object.__new__(QualityPhase)
    phase.clock = time.monotonic
    phase._last_clock = None

    def never_return(_action, _subject):
        _block_with_marker(b"S3_FIXTURE_BLOCKED_QUALITY_CALLBACK_ENTERED")

    phase.authorize = never_return
    phase._authorize("quality_row_begin", "SYN-I01")


def _blocking_receipt_fsync():
    # Enter the real P3B receipt staging path and inject a hang at its fsync
    # syscall boundary.  The marker and staged file distinguish this from a
    # generic sleeping child or an incomplete protocol frame.
    QualityPhase, _OwnedDirectory = _quality_phase_types()

    root = Path.cwd()
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW

    def owned(path, parent=None, name=None):
        descriptor = os.open(path if parent is None else name, flags,
                             dir_fd=None if parent is None else parent.fd)
        info = os.fstat(descriptor)
        return _OwnedDirectory(path, descriptor, (info.st_dev, info.st_ino),
                               parent=parent, name=name)

    root_handle = owned(root)
    temp_handle = owned(root / "temp", root_handle, "temp")
    phase_handle = owned(root / "temp" / "s3-quality", temp_handle, "s3-quality")
    phase = object.__new__(QualityPhase)
    phase._owned_root = root_handle
    phase._owned_temp = temp_handle
    phase._owned_phase = phase_handle
    phase._artifact_files = 0
    phase._artifact_bytes = 0

    def blocked_fsync(_descriptor):
        _block_with_marker(b"S3_FIXTURE_BLOCKED_RECEIPT_FSYNC_ENTERED")

    os.fsync = blocked_fsync
    phase._write_receipt({"decision": "FIXTURE_NOT_STAGE_PASS"})
    raise RuntimeError("BLOCKED_RECEIPT_FSYNC_RETURNED_UNEXPECTEDLY")


def run(value, request_sha256):
    scenario = value["scenario"]
    _start(value, request_sha256, wrong_identity=scenario == "wrong_identity")
    if scenario == "wrong_identity":
        return 0
    if scenario == "early_exit":
        return 0
    if scenario == "blocking_callback":
        _blocking_quality_callback()
        return 0
    if scenario == "blocking_persistence":
        _blocking_receipt_fsync()
        return 0
    if scenario == "hang_after_history":
        row = value["rows"][0]
        _emit(value, 2, "ROW_STARTED", row)
        _emit(value, 3, "HISTORY_WAIT_STARTED", {**row, "prompt_id": "fixture-prompt-1"})
        # Exercise escalation: the parent must kill this held process after
        # the fixed history deadline; no child process is created here.
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        while True:
            time.sleep(1)
    sequence = 2
    for row in value["rows"]:
        _emit(value, sequence, "ROW_STARTED", row); sequence += 1
        _emit(value, sequence, "HISTORY_WAIT_STARTED", {
            **row, "prompt_id": f"fixture-prompt-{row['ordinal']}"}); sequence += 1
        _emit(value, sequence, "ROW_FINISHED", {**row, "status": "BLOCKED"}); sequence += 1
    _emit(value, sequence, "TERMINAL", {
        "receipt_reference": value["receipt_reference"],
        "receipt_sha256": value["receipt_sha256"],
        "receipt_bytes": value["receipt_bytes"],
    })
    return 0


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 4 or args[0] != "--context" or args[2] != "--context-sha256":
        sys.stderr.write("S3_FIXTURE_REFUSED ARGUMENTS\n")
        return 2
    try:
        value, request_sha256 = _read_context(args[1], args[3])
        actual_worker_sha256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        if actual_worker_sha256 != value["worker_sha256"]:
            raise ValueError("FIXTURE_SOURCE_HASH_MISMATCH")
        return run(value, request_sha256)
    except Exception as error:
        sys.stderr.write("S3_FIXTURE_REFUSED " + type(error).__name__ + "\n")
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
