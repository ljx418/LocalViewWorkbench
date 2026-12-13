"""RC-FINAL review07 corrections.

Three findings, one file, stable node names:

* 07-1 the continuous monitor must drain the observation it already
  dispatched; a cancelled observation and its late error or threshold
  violation may never disappear; a blocking observation must stop the run
  flow timely;
* 07-2 the native control channel is the original wrapper pipe; a generation
  root the wrapper refused must receive no control write at all; the protocol
  identity must agree across the frames;
* 07-3 the candidate membership comes from the named Git tree; a deleted
  tracked asset must not disappear from the comparison.

The concentrated correction groups C1 to C5 of the same packet add the node
names with the prefix 07_4 and 07_5:

* 07-4 the terminal protocol of the reviewed correction-05 profile: the
  budget, the durable receipt order and the one to one reconciliation of every
  prepared generation;
* 07-5 the trusted provenance: the root ACK tool bytes, the verified
  authority instance of the provider and the pinned helper bytes.

The concentrated correction 03 of the same packet completes the 07_2 group
with the frozen admission state table of the managed native generation:

* a generation whose root is proven but whose job identity is not bound, a
  generation whose listener was never proven on the retained pipe, a
  generation whose stop has begun, a generation whose terminal is already
  claimed on the retained pipe, a generation whose retained reader could not
  be drained and a generation whose original wrapper exited without a
  reconciled terminal are never admitted;
* a generation with the valid frames of the live state is admitted, and a
  generation that the original owner reconciled returns to the external
  scope;
* the retained pipe, its readers and the child transport of the wrapper peer
  end inside the event loop that owns them.

Every negative drives the real production owner (OllamaRuntime and the native
platform adapter) or the new profile/sealer entry point. At the isolated
baseline these nodes fail with an explicit business assertion; they never fail
with a missing module or an import error.

The 11_1 group adds the stable identity of a real NTFS root. The identity is
observed by the production probe of the profile through a native file handle
of the Windows host and it is compared with the identity that the capture of
the same run observed. The recorded answers of the host are simulated at the
boundary of the 10-2 nodes and every decision is a production predicate of
the profile: the same identity proves the root, another volume and another
file identity never prove it, an identity that the host did not report and a
malformed identity stay unknown, and the access control and the alias keep
their own duty.
"""
from __future__ import annotations

import asyncio
import hashlib
import importlib
import importlib.util
import inspect
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types

import pytest

PACK = Path(__file__).resolve().parents[2]
if str(PACK) not in sys.path:
    sys.path.insert(0, str(PACK))

from app.errors import AppError
from app.runtime import OllamaRuntime


# --------------------------------------------------------------------------
# Bounded resolution of the new owners. A missing owner is a business gap and
# is reported as such, never as an import failure of the test module.
# --------------------------------------------------------------------------

def _helper(name):
    try:
        return importlib.import_module("tools.execution." + name), None
    except Exception as error:  # noqa: BLE001 - the absence is the finding
        return None, f"{type(error).__name__}: {error}"


def _module_from_path(name, path):
    if not path.is_file():
        return None, "file missing: " + str(path)
    try:
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    except Exception as error:  # noqa: BLE001 - the absence is the finding
        return None, f"{type(error).__name__}: {error}"
    return module, None


def _next_profile():
    return _module_from_path(
        "lvw_next_profile_review07",
        PACK / "reports/resource-cleanup/next-profile/live_harness_next.py")


def _next_sealer():
    return _module_from_path(
        "lvw_next_sealer_review07",
        PACK / "reports/resource-cleanup/next-profile/seal_next01.py")


# --------------------------------------------------------------------------
# Shared fixtures for the native pipe boundary.
# --------------------------------------------------------------------------

class Provider:
    model = "gemma4:26b"

    def __init__(self, ready=False, reason="OLLAMA_UNAVAILABLE"):
        self.ready = ready
        self.reason = reason

    async def readiness(self):
        return {"ready": self.ready, "model": self.model,
                "reason": None if self.ready else self.reason, "loaded": False}


# The peer of the production wrapper. It speaks exactly the frozen protocol:
# fixed-prefix JSON frames with the nonce, the finite stage set, and the disk
# owner record for the terminal Job-empty proof.
PEER_SOURCE = r'''
import json, os, sys, time

mode, owner, nonce = sys.argv[1], sys.argv[2], sys.argv[3]
PREFIX = "LVWPROTO1 "


def frame(stage, **extra):
    row = {"nonce": nonce, "stage": stage}
    row.update(extra)
    sys.stdout.write(PREFIX + json.dumps(row, separators=(",", ":")) + "\n")
    sys.stdout.flush()


def save(state, listening, job_empty):
    row = {"nonce": nonce, "state": state, "pid": 4321, "birth_ticks": 99,
           "listener_owned": listening, "job_owned": True, "job_empty": job_empty}
    with open(owner, "w") as stream:
        stream.write(json.dumps(row, separators=(",", ":")))


def mark_stop():
    """The fixture proves that the stop reached the original pipe."""
    try:
        with open(str(owner) + ".stopmark", "w") as stream:
            stream.write("stop")
    except OSError:
        pass


if mode == "refuse":
    frame("PRELAUNCH_REFUSED", reason="PRIVATE_ROOT_EXISTS")
    sys.exit(3)
if mode == "partial":
    sys.stdout.write(PREFIX + '{"nonce":"' + nonce + '","stage":"ROOT_READY"')
    sys.stdout.flush()
    sys.exit(0)
if mode == "job_then_die":
    frame("ROOT_READY")
    frame("JOB_STARTED", pid=4321, birth_ticks=99)
    sys.exit(9)
if mode == "identity_mismatch":
    # The listener frame carries a foreign identity.
    frame("ROOT_READY")
    frame("JOB_STARTED", pid=4321, birth_ticks=99)
    frame("LISTENING", pid=9999, birth_ticks=99)
    time.sleep(0.3)
    sys.exit(4)
if mode == "idle_job":
    frame("ROOT_READY")
    frame("JOB_STARTED", pid=4321, birth_ticks=99)
    sys.stdin.readline()
    sys.exit(0)
if mode == "eof":
    frame("ROOT_READY")
    frame("JOB_STARTED", pid=4321, birth_ticks=99)
    save("starting", False, False)
    sys.stdin.close()
    time.sleep(0.3)
    save("exited", False, True)
    frame("JOB_EXITED", job_empty=True, pid=4321, birth_ticks=99)
    sys.exit(0)
if mode == "eof_after_listening":
    # The retained pipe ends while the original wrapper stays alive.
    save("starting", False, False)
    frame("ROOT_READY")
    frame("JOB_STARTED", pid=4321, birth_ticks=99)
    save("listening", True, False)
    frame("LISTENING", pid=4321, birth_ticks=99)
    sys.stdout.flush()
    os.close(1)
    time.sleep(5)
    sys.exit(0)
if mode == "slow_stop":
    # The stop of the original wrapper is answered late.
    save("starting", False, False)
    frame("ROOT_READY")
    frame("JOB_STARTED", pid=4321, birth_ticks=99)
    save("listening", True, False)
    frame("LISTENING", pid=4321, birth_ticks=99)
    line = sys.stdin.readline()
    if line.strip() == nonce:
        mark_stop()
        time.sleep(1.5)
        frame("STOP_REQUESTED")
        save("exited", False, True)
        frame("JOB_EXITED", job_empty=True, pid=4321, birth_ticks=99)
        sys.exit(0)
    sys.exit(6)
if mode == "wrong_nonce":
    frame("ROOT_READY")
    frame("JOB_STARTED", pid=4321, birth_ticks=99)
    save("starting", False, False)
    line = sys.stdin.readline()
    if line.strip() == "a-foreign-nonce-value":
        frame("STOP_REQUESTED")
        save("exited", False, True)
        frame("JOB_EXITED", job_empty=True, pid=4321, birth_ticks=99)
        sys.exit(0)
    sys.exit(5)
if mode == "identity_drift":
    # A later frame carries a foreign identity. The contradiction is a
    # protocol error and no later terminal washes it away. The frame arrives
    # after the startup of the generation, so the generation itself starts
    # and the original wrapper still answers its own stop.
    save("starting", False, False)
    frame("ROOT_READY")
    frame("JOB_STARTED", pid=4321, birth_ticks=99)
    save("listening", True, False)
    frame("LISTENING", pid=4321, birth_ticks=99)
    time.sleep(0.4)
    frame("STOP_REQUESTED", pid=4322, birth_ticks=100)
    line = sys.stdin.readline()
    if line.strip() == nonce:
        save("exited", False, True)
        frame("JOB_EXITED", job_empty=True, pid=4321, birth_ticks=99)
        sys.exit(0)
    sys.exit(6)
if mode == "identity_float":
    # A later frame carries a float identity. The real retained reader has
    # to refuse it and the peer still answers its own stop.
    save("starting", False, False)
    frame("ROOT_READY")
    frame("JOB_STARTED", pid=4321, birth_ticks=99)
    save("listening", True, False)
    frame("LISTENING", pid=4321, birth_ticks=99)
    time.sleep(0.4)
    frame("STOP_REQUESTED", pid=4321.0, birth_ticks=99)
    line = sys.stdin.readline()
    if line.strip() == nonce:
        save("exited", False, True)
        frame("JOB_EXITED", job_empty=True, pid=4321, birth_ticks=99)
        sys.exit(0)
    sys.exit(6)
if mode == "identity_bool":
    # A later frame carries a boolean identity. The real retained reader has
    # to refuse it and the peer still answers its own stop.
    save("starting", False, False)
    frame("ROOT_READY")
    frame("JOB_STARTED", pid=4321, birth_ticks=99)
    save("listening", True, False)
    frame("LISTENING", pid=4321, birth_ticks=99)
    time.sleep(0.4)
    frame("STOP_REQUESTED", pid=True, birth_ticks=99)
    line = sys.stdin.readline()
    if line.strip() == nonce:
        save("exited", False, True)
        frame("JOB_EXITED", job_empty=True, pid=4321, birth_ticks=99)
        sys.exit(0)
    sys.exit(6)
if mode == "protocol_error":
    # The retained reader observes a frame that is not a protocol fact. The
    # frame arrives after the startup of the generation and the original
    # wrapper still answers its own stop.
    save("starting", False, False)
    frame("ROOT_READY")
    frame("JOB_STARTED", pid=4321, birth_ticks=99)
    save("listening", True, False)
    frame("LISTENING", pid=4321, birth_ticks=99)
    time.sleep(0.4)
    sys.stdout.write(PREFIX + "{not a protocol frame}\n")
    sys.stdout.flush()
    line = sys.stdin.readline()
    if line.strip() == nonce:
        save("exited", False, True)
        frame("JOB_EXITED", job_empty=True, pid=4321, birth_ticks=99)
        sys.exit(0)
    sys.exit(6)
# mode == "ok"
save("starting", False, False)
frame("ROOT_READY")
frame("JOB_STARTED", pid=4321, birth_ticks=99)
save("listening", True, False)
frame("LISTENING", pid=4321, birth_ticks=99)
line = sys.stdin.readline()
if line.strip() == nonce:
    frame("STOP_REQUESTED")
    save("exited", False, True)
    frame("JOB_EXITED", job_empty=True, pid=4321, birth_ticks=99)
    sys.exit(0)
sys.exit(6)
'''


def _peer_script(tmp_path):
    path = tmp_path / "wrapper_peer.py"
    path.write_text(PEER_SOURCE)
    return path


def _wsl_windows_path(path):
    """The Windows view of a POSIX path in the Linux fixture.

    The production create_root takes its POSIX branch only when the mapped
    parent is a ``\\\\wsl.`` path. The fixture keeps that production decision
    and never claims the Windows ACL or reparse primitives; those need the
    bounded native probe on the real host.
    """
    return "\\\\wsl.localhost\\Ubuntu" + str(path).replace("/", "\\")


def _install_generation_root(monkeypatch, root=None):
    """Prepare the controlled test root of the generation.

    The root is prepared explicitly, so the production creation path only has
    to prove it and never has to create it.
    """
    from app import native_private, native_runtime
    monkeypatch.setattr(native_runtime, "windows", _wsl_windows_path)
    if root is None:
        return
    real = tempfile

    class Shim:
        @staticmethod
        def gettempdir():
            return real.gettempdir()

        @staticmethod
        def mkdtemp(**kwargs):
            # The controlled root already exists. The production path proves
            # it and never writes into it.
            return str(root)

    monkeypatch.setattr(native_private, "tempfile", Shim)


def _install_peer_program(monkeypatch, runtime, provider, peer, mode, forged=None, log=None):
    """Replace the launched program only.

    The production prepare, the private root, the generation record, the
    retained pipes, the separate protocol reader and the whole start, stop and
    close lifecycle stay the production ones.
    """
    from app import native_runtime
    real_prepare = native_runtime.prepare

    def prepare(root, executable):
        native = real_prepare(root, executable)
        native["argv"] = [sys.executable, str(peer), mode, str(native["owner"]), native["nonce"]]
        if forged is not None:
            forged(native)
        if log is not None:
            log.append(native)
        # The peer owns the readiness of the managed service.
        provider.ready = True
        return native

    monkeypatch.setattr(native_runtime, "prepare", prepare)


def _runtime(tmp_path, monkeypatch, peer_mode="ok", root=None, forged=None):
    """The production runtime with a protocol conformant wrapper peer.

    The third value is the list of the generation records the production
    preparation made. It is empty until the production spawn happens.
    """
    provider = Provider()
    executable = tmp_path / "ollama.exe"
    executable.write_bytes(b"fixture")
    runtime = OllamaRuntime(provider, executable, tmp_path)
    _install_generation_root(monkeypatch, root=root)
    peer = _peer_script(tmp_path)
    generations = []
    _install_peer_program(monkeypatch, runtime, provider, peer, peer_mode,
                          forged=forged, log=generations)
    monkeypatch.setattr(OllamaRuntime, "STARTUP_PROBE_ATTEMPTS", 20, raising=False)
    monkeypatch.setattr(OllamaRuntime, "STARTUP_PROBE_INTERVAL", 0.05, raising=False)
    monkeypatch.setattr(OllamaRuntime, "STOP_TIMEOUT_SECONDS", 10, raising=False)
    monkeypatch.setattr(OllamaRuntime, "PROTOCOL_DRAIN_SECONDS", 5, raising=False)
    return runtime, provider, generations


def _tree_state(root):
    """The exact directory listing and content hashes of one root."""
    state = {}
    for path in sorted(Path(root).rglob("*")):
        name = str(path.relative_to(root))
        if path.is_symlink():
            state[name] = "SYMLINK"
        elif path.is_dir():
            state[name] = "DIR"
        elif path.is_file():
            state[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        else:
            state[name] = "OTHER"
    return state


def _pipe_fds_of(pid):
    """The descriptors of this process that are the ends of the pipes of a peer.

    The identity of every end is the pipe it belongs to, so a descriptor that
    was closed and whose number was reused by another pipe can be told apart
    from a descriptor that is still open.
    """
    wanted = set()
    try:
        for name in os.listdir("/proc/%d/fd" % pid):
            try:
                target = os.readlink("/proc/%d/fd/%s" % (pid, name))
            except OSError:
                continue
            if target.startswith("pipe:["):
                wanted.add(target)
    except OSError:
        return {}
    found = {}
    try:
        for name in os.listdir("/proc/self/fd"):
            try:
                target = os.readlink("/proc/self/fd/" + name)
            except OSError:
                continue
            if target in wanted:
                found[int(name)] = target
    except OSError:
        return {}
    return found


def _own_generation_custody(runtime):
    """Take the custody of every generation that this runtime starts.

    The capture happens in the spawn itself, so it is never too late: no
    close and no failed start can have cleared the reference of the runtime
    before the original process, its reader tasks and its transport were
    taken. Every generation of this runtime keeps its own objects.
    """
    custody = []
    real_spawn = runtime._spawn

    async def spawn_with_custody(*args, **kwargs):
        process = await real_spawn(*args, **kwargs)
        custody.append(_capture_generation_custody(runtime, runtime._native,
                                                   process))
        return process

    runtime._spawn = spawn_with_custody
    return custody


def _own_every_generation_custody():
    """The spawn hook that takes the custody of every generation.

    The runtime of a production run is created by the profile itself, so the
    hook is installed on the class. The capture happens in the spawn, before
    any close and before any failed start can clear the reference of the
    runtime.
    """
    custody = []
    real_spawn = OllamaRuntime._spawn

    async def spawn_with_custody(self, *args, **kwargs):
        process = await real_spawn(self, *args, **kwargs)
        custody.append(_capture_generation_custody(self, self._native, process))
        return process

    return custody, spawn_with_custody


def _run_with_custody(runtime, scenario):
    """Run one scenario of a test and release every generation it started.

    The release happens in the loop of the scenario itself and also when the
    scenario failed, was cancelled or timed out. A failure of the release
    never hides the failure of the scenario: the release failure becomes its
    cause and both stay diagnosable.
    """
    custody = _own_generation_custody(runtime)

    async def with_custody():
        failure = None
        try:
            return await scenario
        except BaseException as error:
            failure = error
            raise
        finally:
            cleanup_failures = []
            for item in custody:
                try:
                    await _finish_peer(None, custody=item)
                except BaseException as error:  # noqa: BLE001 - it is reported
                    cleanup_failures.append(error)
            if cleanup_failures:
                if failure is not None:
                    raise failure from cleanup_failures[0]
                raise AssertionError("FIXTURE_CLEANUP_FAILED:" + "; ".join(
                    repr(error) for error in cleanup_failures))

    return asyncio.run(with_custody())


def _capture_generation_custody(runtime, native=None, process=None):
    """The original wrapper, its readers and its transport of one generation.

    The custody of a generation does not depend on the runtime still holding
    a reference to the process: the fixture keeps the original objects and
    reaps them itself, also when the runtime cleared its own reference or
    raised a timeout. The process that was really started is handed in: the
    runtime assigns its own reference only after the spawn returned.
    """
    record = native if native is not None else (getattr(runtime, "_native", None) or {})
    if process is None:
        process = getattr(runtime, "process", None)
    return {"native": record,
            "process": process,
            "protocol_task": record.get("protocol_task"),
            "stderr_task": record.get("stderr_task"),
            "transport": getattr(process, "_transport", None),
            "nonce": record.get("nonce")}


async def _finish_peer(runtime, generation=None, custody=None):
    """Finish the retained pipe, its readers and the child transport.

    The whole teardown happens inside the live event loop that owns the
    peer. No reader and no transport outlives its loop, no warning is
    hidden and no fact of the generation is invented.

    The custody of a generation may be handed in: it holds the original
    wrapper, its reader tasks and its transport, so the teardown never skips
    an old pipe because the runtime has already cleared its reference.

    A teardown that does not finish is reported with the identity of the
    generation and it is never swallowed.
    """
    if custody is not None:
        native = custody.get("native") or {}
        process = custody.get("process")
        readers = [custody.get("protocol_task"), custody.get("stderr_task")]
    else:
        native = generation if generation is not None else (runtime._native or {})
        process = runtime.process
        readers = [native.get("protocol_task"), native.get("stderr_task")]
    for task in readers:
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):
                pass
    if process is None:
        return None
    # The ends of the pipes of this peer are recorded before the teardown, so
    # that the proof of their closure is a proof about those very pipes.
    pipe_fds = _pipe_fds_of(getattr(process, "pid", 0) or 0)
    stdin = getattr(process, "stdin", None)
    if stdin is not None:
        close = getattr(stdin, "close", None)
        if close is not None:
            try:
                close()
            except Exception:  # noqa: BLE001 - the teardown never fails the node
                pass
    if process.returncode is None:
        try:
            process.kill()
        except (ProcessLookupError, OSError):
            pass
    try:
        await process.wait()
    except Exception:  # noqa: BLE001 - the teardown never fails the node
        pass
    for stream in (getattr(process, "stdout", None), getattr(process, "stderr", None)):
        if stream is not None:
            close = getattr(stream, "close", None)
            if close is not None:
                try:
                    close()
                except Exception:  # noqa: BLE001 - the teardown never fails the node
                    pass
    transport = getattr(process, "_transport", None)
    if transport is not None:
        try:
            transport.close()
        except Exception:  # noqa: BLE001 - the teardown never fails the node
            pass
    await asyncio.sleep(0)
    # The resource closure is asserted and never assumed: the wrapper is
    # reaped, its readers are finished and its transport is closed, all of
    # them inside the loop that owns them.
    unfinished = []
    if process.returncode is None:
        unfinished.append("PROCESS_NOT_REAPED")
    for task in readers:
        if task is not None and not task.done():
            unfinished.append("READER_TASK_NOT_FINISHED")
    if transport is not None and not transport.is_closing():
        unfinished.append("TRANSPORT_NOT_CLOSED")
    # A close request is not a closed descriptor. Every end of the pipes of
    # this peer is checked: it is closed, or its number was taken by another
    # pipe of another owner.
    for descriptor, pipe in sorted(pipe_fds.items()):
        try:
            current = os.readlink("/proc/self/fd/%d" % descriptor)
        except OSError:
            continue
        if current == pipe:
            unfinished.append("PIPE_STILL_OPEN:%d" % descriptor)
    if unfinished:
        raise AssertionError("FIXTURE_PEER_NOT_REAPED:" + json.dumps({
            "pid": getattr(process, "pid", None),
            "nonce": custody.get("nonce") if custody else native.get("nonce"),
            "unfinished": unfinished}))
    return process
class BarrierSnapshot:
    """A probe that really runs in a worker thread and waits on a barrier."""

    def __init__(self, release, *, sample=None, error=None, timeout=5.0):
        self.release = release
        self.sample = sample or {"gpu_used_mib": 1000, "gpu_free_mib": 20000,
                                  "gpu_total_mib": 24000, "available_ram_mib": 8000}
        self.error = error
        self.timeout = timeout
        self.entered = threading.Event()
        self.calls = 0

    async def __call__(self):
        return await asyncio.to_thread(self._probe)

    def _probe(self):
        self.calls += 1
        self.entered.set()
        self.release.wait(self.timeout)
        if self.error is not None:
            raise self.error
        return dict(self.sample)


class RecordingReservation:
    """A reservation boundary that records every budget action."""

    def __init__(self, run_id="review07-run"):
        self.run_id = run_id
        self.settled = False
        self.retained = False
        self.settle_calls = []
        self.retain_calls = 0

    def settle(self, actual_calls):
        self.settled = True
        self.settle_calls.append(actual_calls)
        return {"run_id": self.run_id, "actual_model_actions": actual_calls}

    def retain(self):
        self.retained = True
        self.retain_calls += 1


class RecordingWriter:
    def __init__(self):
        self.written = []

    def write(self, name, value):
        self.written.append(name)
        return name


def _monitor_owner():
    module, reason = _helper("monitor_drain")
    assert module is not None, (
        "07-1 DEFECT: no drain-aware monitoring owner. Teardown cancels the "
        "continuous monitor, so an observation that was already dispatched is "
        "discarded and its late error or threshold violation never reaches the "
        "receipt. (" + str(reason) + ")")
    return module


def _profile_owner():
    module, reason = _next_profile()
    assert module is not None, (
        "07-1 DEFECT: no next cleanup profile entry point. The profile has no "
        "terminal accounting for the observations it already dispatched. ("
        + str(reason) + ")")
    return module


def _abort_wiring_owner():
    profile = _profile_owner()
    wiring = getattr(profile, "AbortWiring", None)
    assert wiring is not None, (
        "07-1 DEFECT: the next profile has no abort wiring. The continuous "
        "monitor only records a blocking observation; the run flow is never "
        "told to stop, so a resource violation during the run is not stopped "
        "timely.")
    return wiring


def test_07_1_late_threshold_violation_blocks_pass_and_retains_reservation():
    """The final three probes are good; the late observation is a violation."""
    monitor_module = _monitor_owner()
    profile = _profile_owner()
    release = threading.Event()
    snapshot = BarrierSnapshot(release, sample={"gpu_used_mib": 23552, "gpu_free_mib": 448,
                                                 "gpu_total_mib": 24000, "available_ram_mib": 9000})

    async def scenario():
        monitor = monitor_module.ResourceMonitor(snapshot, interval=5.0, drain_deadline=5.0)
        await monitor.start()
        while not snapshot.entered.is_set():
            await asyncio.sleep(0.01)
        reservation = RecordingReservation()
        terminal = profile.ProfileTerminal(monitor, reservation, RecordingWriter())
        terminal.record_final_samples(
            [{"gpu_used_mib": 1000, "available_ram_mib": 8000},
             {"gpu_used_mib": 1000, "available_ram_mib": 8000},
             {"gpu_used_mib": 1000, "available_ram_mib": 8000}],
            {"gpu_used_mib": 1000})
        # The final probes are complete. The late observation is released now.
        release.set()
        result = await terminal.finalize(status="PASS_REAL_LOADED_RESTART_IMAGE",
                                          actual_calls=2)
        return monitor, reservation, result

    monitor, reservation, result = asyncio.run(scenario())
    assert result["known_terminal"] is False
    assert result["status"] == "FAIL_OR_BLOCKED"
    assert reservation.settled is False
    assert reservation.retained is True
    # The late violation is retained, never discarded.
    assert any(item.get("reason") == "RESOURCE_THRESHOLD_VIOLATION"
               for item in result["blocking"]), result["blocking"]
    assert monitor.dispatched == 1 and monitor.completed == 1


def test_07_1_late_observation_error_is_archived_not_discarded():
    """A late error of an already dispatched observation blocks the pass."""
    monitor_module = _monitor_owner()
    profile = _profile_owner()
    release = threading.Event()
    snapshot = BarrierSnapshot(release, error=RuntimeError("RESOURCE_TELEMETRY_UNAVAILABLE"))

    async def scenario():
        monitor = monitor_module.ResourceMonitor(snapshot, interval=5.0, drain_deadline=5.0)
        await monitor.start()
        while not snapshot.entered.is_set():
            await asyncio.sleep(0.01)
        reservation = RecordingReservation()
        terminal = profile.ProfileTerminal(monitor, reservation, RecordingWriter())
        terminal.record_final_samples(
            [{"gpu_used_mib": 1000, "available_ram_mib": 8000}] * 3,
            {"gpu_used_mib": 1000})
        release.set()
        result = await terminal.finalize(status="PASS_REAL_LOADED_RESTART_IMAGE",
                                          actual_calls=2)
        return monitor, reservation, result

    monitor, reservation, result = asyncio.run(scenario())
    assert result["known_terminal"] is False
    assert result["status"] == "FAIL_OR_BLOCKED"
    assert reservation.settled is False and reservation.retained is True
    assert any(item.get("error") == "RuntimeError" for item in result["errors"]), result["errors"]
    assert monitor.dispatched == 1


def _fixture_terminal_facts(tmp_path, profile):
    """The complete, sourced facts of one drained fixture run.

    The strict terminal of the profile requires the final listener, the
    archived provider ledger with its own digest, the audit of the private
    root of a prepared generation, the provider series of that ledger and the
    baseline of the run. Every part is produced by the production helpers of
    the profile, so the healthy case is proved with real facts and never with
    a hand written summary. The facts are the facts of this fixture ledger
    and of this fixture root; the cumulative ledger of the parent programme
    is never touched.
    """
    base = Path(tmp_path).resolve()
    root = base / "lvw-review07-generation-root"
    root.mkdir(mode=0o700, exist_ok=True)
    os.chmod(root, 0o700)
    ledger = base / "provider-ledger.jsonl"
    ledger.write_text(json.dumps({"event": "provider_call_started",
                                  "gpu_used_mib": 1100,
                                  "available_ram_mib": 8000}) + "\n")
    provider = types.SimpleNamespace(ledger_path=str(ledger))
    child = {"data_root": str(base)}
    provider_ledger, provider_series = profile.archive_provider_ledger(
        provider, child, profile.EvidenceWriter(base))
    identity = profile.root_privacy_facts(root)
    audit = [{"nonce": "a" * 32, "root": str(root),
              "root_identity": identity,
              "prior_identity": identity, "root_removed": False,
              "early": {"state": "listening", "pid": 4242, "birth_ticks": 99},
              "final": {"state": "exited", "pid": 4242, "birth_ticks": 99,
                        "listener_owned": False}}]
    return {"final_listener": {"state": "absent", "reason": "CONNECTION_REFUSED"},
            "provider_ledger": provider_ledger,
            "generation_audit": audit,
            "provider_series": provider_series,
            "baseline": {"gpu_used_mib": 1000, "gpu_free_mib": 20000,
                         "gpu_total_mib": 24000, "available_ram_mib": 8000}}


def test_07_1_stop_drains_in_flight_observation_before_settlement(tmp_path):
    """The drain waits for the observation that was already dispatched."""
    monitor_module = _monitor_owner()
    profile = _profile_owner()
    release = threading.Event()
    snapshot = BarrierSnapshot(release)
    facts = _fixture_terminal_facts(tmp_path, profile)

    async def scenario():
        monitor = monitor_module.ResourceMonitor(snapshot, interval=5.0, drain_deadline=5.0)
        await monitor.start()
        while not snapshot.entered.is_set():
            await asyncio.sleep(0.01)
        reservation = RecordingReservation()
        terminal = profile.ProfileTerminal(monitor, reservation, RecordingWriter())
        terminal.record_final_samples(
            [{"gpu_used_mib": 1000, "available_ram_mib": 8000}] * 3,
            {"gpu_used_mib": 1000})
        release.set()
        result = await terminal.finalize(status="PASS_REAL_LOADED_RESTART_IMAGE",
                                          actual_calls=2, evidence_facts=facts)
        return monitor, reservation, result

    monitor, reservation, result = asyncio.run(scenario())
    assert result["known_terminal"] is True
    assert result["drain"]["state"] == "DRAINED"
    assert result["drain"]["pending"] == 0
    assert reservation.settled is True and reservation.retained is False
    assert reservation.settle_calls == [2]
    assert monitor.completed == 1 and len(result["observations"]) == 1


def test_07_1_drain_timeout_keeps_unknown_and_retains_reservation():
    """A drain that cannot finish keeps the fact and the whole reservation."""
    monitor_module = _monitor_owner()
    profile = _profile_owner()
    release = threading.Event()
    snapshot = BarrierSnapshot(release, timeout=0.6)

    async def scenario():
        monitor = monitor_module.ResourceMonitor(snapshot, interval=5.0, drain_deadline=0.2)
        await monitor.start()
        while not snapshot.entered.is_set():
            await asyncio.sleep(0.01)
        reservation = RecordingReservation()
        terminal = profile.ProfileTerminal(monitor, reservation, RecordingWriter())
        terminal.record_final_samples(
            [{"gpu_used_mib": 1000, "available_ram_mib": 8000}] * 3,
            {"gpu_used_mib": 1000})
        result = await terminal.finalize(status="PASS_REAL_LOADED_RESTART_IMAGE",
                                          actual_calls=2)
        return monitor, reservation, result

    monitor, reservation, result = asyncio.run(scenario())
    assert result["known_terminal"] is False
    assert result["drain"]["state"] == "UNKNOWN"
    assert result["drain"]["pending"] == 1
    assert monitor.drain_timed_out is True
    assert reservation.settled is False and reservation.retained is True
    release.set()


def test_07_1_stop_during_interval_dispatches_no_new_observation():
    """A stop that arrives during the interval prevents the next sample."""
    monitor_module = _monitor_owner()

    async def scenario():
        async def snapshot():
            return {"gpu_used_mib": 1000, "gpu_free_mib": 20000,
                    "gpu_total_mib": 24000, "available_ram_mib": 8000}

        monitor = monitor_module.ResourceMonitor(snapshot, interval=5.0, drain_deadline=2.0)
        await monitor.start()
        await asyncio.sleep(0.05)
        drain = await monitor.stop()
        return monitor, drain

    monitor, drain = asyncio.run(scenario())
    assert monitor.dispatched == 1
    assert drain["state"] == "DRAINED"
    assert drain["pending"] == 0


def test_07_1_double_stop_does_not_drain_twice():
    """The drain terminal is recorded once and never repeated."""
    monitor_module = _monitor_owner()

    async def scenario():
        async def snapshot():
            return {"gpu_used_mib": 1000, "gpu_free_mib": 20000,
                    "gpu_total_mib": 24000, "available_ram_mib": 8000}

        monitor = monitor_module.ResourceMonitor(snapshot, interval=5.0, drain_deadline=2.0)
        await monitor.start()
        await asyncio.sleep(0.05)
        first = await monitor.stop()
        second = await monitor.stop()
        return monitor, first, second

    monitor, first, second = asyncio.run(scenario())
    assert first == second
    assert monitor.dispatched == 1


@pytest.mark.parametrize("gpu,ram,baseline,accepted", [
    (1024, 2048, 0, True),
    (1025, 2048, 0, False),
    (1024, 2047, 0, False),
    (23551, 2048, 22528, True),
    (23552, 2048, 22528, False),
])
def test_07_1_threshold_exact_and_one_over(gpu, ram, baseline, accepted):
    """The unchanged final sample rule, exact value and one over."""
    monitor_module = _monitor_owner()
    assert monitor_module.terminal_sample_ok(
        {"gpu_used_mib": gpu, "available_ram_mib": ram},
        {"gpu_used_mib": baseline}) is accepted


def test_07_1_blocking_observation_stops_the_run_flow():
    """The profile wiring cancels the run flow when an observation violates."""
    monitor_module = _monitor_owner()
    wiring_owner = _abort_wiring_owner()

    async def scenario():
        async def snapshot():
            return {"gpu_used_mib": 23552, "gpu_free_mib": 448,
                    "gpu_total_mib": 24000, "available_ram_mib": 8000}

        holder = {}

        async def run_flow():
            wiring = wiring_owner(asyncio.current_task())
            holder["wiring"] = wiring
            await asyncio.sleep(5)
            return "NOT_STOPPED"

        task = asyncio.create_task(run_flow())
        await asyncio.sleep(0.05)
        wiring = holder["wiring"]
        monitor = monitor_module.ResourceMonitor(snapshot, interval=5.0, drain_deadline=2.0,
                                                 on_blocking=wiring.on_blocking)
        await monitor.start()
        outcome = "NOT_STOPPED"
        try:
            outcome = await asyncio.wait_for(task, timeout=3)
        except asyncio.CancelledError:
            outcome = "STOPPED"
        return outcome, wiring, monitor

    outcome, wiring, monitor = asyncio.run(scenario())
    assert outcome == "STOPPED", (
        "07-1 DEFECT: a blocking observation never stopped the run flow")
    assert wiring.aborted is True
    assert len(wiring.records) == 1
    assert monitor.blocking and monitor.blocking[0]["reason"] == "RESOURCE_THRESHOLD_VIOLATION"


def test_07_1_teardown_never_stops_the_run_flow():
    """The abort wiring is silent while the teardown is still running."""
    wiring_owner = _abort_wiring_owner()

    async def scenario():
        wiring = wiring_owner(None)
        wiring.begin_teardown()
        wiring.on_blocking({"observation": 1, "reason": "RESOURCE_THRESHOLD_VIOLATION"})
        return wiring

    wiring = asyncio.run(scenario())
    assert wiring.aborted is False
    assert len(wiring.records) == 1


# --------------------------------------------------------------------------
# 07-2 · native control without writing an unverified path
# --------------------------------------------------------------------------

def test_07_2_refused_generation_root_receives_no_control_write(tmp_path, monkeypatch):
    """A pre-existing root the wrapper refused keeps its exact bytes."""
    rejected = (tmp_path / "rejected-root").resolve()
    rejected.mkdir(mode=0o700)
    (rejected / "decoy.txt").write_bytes(b"untouched\n")
    before = _tree_state(rejected)

    runtime, provider, generations = _runtime(tmp_path, monkeypatch, peer_mode="refuse", root=rejected)

    async def scenario():
        with pytest.raises(AppError) as raised:
            await runtime.start()
        return raised.value

    error = _run_with_custody(runtime, scenario())
    assert _tree_state(rejected) == before, (
        "07-2 DEFECT: the refused generation root received a control write")
    assert not list(rejected.glob("*.stop")), (
        "07-2 DEFECT: the stop request was written into the refused root")
    assert error.code == "RUNTIME_START_FAILED"
    assert error.details.get("reason") == "PRELAUNCH_REFUSED"
    # A reconciled refusal leaves nothing pending.
    assert runtime._native is None


def test_07_2_prelaunch_refusal_is_not_an_unknown_terminal(tmp_path, monkeypatch):
    """Only a refusal proven before the job may be reported as reconciled."""
    runtime, provider, generations = _runtime(tmp_path, monkeypatch, peer_mode="refuse")

    async def scenario():
        with pytest.raises(AppError) as raised:
            await runtime.start()
        return raised.value

    error = _run_with_custody(runtime, scenario())
    assert error.details.get("reason") == "PRELAUNCH_REFUSED"


def test_07_2_post_job_failure_is_not_downgraded_to_prelaunch(tmp_path, monkeypatch):
    """A failure after the job stage is never reported as a prelaunch refusal."""
    runtime, provider, generations = _runtime(tmp_path, monkeypatch, peer_mode="job_then_die")

    async def scenario():
        with pytest.raises(AppError) as raised:
            await runtime.start()
        return raised.value

    error = _run_with_custody(runtime, scenario())
    assert error.details.get("reason") != "PRELAUNCH_REFUSED"
    assert error.code == "RESOURCE_RELEASE_PENDING"
    # The generation stays pending: nothing is cleared on an unknown terminal.
    assert runtime._native is not None


def test_07_2_pipe_stop_produces_a_known_terminal(tmp_path, monkeypatch):
    """The stop request travels on the original pipe and proves the terminal."""
    runtime, provider, generations = _runtime(tmp_path, monkeypatch, peer_mode="ok")

    async def scenario():
        started = await runtime.start()
        await runtime.close()
        return started

    started = _run_with_custody(runtime, scenario())
    assert started["ollama"]["managed"] is True
    assert runtime._native is None
    assert runtime.process is None
    root = Path(generations[0]["owner"]).parent
    assert not list(root.glob("*.stop")), (
        "07-2 DEFECT: the stop request was written into the generation root")


def test_07_2_eof_is_a_stop_request_for_its_own_job(tmp_path, monkeypatch):
    """The end of the wrapper stdin stops only that job."""
    runtime, provider, generations = _runtime(tmp_path, monkeypatch, peer_mode="eof")

    async def scenario():
        runtime.process = await runtime._spawn()
        await asyncio.sleep(0.1)
        await runtime.close()
        return True

    assert _run_with_custody(runtime, scenario()) is True
    assert runtime._native is None
    assert runtime.process is None


def test_07_2_broken_pipe_is_not_an_unconditional_success(tmp_path, monkeypatch):
    """A broken pipe alone never proves the terminal."""
    runtime, provider, generations = _runtime(tmp_path, monkeypatch, peer_mode="job_then_die")

    async def scenario():
        with pytest.raises(AppError):
            await runtime.start()

    _run_with_custody(runtime, scenario())
    assert runtime._native is not None


def test_07_2_partial_frame_is_unknown_and_never_ready(tmp_path, monkeypatch):
    """An incomplete frame is not a protocol fact."""
    runtime, provider, generations = _runtime(tmp_path, monkeypatch, peer_mode="partial")

    async def scenario():
        with pytest.raises(AppError) as raised:
            await runtime.start()
        return raised.value

    error = _run_with_custody(runtime, scenario())
    assert error.code == "RESOURCE_RELEASE_PENDING"
    assert runtime._native is not None


def test_07_2_wrong_nonce_is_an_unknown_terminal(tmp_path, monkeypatch):
    """A stop request with a foreign nonce never proves the terminal."""
    runtime, provider, generations = _runtime(tmp_path, monkeypatch, peer_mode="wrong_nonce")

    async def scenario():
        with pytest.raises(AppError) as raised:
            await runtime.start()
        return raised.value

    error = _run_with_custody(runtime, scenario())
    assert error.code == "RESOURCE_RELEASE_PENDING"
    assert runtime._native is not None


def test_07_2_forged_owner_file_cannot_bypass_ready(tmp_path, monkeypatch):
    """A forged owner record in the root never makes the generation ready."""

    def forge(native):
        native["owner"].write_text(json.dumps(
            {"nonce": native["nonce"], "state": "listening", "pid": 4321, "birth_ticks": 99,
             "listener_owned": True, "job_owned": True, "job_empty": False}))

    runtime, provider, generations = _runtime(tmp_path, monkeypatch, peer_mode="idle_job", forged=forge)

    async def scenario():
        with pytest.raises(AppError) as raised:
            await runtime.start()
        return raised.value

    error = _run_with_custody(runtime, scenario())
    # The forged record was never read as a ready fact.
    assert error.code == "RESOURCE_RELEASE_PENDING"


def test_07_2_forged_owner_file_cannot_prove_the_terminal(tmp_path, monkeypatch):
    """A forged owner record never replaces the Job-empty pipe proof."""

    def forge(native):
        native["owner"].write_text(json.dumps(
            {"nonce": native["nonce"], "state": "exited", "pid": 4321, "birth_ticks": 99,
             "listener_owned": False, "job_owned": True, "job_empty": True}))

    runtime, provider, generations = _runtime(tmp_path, monkeypatch, peer_mode="job_then_die", forged=forge)

    async def scenario():
        with pytest.raises(AppError) as raised:
            await runtime.start()
        return raised.value

    error = _run_with_custody(runtime, scenario())
    assert error.code == "RESOURCE_RELEASE_PENDING"
    assert runtime._native is not None


def test_07_2_wrapper_script_uses_the_pipe_and_never_the_stop_file(tmp_path, monkeypatch):
    """The production wrapper reads the stop line from stdin."""
    from app import native_runtime
    monkeypatch.setattr(native_runtime, "windows", _wsl_windows_path)
    executable = tmp_path / "ollama.exe"
    executable.write_bytes(b"fixture")
    native = native_runtime.prepare(tmp_path / "runtime", executable)
    script = native["argv"][-1]
    assert ".stop" not in script, (
        "07-2 DEFECT: the production wrapper still polls a stop file in the "
        "generation root")
    assert "ReadLineAsync" in script, (
        "07-2 DEFECT: the production wrapper does not read the stop line from "
        "its own standard input")
    assert "OpenStandardInput" in script, (
        "07-2 DEFECT: the production wrapper does not own its standard input")
    assert "PRELAUNCH_REFUSED" in script, (
        "07-2 DEFECT: the production wrapper cannot report a refusal that "
        "happened before the job")
    assert script.index("PRELAUNCH_REFUSED") < script.index("LvwOwnedJob"), (
        "07-2 DEFECT: the refusal is not proven before the job exists")
    assert script.index("ROOT_READY") < script.index("JOB_STARTED") < script.index("LISTENING"), (
        "07-2 DEFECT: the ready and job frames are not emitted in order")
    assert native.get("control") == "stdin", (
        "07-2 DEFECT: the generation control channel is not the original pipe")


def test_07_2_prelaunch_refusal_is_reconciled_on_close(tmp_path, monkeypatch):
    """A refusal proven before the job is reconciled, not kept pending."""
    runtime, provider, generations = _runtime(tmp_path, monkeypatch, peer_mode="refuse")

    async def scenario():
        runtime.process = await runtime._spawn()
        await asyncio.sleep(0.2)
        await runtime.close()
        return True

    assert _run_with_custody(runtime, scenario()) is True, (
        "07-2 DEFECT: a refusal proven before the job stayed pending on close")
    assert runtime._native is None
    assert runtime.process is None


def test_07_2_protocol_error_never_makes_the_generation_usable(tmp_path, monkeypatch):
    """A protocol error is neither a ready fact nor a terminal fact."""
    runtime, provider, generations = _runtime(tmp_path, monkeypatch, peer_mode="identity_mismatch")

    async def scenario():
        with pytest.raises(AppError) as raised:
            await runtime.start()
        # The status is read in the same event loop as the lifecycle. The
        # oracle of the runtime status is reached through the real await.
        status = await runtime.status()
        # The retained pipe reader, the diagnostics reader and the child
        # transport are finished explicitly. No reader outlives the loop and
        # the proof is stronger than a recycled process id.
        native = runtime._native or {}
        await _finish_peer(runtime, native)
        return raised.value, status

    error, status = _run_with_custody(runtime, scenario())
    assert error.code == "RESOURCE_RELEASE_PENDING"
    # The generation stays in custody and none of its facts is usable.
    assert runtime._native is not None
    assert runtime.current_generation() is None
    assert status["ollama"]["state"] == "error"
    assert status["ollama"]["model_ready"] is False


def _protocol_owner():
    """The protocol state of the native platform adapter, if it has one."""
    try:
        from app import native_runtime
    except Exception as error:  # noqa: BLE001 - the absence is the finding
        return None, f"{type(error).__name__}: {error}"
    state = getattr(native_runtime, "ProtocolState", None)
    encode = getattr(native_runtime, "encode_frame", None)
    if state is None or encode is None:
        return None, "the native platform adapter has no pipe protocol state"
    return (state, encode), None


def test_07_2_protocol_identity_must_agree_across_the_frames():
    """A frame with a foreign identity is a protocol error."""
    owner, reason = _protocol_owner()
    assert owner is not None, (
        "07-2 DEFECT: the native platform adapter has no pipe protocol state; "
        "the identity of the original process cannot be bound to the frames. ("
        + str(reason) + ")")
    state_class, encode_frame = owner
    state = state_class("n")
    state.feed_line(encode_frame("ROOT_READY", "n"))
    state.feed_line(encode_frame("JOB_STARTED", "n", pid=7, birth_ticks=9))
    state.feed_line(encode_frame("LISTENING", "n", pid=8, birth_ticks=9))
    assert state.errors == ["PROTOCOL_IDENTITY_MISMATCH"]
    # A protocol error makes no fact usable.
    assert state.ready() is False
    assert state.terminal() is None
    assert state.refused() is False


def test_07_2_drain_timeout_is_explicit_and_keeps_custody(tmp_path, monkeypatch):
    """A protocol reader that cannot drain keeps the generation in custody."""
    runtime, provider, generations = _runtime(tmp_path, monkeypatch, peer_mode="ok")
    monkeypatch.setattr(OllamaRuntime, "PROTOCOL_DRAIN_SECONDS", 0.2, raising=False)
    drain = getattr(runtime, "_drain_protocol", None)
    assert drain is not None, (
        "07-2 DEFECT: the runtime has no explicit protocol drain; an undrained "
        "reader is indistinguishable from a drained one.")

    async def scenario():
        runtime.process = await runtime._spawn()
        await asyncio.sleep(0.1)
        generation = generations[0]
        real_reader = generation.get("protocol_task")

        async def stuck():
            await asyncio.sleep(30)

        task = asyncio.create_task(stuck())
        generation["protocol_task"] = task
        try:
            status = await drain(generation)
        finally:
            task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):
                pass
            # The real reader, the diagnostics reader and the child transport
            # are finished inside the event loop that owns them. The custody
            # of the generation is a protocol fact, never a live child.
            generation["protocol_task"] = real_reader
            await _finish_peer(runtime, generation)
        return status

    status = _run_with_custody(runtime, scenario())
    assert status == "UNKNOWN", (
        "07-2 DEFECT: the protocol drain has no explicit terminal; an "
        "undrained reader is indistinguishable from a drained one")
    assert runtime._native is not None


# --------------------------------------------------------------------------
# 07-2 · the public admission of the managed native generation
# --------------------------------------------------------------------------

class AdmissionProvider:
    """A provider that records every model action it receives."""

    model = "gemma4:26b"

    def __init__(self, ready=True):
        self.ready = ready
        self.calls = []

    async def readiness(self):
        return {"ready": self.ready, "model": self.model,
                "reason": None if self.ready else "OLLAMA_UNAVAILABLE", "loaded": self.ready}

    async def analyze(self, path, *, mode, content_profile="standard", custom_guidance=""):
        self.calls.append({"mode": mode, "content_profile": content_profile,
                           "custom_guidance": custom_guidance})
        return json.dumps({"message": {"content": "fixture"}}), None


class ManagedProcess:
    """The retained original process of a controlled managed generation."""

    pid = 4321

    def __init__(self):
        self.returncode = None
        self.stdin = None

    async def wait(self):
        return self.returncode


def _managed_runtime(provider, tmp_path, frames, nonce="a" * 32):
    """The production runtime with one controlled managed generation.

    The generation record and the protocol frames are built by the production
    protocol parser, so the runtime observes exactly what a real original
    wrapper would have written on its retained pipe. A baseline without that
    protocol is reported as an explicit business failure, never as an import
    error of the test module.
    """
    owner, reason = _protocol_owner()
    assert owner is not None, (
        "07-2 DEFECT: the native platform adapter has no pipe protocol state; "
        "the public admission of a managed generation cannot be proven. ("
        + str(reason) + ")")
    state_class, encode_frame = owner
    runtime = OllamaRuntime(provider, None, tmp_path)
    state = state_class(nonce)
    for stage, extra in frames:
        state.feed_line(encode_frame(stage, state.nonce, **extra))
    runtime._native = {"nonce": state.nonce, "pipe_state": state, "pipe": True,
                       "job_required": True}
    runtime.process = ManagedProcess()
    return runtime, state


def _public_client(tmp_path, provider, runtime):
    """The public application around the production runtime."""
    from app.config import Settings
    from app.main import create_app
    from fastapi.testclient import TestClient
    app = create_app(Settings(data_root=tmp_path), provider=provider, runtime=runtime)
    return app, TestClient(app, base_url="http://127.0.0.1:18899")


def _upload(client, png_bytes, key):
    response = client.post("/api/v1/media", headers={"Idempotency-Key": key},
                           files={"file": ("sample.png", png_bytes, "image/png")})
    assert response.status_code == 201, response.text
    return response.json()["data"]["id"]


def test_07_2_public_readiness_and_status_deny_a_bad_managed_protocol(tmp_path):
    """A managed generation with a foreign nonce is never public ready."""
    provider = AdmissionProvider()
    runtime, state = _managed_runtime(provider, tmp_path, [
        ("ROOT_READY", {}),
        ("JOB_STARTED", {"pid": 4321, "birth_ticks": 99}),
        ("LISTENING", {"pid": 4321, "birth_ticks": 99}),
    ])
    # The production protocol parser observes the injected foreign nonce.
    _, encode_frame = _protocol_owner()[0]
    state.feed_line(encode_frame("LISTENING", "b" * 32, pid=4321, birth_ticks=99))
    assert state.errors, "the fixture must first establish valid protocol frames"
    app, client = _public_client(tmp_path, provider, runtime)
    try:
        readiness = client.get("/api/v1/readiness")
        status = client.get("/api/v1/runtime/status")
        assert readiness.status_code == 200 and status.status_code == 200
        assert readiness.json()["data"]["ready"] is False, (
            "07-2 DEFECT: the public readiness ignores the bad managed protocol")
        assert status.json()["data"]["ollama"]["model_ready"] is False, (
            "07-2 DEFECT: the runtime advertises the model ready after the "
            "native protocol failure")
        assert status.json()["data"]["ollama"]["state"] == "error"
    finally:
        client.close()


def test_07_2_public_analysis_is_denied_before_a_job_or_the_provider(tmp_path, png_bytes):
    """The public analysis is denied before a job and before the provider."""
    provider = AdmissionProvider()
    runtime, state = _managed_runtime(provider, tmp_path, [
        ("ROOT_READY", {}),
        ("JOB_STARTED", {"pid": 4321, "birth_ticks": 99}),
        ("LISTENING", {"pid": 4321, "birth_ticks": 99}),
    ])
    _, encode_frame = _protocol_owner()[0]
    state.feed_line(encode_frame("LISTENING", "b" * 32, pid=4321, birth_ticks=99))
    assert state.errors, "the fixture must first establish valid protocol frames"
    app, client = _public_client(tmp_path, provider, runtime)
    sentinel = object()
    app.state.analysis.runs["manual-sentinel"] = sentinel
    try:
        media_id = _upload(client, png_bytes, "review07-media")
        denied = client.post("/api/v1/jobs/analyze",
                              headers={"Idempotency-Key": "review07-analysis"},
                              json={"media_ref_id": media_id, "shot_id": None, "mode": "documentary",
                                    "config_profile": "local-default"})
        assert denied.status_code in (409, 503), denied.text
        assert denied.json()["error"]["code"] in ("RESOURCE_RELEASE_PENDING", "MODEL_UNAVAILABLE"), (
            "07-2 DEFECT: the denied analysis did not report a stable public "
            "error code: " + denied.text)
        assert not app.state.analysis.jobs, (
            "07-2 DEFECT: the denied analysis created a job")
        assert provider.calls == [], (
            "07-2 DEFECT: the denied analysis reached the provider")
        assert app.state.analysis.runs["manual-sentinel"] is sentinel, (
            "07-2 DEFECT: the denied analysis touched the manual runs")
        assert client.get("/health").status_code == 200
    finally:
        client.close()


def test_07_2_public_cleanup_remains_reachable_after_the_denial(tmp_path, monkeypatch):
    """The admission denial never disarms the only original stop path."""
    from app import resources

    async def snapshot():
        return {"gpu_used_mib": 400, "gpu_free_mib": 24000,
                "gpu_total_mib": 24400, "available_ram_mib": 8000}

    monkeypatch.setattr(resources, "snapshot", snapshot)
    provider = AdmissionProvider()
    runtime, state = _managed_runtime(provider, tmp_path, [
        ("ROOT_READY", {}),
        ("JOB_STARTED", {"pid": 4321, "birth_ticks": 99}),
        ("LISTENING", {"pid": 4321, "birth_ticks": 99}),
    ])
    _, encode_frame = _protocol_owner()[0]
    state.feed_line(encode_frame("LISTENING", "b" * 32, pid=4321, birth_ticks=99))
    assert state.errors, "the fixture must first establish valid protocol frames"
    app, client = _public_client(tmp_path, provider, runtime)
    try:
        response = client.post("/api/v1/runtime/resources/cleanup",
                               headers={"X-LVW-Control": "local-ui"})
        assert response.status_code == 200, response.text
        assert "status" in response.json()["data"], response.text
        # The generation keeps its custody: the cleanup route was reached and
        # the original pipe control was not disabled by the denial.
        assert runtime._native is not None
    finally:
        client.close()


def test_07_2_public_analysis_is_not_blocked_for_a_healthy_external_service(tmp_path, png_bytes):
    """An external service without a generation of this project still works."""
    provider = AdmissionProvider()
    runtime = OllamaRuntime(provider, None, tmp_path)
    app, client = _public_client(tmp_path, provider, runtime)
    try:
        readiness = client.get("/api/v1/readiness")
        assert readiness.json()["data"]["ready"] is True, (
            "07-2 DEFECT: a healthy external service was blocked by the "
            "managed generation criterion")
        media_id = _upload(client, png_bytes, "review07-external-media")
        accepted = client.post("/api/v1/jobs/analyze",
                               headers={"Idempotency-Key": "review07-external-analysis"},
                               json={"media_ref_id": media_id, "shot_id": None, "mode": "documentary",
                                     "config_profile": "local-default"})
        assert accepted.status_code == 202, accepted.text
        assert len(app.state.analysis.jobs) == 1
        assert provider.calls, (
            "07-2 DEFECT: the healthy external service never received the "
            "analysis")
    finally:
        client.close()


def test_07_2_public_analysis_is_not_blocked_for_a_healthy_managed_service(tmp_path, png_bytes):
    """A managed generation with a valid protocol still carries an analysis."""
    provider = AdmissionProvider()
    runtime, state = _managed_runtime(provider, tmp_path, [
        ("ROOT_READY", {}),
        ("JOB_STARTED", {"pid": 4321, "birth_ticks": 99}),
        ("LISTENING", {"pid": 4321, "birth_ticks": 99}),
    ])
    assert not state.errors, state.errors
    app, client = _public_client(tmp_path, provider, runtime)
    try:
        media_id = _upload(client, png_bytes, "review07-managed-media")
        accepted = client.post("/api/v1/jobs/analyze",
                               headers={"Idempotency-Key": "review07-managed-analysis"},
                               json={"media_ref_id": media_id, "shot_id": None, "mode": "documentary",
                                     "config_profile": "local-default"})
        assert accepted.status_code == 202, accepted.text
        assert len(app.state.analysis.jobs) == 1
        assert provider.calls, (
            "07-2 DEFECT: the healthy managed service never received the "
            "analysis")
    finally:
        client.close()


# --------------------------------------------------------------------------
# 07-2 · the frozen admission state table of the managed generation
# --------------------------------------------------------------------------

STATE_TABLE_NONCE = "a" * 32


def _state_table_generation(provider, tmp_path, stages, *, owner_record=None,
                             process_returncode=None):
    """One controlled managed generation of the frozen admission state table.

    The frames are written by the production protocol parser, so the runtime
    observes exactly what a real original wrapper wrote on its retained pipe.
    The disk record is the owner record of that generation. A baseline without
    that protocol is reported as an explicit business failure, never as an
    import error of the test module.
    """
    owner_pair, reason = _protocol_owner()
    assert owner_pair is not None, (
        "07-2 DEFECT: the native platform adapter has no pipe protocol state; "
        "the admission state table of the managed generation cannot be "
        "proven. (" + str(reason) + ")")
    state_class, encode_frame = owner_pair
    state = state_class(STATE_TABLE_NONCE)
    for stage, extra in stages:
        state.feed_line(encode_frame(stage, STATE_TABLE_NONCE, **extra))
    owner = tmp_path / "generation-owner.json"
    record = {"nonce": STATE_TABLE_NONCE, "state": "listening", "pid": 12345,
              "birth_ticks": 999, "listener_owned": True, "job_owned": True,
              "job_empty": False}
    if owner_record is not None:
        record.update(owner_record)
    owner.write_text(json.dumps(record))
    runtime = OllamaRuntime(provider, None, tmp_path)
    runtime._native = {"nonce": STATE_TABLE_NONCE, "owner": owner,
                       "pipe_state": state, "pipe": True, "job_required": True}
    runtime.process = ManagedProcess()
    runtime.process.pid = 45678
    runtime.process.returncode = process_returncode
    return runtime, state


def _admission_oracles(app, client, runtime, provider, png_bytes, key):
    """Every public oracle of one admission state, collected before any assert.

    The readiness, the runtime status, the generation identity, the analysis
    admission, the job list, the idempotency map, the cancel registrations,
    the provider calls, the manual runs and the health route are read in one
    pass, so that no first assertion hides a later oracle.
    """
    sentinel = object()
    app.state.analysis.runs["manual-sentinel"] = sentinel
    report = {}
    readiness = client.get("/api/v1/readiness")
    body = readiness.json()["data"]
    report["readiness_code"] = readiness.status_code
    report["ready"] = body["ready"]
    report["readiness_reason"] = body.get("reason")
    status = client.get("/api/v1/runtime/status")
    ollama = status.json()["data"]["ollama"]
    report["status_code"] = status.status_code
    report["model_ready"] = ollama["model_ready"]
    report["runtime_state"] = ollama["state"]
    report["runtime_reason"] = ollama["reason"]
    try:
        report["generation"] = runtime.current_generation()
    except AppError as error:
        report["generation"] = "APPERROR:" + error.code
    except Exception as error:  # noqa: BLE001 - the absence is the finding
        # A baseline without the state table raises here. The finding is
        # recorded, not raised, so that the later oracles are reached too.
        report["generation"] = "EXCEPTION:" + type(error).__name__
    media_id = _upload(client, png_bytes, key + "-media")
    submitted = client.post("/api/v1/jobs/analyze",
                             headers={"Idempotency-Key": key + "-analysis"},
                             json={"media_ref_id": media_id, "shot_id": None, "mode": "documentary",
                                   "config_profile": "local-default"})
    report["analyze_code"] = submitted.status_code
    report["analyze_error"] = submitted.json().get("error", {}).get("code")
    report["jobs"] = len(app.state.analysis.jobs)
    report["idempotency"] = len(app.state.analysis.idempotency)
    report["cancels"] = len(app.state.analysis._cancels)
    report["provider_calls"] = len(getattr(provider, "calls", []))
    report["manual_preserved"] = app.state.analysis.runs["manual-sentinel"] is sentinel
    report["health"] = client.get("/health").status_code
    return report


def _assert_denied(report, defect):
    """Every oracle of a managed generation that must never be admitted."""
    assert report["readiness_code"] == 200, defect + ": the readiness route failed"
    assert report["ready"] is False, (
        defect + ": the public readiness admits the generation")
    assert report["model_ready"] is False, (
        defect + ": the runtime advertises the model ready")
    assert report["generation"] is None, (
        defect + ": the generation identity is still bound")
    assert report["analyze_code"] in (409, 503), (
        defect + ": the public analysis was not refused: " + str(report))
    assert report["analyze_error"] in ("RESOURCE_RELEASE_PENDING", "MODEL_UNAVAILABLE"), (
        defect + ": the refused analysis has no stable public error code")
    assert report["jobs"] == 0, (
        defect + ": the refused analysis created a job")
    assert report["idempotency"] == 0, (
        defect + ": the refused analysis registered an idempotency key")
    assert report["cancels"] == 0, (
        defect + ": the refused analysis registered a cancel")
    assert report["provider_calls"] == 0, (
        defect + ": the refused analysis reached the provider")
    assert report["manual_preserved"] is True, (
        defect + ": the refused analysis touched the manual runs")
    assert report["health"] == 200, (
        defect + ": the health route is not reachable")


def test_07_2_state_table_root_ready_only_is_never_admitted(tmp_path, png_bytes):
    """A generation whose root is proven but whose job is not bound is denied."""
    provider = AdmissionProvider()
    runtime, state = _state_table_generation(provider, tmp_path, [("ROOT_READY", {})])
    assert not state.errors, state.errors
    app, client = _public_client(tmp_path, provider, runtime)
    try:
        report = _admission_oracles(app, client, runtime, provider, png_bytes,
                                    "review07-root-ready-only")
    finally:
        client.close()
    _assert_denied(report, "07-2 DEFECT: the root ready only state")


def test_07_2_state_table_job_started_only_is_never_admitted(tmp_path, png_bytes):
    """A generation whose listener was never proven on the pipe is denied."""
    provider = AdmissionProvider()
    runtime, state = _state_table_generation(provider, tmp_path, [
        ("ROOT_READY", {}),
        ("JOB_STARTED", {"pid": 12345, "birth_ticks": 999}),
    ])
    assert not state.errors, state.errors
    app, client = _public_client(tmp_path, provider, runtime)
    try:
        report = _admission_oracles(app, client, runtime, provider, png_bytes,
                                    "review07-job-started-only")
    finally:
        client.close()
    _assert_denied(report, "07-2 DEFECT: the job started only state")


def test_07_2_state_table_unreconciled_terminal_is_never_admitted(tmp_path, png_bytes):
    """A pipe claim of the terminal never replaces the reconciled proof."""
    provider = AdmissionProvider()
    runtime, state = _state_table_generation(provider, tmp_path, [
        ("ROOT_READY", {}),
        ("JOB_STARTED", {"pid": 12345, "birth_ticks": 999}),
        ("LISTENING", {"pid": 12345, "birth_ticks": 999}),
        ("JOB_EXITED", {"pid": 12345, "birth_ticks": 999, "job_empty": True}),
    ], owner_record={"state": "exited", "birth_ticks": 888, "listener_owned": False,
                     "job_owned": True, "job_empty": True},
        process_returncode=0)
    assert not state.errors, state.errors
    app, client = _public_client(tmp_path, provider, runtime)
    try:
        report = _admission_oracles(app, client, runtime, provider, png_bytes,
                                    "review07-unreconciled-terminal")
    finally:
        client.close()
    _assert_denied(report, "07-2 DEFECT: the unreconciled terminal state")


def test_07_2_state_table_stop_requested_is_never_admitted(tmp_path, png_bytes):
    """A generation whose stop has begun never carries a new analysis."""
    provider = AdmissionProvider()
    runtime, state = _state_table_generation(provider, tmp_path, [
        ("ROOT_READY", {}),
        ("JOB_STARTED", {"pid": 12345, "birth_ticks": 999}),
        ("LISTENING", {"pid": 12345, "birth_ticks": 999}),
        ("STOP_REQUESTED", {}),
    ])
    assert not state.errors, state.errors
    app, client = _public_client(tmp_path, provider, runtime)
    try:
        report = _admission_oracles(app, client, runtime, provider, png_bytes,
                                    "review07-stop-requested")
    finally:
        client.close()
    _assert_denied(report, "07-2 DEFECT: the stop requested state")


def test_07_2_state_table_terminal_claim_with_a_live_wrapper_is_never_admitted(
        tmp_path, png_bytes):
    """A terminal claimed on the pipe is denied while the wrapper is alive."""
    provider = AdmissionProvider()
    runtime, state = _state_table_generation(provider, tmp_path, [
        ("ROOT_READY", {}),
        ("JOB_STARTED", {"pid": 12345, "birth_ticks": 999}),
        ("LISTENING", {"pid": 12345, "birth_ticks": 999}),
        ("JOB_EXITED", {"pid": 12345, "birth_ticks": 999, "job_empty": True}),
    ], owner_record={"state": "exited", "listener_owned": False,
                     "job_owned": True, "job_empty": True})
    assert not state.errors, state.errors
    # The original wrapper is still alive: the terminal of this generation is
    # claimed on the pipe, but the original owner has not reconciled it yet.
    assert runtime.process.returncode is None
    app, client = _public_client(tmp_path, provider, runtime)
    try:
        report = _admission_oracles(app, client, runtime, provider, png_bytes,
                                    "review07-terminal-claim-live-wrapper")
    finally:
        client.close()
    _assert_denied(report, "07-2 DEFECT: the claimed terminal of a live wrapper")


def test_07_2_state_table_unknown_drain_is_never_admitted(tmp_path, monkeypatch, png_bytes):
    """A generation whose retained reader cannot be drained is never admitted."""
    provider = AdmissionProvider()
    runtime, state = _state_table_generation(provider, tmp_path, [
        ("ROOT_READY", {}),
        ("JOB_STARTED", {"pid": 12345, "birth_ticks": 999}),
        ("LISTENING", {"pid": 12345, "birth_ticks": 999}),
    ])
    assert not state.errors, state.errors
    monkeypatch.setattr(OllamaRuntime, "PROTOCOL_DRAIN_SECONDS", 0.2, raising=False)

    async def scenario():
        async def stuck():
            await asyncio.sleep(30)

        task = asyncio.create_task(stuck())
        runtime._native["protocol_task"] = task
        try:
            return await runtime._drain_protocol(runtime._native)
        finally:
            task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):
                pass

    drain = asyncio.run(scenario())
    assert drain == "UNKNOWN", (
        "07-2 DEFECT: the protocol drain has no explicit terminal; an "
        "undrained reader is indistinguishable from a drained one")
    app, client = _public_client(tmp_path, provider, runtime)
    try:
        report = _admission_oracles(app, client, runtime, provider, png_bytes,
                                    "review07-unknown-drain")
    finally:
        client.close()
    _assert_denied(report, "07-2 DEFECT: the generation with an unknown drain")


def test_07_2_state_table_normal_listening_is_admitted(tmp_path, png_bytes):
    """A generation with the valid frames of the live state is admitted."""
    provider = AdmissionProvider()
    runtime, state = _state_table_generation(provider, tmp_path, [
        ("ROOT_READY", {}),
        ("JOB_STARTED", {"pid": 12345, "birth_ticks": 999}),
        ("LISTENING", {"pid": 12345, "birth_ticks": 999}),
    ])
    assert not state.errors, state.errors
    app, client = _public_client(tmp_path, provider, runtime)
    try:
        report = _admission_oracles(app, client, runtime, provider, png_bytes,
                                    "review07-normal-listening")
    finally:
        client.close()
    assert report["ready"] is True, (
        "07-2 DEFECT: a healthy managed generation is not public ready")
    assert report["model_ready"] is True, (
        "07-2 DEFECT: a healthy managed generation is not model ready")
    assert report["generation"] == {"nonce": STATE_TABLE_NONCE, "pid": 12345,
                                    "birth_ticks": 999}, (
        "07-2 DEFECT: a healthy managed generation has no identity")
    assert report["analyze_code"] == 202, (
        "07-2 DEFECT: a healthy managed generation cannot carry an analysis")
    assert report["jobs"] == 1, (
        "07-2 DEFECT: the accepted analysis created no job")
    assert report["provider_calls"] == 1, (
        "07-2 DEFECT: the accepted analysis never reached the provider")
    assert report["manual_preserved"] is True, (
        "07-2 DEFECT: the accepted analysis touched the manual runs")
    assert report["health"] == 200


def test_07_2_state_table_reconciled_generation_returns_to_the_external_scope(
        tmp_path, monkeypatch, png_bytes):
    """A generation the original owner reconciled returns to the external scope."""
    runtime, provider, generations = _runtime(tmp_path, monkeypatch, peer_mode="ok")

    async def scenario():
        await runtime.start()
        await runtime.close()

    _run_with_custody(runtime, scenario())
    assert runtime._native is None, (
        "07-2 DEFECT: the reconciled generation was not cleared by its owner")
    app, client = _public_client(tmp_path, provider, runtime)
    try:
        report = _admission_oracles(app, client, runtime, provider, png_bytes,
                                    "review07-reconciled-generation")
    finally:
        client.close()
    assert report["ready"] is True, (
        "07-2 DEFECT: a reconciled generation blocks the external scope")
    assert report["model_ready"] is True, (
        "07-2 DEFECT: a reconciled generation is not model ready")
    assert report["generation"] is None, (
        "07-2 DEFECT: a reconciled generation still has an identity")
    assert report["analyze_code"] == 202, (
        "07-2 DEFECT: a reconciled generation blocks a new analysis")


def test_07_2_stop_path_closes_the_retained_pipe_inside_its_own_event_loop(
        tmp_path, monkeypatch):
    """The production stop closes the retained write end inside its own loop."""
    runtime, provider, generations = _runtime(tmp_path, monkeypatch, peer_mode="ok")

    async def scenario():
        await runtime.start()
        process = runtime.process
        await runtime.close()
        await asyncio.sleep(0.05)
        # The observation of the production stop is taken here, inside the
        # loop that owns the original process and before any cleanup of the
        # fixture. The aftercare of the fixture is never a result of the
        # production: the values below are immutable facts of the production
        # stop, read from the original stdin and from the original transport
        # of the original process.
        stdin = getattr(process, "stdin", None)
        transport = getattr(process, "_transport", None)
        return {
            "process": process,
            "stdin": stdin,
            "write_end_closed": stdin.is_closing() if stdin is not None else None,
            "transport": transport,
            "transport_closed": (getattr(transport, "_closed", False)
                                 if transport is not None else None),
        }

    observation = _run_with_custody(runtime, scenario())
    process = observation["process"]
    assert process is not None
    stdin = observation["stdin"]
    assert stdin is not None, (
        "07-2 DEFECT: the retained pipe of the original process has no write end")
    assert observation["write_end_closed"] is True, (
        "07-2 DEFECT: the retained write end of the original pipe was not "
        "closed by the production stop; its transport outlives its loop")
    transport = observation["transport"]
    assert transport is not None, (
        "07-2 DEFECT: the original process has no child transport")
    assert observation["transport_closed"] is True, (
        "07-2 DEFECT: the child transport of the original pipe was not closed "
        "inside the event loop that owns it")


# --------------------------------------------------------------------------
# 07-3 · complete candidate membership from the named Git tree
# --------------------------------------------------------------------------

CANDIDATE_FILES = {
    "lvw/backend/app/runtime.py": b"# runtime\n",
    "lvw/backend/app/provider.py": b"# provider\n",
    "lvw/frontend/dist/assets/index-ABC.css": b"body{color:#000}\n",
    "lvw/frontend/dist/index.html": b"<html></html>\n",
    "templates/index.txt": b"template\n",
    "LVW_V0_RuntimePatch/custom_nodes/lvw_v0_bridge/core.py": b"# core\n",
    "reports/unified-media/dev-image.png": b"\x89PNG\r\n\x1a\n",
    "tools/execution/monitor_drain.py": b"# monitor\n",
}
PREFIX = "pack/"
EXTRAS = ("tools/execution/monitor_drain.py",)


def _git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True).stdout


def _commit(root, message):
    _git(root, "-c", "user.name=fixture", "-c", "user.email=fixture@invalid",
         "-c", "commit.gpgsign=false", "commit", "-q", "-m", message)


def _candidate_repo(tmp_path, files=None):
    """An isolated candidate tree with the same shape as the pack."""
    root = tmp_path / "repo"
    root.mkdir()
    for name, content in (CANDIDATE_FILES if files is None else files).items():
        target = root / PREFIX / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    _commit(root, "fixture")
    sha = _git(root, "rev-parse", "HEAD").decode().strip()
    return root, sha


def _surviving_manifest(root):
    """The historical enumeration: only the surviving working files."""
    entries = []
    for path in sorted((root / PREFIX).rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        entries.append({"path": str(path.relative_to(root / PREFIX)),
                        "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    return entries


def _membership_owner():
    module, reason = _helper("candidate_membership")
    assert module is not None, (
        "07-3 DEFECT: no candidate membership owner. The membership is derived "
        "from the surviving working tree, so a deleted tracked asset silently "
        "disappears from the comparison. (" + str(reason) + ")")
    return module


def _sealer_owner():
    module, reason = _next_sealer()
    assert module is not None, (
        "07-3 DEFECT: no next profile sealer entry point. The sealer enumerates "
        "the working directory and never compares the complete candidate set. ("
        + str(reason) + ")")
    return module


class RecordingAuthority:
    """A budget authority that records every action."""

    COMPLETE_APPROVAL = "reports/authorization-program-v1-complete-03.approval.json"
    LEDGER = Path("/nonexistent/ledger.sqlite")

    def __init__(self):
        self.actions = []

    def digest(self, path):
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()

    def reserve(self, *args, **kwargs):
        self.actions.append("reserve")

    def bind(self, *args, **kwargs):
        self.actions.append("bind")

    def bind_execution(self, *args, **kwargs):
        self.actions.append("bind_execution")

    def settle(self, *args, **kwargs):
        self.actions.append("settle")
        return {}

    def close_retaining_reservation(self, *args, **kwargs):
        self.actions.append("retain")


def test_07_3_deleted_tracked_asset_is_rejected_before_any_claim(tmp_path):
    """A tracked asset deleted before sealing must still be compared."""
    membership = _membership_owner()
    root, sha = _candidate_repo(tmp_path)
    (root / PREFIX / "lvw/frontend/dist/assets/index-ABC.css").unlink()
    surviving = _surviving_manifest(root)
    assert not any(item["path"].endswith("index-ABC.css") for item in surviving)
    with pytest.raises(membership.MembershipError):
        membership.verify_candidate_membership(root, sha, PREFIX, surviving,
                                               extras=EXTRAS, working_root=root / "pack")


def test_07_3_tree_derived_membership_rejects_the_deleted_working_bytes(tmp_path):
    """The tree-derived manifest still fails when the working bytes are gone."""
    membership = _membership_owner()
    root, sha = _candidate_repo(tmp_path)
    (root / PREFIX / "lvw/frontend/dist/assets/index-ABC.css").unlink()
    manifest = membership.manifest_from_tree(root, sha, PREFIX, extras=EXTRAS)
    assert any(item["path"].endswith("index-ABC.css") for item in manifest)
    with pytest.raises(membership.MembershipError):
        membership.verify_candidate_membership(root, sha, PREFIX, manifest,
                                               extras=EXTRAS, working_root=root / "pack")


def test_07_3_sealer_refuses_before_claim_reserve_and_start(tmp_path):
    """The sealer proves the membership before it creates anything."""
    membership = _membership_owner()
    sealer = _sealer_owner()
    root, sha = _candidate_repo(tmp_path)
    (root / PREFIX / "lvw/frontend/dist/assets/index-ABC.css").unlink()
    out = tmp_path / "run"
    authority = RecordingAuthority()
    # The sealer executes its membership owner from the sealed bytes. The
    # refusal type is the one of the owner that actually refused, never the
    # type of an independently loaded module with the same name.
    refusal = sealer.candidate_membership.MembershipError
    with pytest.raises(refusal) as raised:
        sealer.seal_candidate(root, sha, out=out, authority=authority,
                              budget={"model_calls": 0}, run_id="review07",
                              extras=EXTRAS, prefix=PREFIX, working_root=root / "pack")
    # The deleted tracked member is the reason, not an empty required root.
    assert "index-ABC.css" in str(raised.value), str(raised.value)
    assert not out.exists()
    assert authority.actions == []


def test_07_3_profile_refuses_before_reserve_and_start(tmp_path):
    """The profile proves the membership again before the claim."""
    membership = _membership_owner()
    profile, reason = _next_profile()
    assert profile is not None, (
        "07-3 DEFECT: no next cleanup profile entry point to re-prove the "
        "candidate membership. (" + str(reason) + ")")
    root, sha = _candidate_repo(tmp_path)
    (root / PREFIX / "templates/index.txt").unlink()
    manifest = membership.manifest_from_tree(root, sha, PREFIX, extras=EXTRAS)
    # The profile executes its membership owner from the sealed bytes. The
    # refusal type is the one of the owner that actually refused.
    refusal = profile.candidate_membership.MembershipError
    with pytest.raises(refusal) as raised:
        profile.verify_membership(root, sha, manifest, extras=EXTRAS, prefix=PREFIX,
                                  working_root=root / "pack")
    assert "templates/index.txt" in str(raised.value), str(raised.value)


def test_07_3_missing_sample_is_rejected(tmp_path):
    """The fixed sample is verified even when it is listed separately."""
    membership = _membership_owner()
    root, sha = _candidate_repo(tmp_path)
    manifest = membership.manifest_from_tree(root, sha, PREFIX, extras=EXTRAS)
    without = [item for item in manifest
               if item["path"] != membership.SAMPLE]
    with pytest.raises(membership.MembershipError):
        membership.verify_candidate_membership(root, sha, PREFIX, without,
                                               extras=EXTRAS, working_root=root / "pack")


def test_07_3_extra_untracked_member_is_rejected(tmp_path):
    """An untracked member in the manifest is refused."""
    membership = _membership_owner()
    root, sha = _candidate_repo(tmp_path)
    (root / PREFIX / "lvw/backend/app/untracked.py").write_bytes(b"# new\n")
    manifest = membership.manifest_from_tree(root, sha, PREFIX, extras=EXTRAS)
    manifest.append({"path": "lvw/backend/app/untracked.py",
                     "sha256": hashlib.sha256(b"# new\n").hexdigest()})
    with pytest.raises(membership.MembershipError):
        membership.verify_candidate_membership(root, sha, PREFIX, manifest,
                                               extras=EXTRAS, working_root=root / "pack")


def test_07_3_tampered_bytes_with_recomputed_digest_is_rejected(tmp_path):
    """A recomputed manifest digest never relabels a changed file."""
    membership = _membership_owner()
    root, sha = _candidate_repo(tmp_path)
    target = root / PREFIX / "templates/index.txt"
    target.write_bytes(b"tampered\n")
    manifest = membership.manifest_from_tree(root, sha, PREFIX, extras=EXTRAS)
    for item in manifest:
        if item["path"] == "templates/index.txt":
            item["sha256"] = hashlib.sha256(b"tampered\n").hexdigest()
    with pytest.raises(membership.MembershipError):
        membership.verify_candidate_membership(root, sha, PREFIX, manifest,
                                               extras=EXTRAS, working_root=root / "pack")


def test_07_3_duplicate_member_is_rejected(tmp_path):
    """A repeated member is refused before any comparison."""
    membership = _membership_owner()
    root, sha = _candidate_repo(tmp_path)
    manifest = membership.manifest_from_tree(root, sha, PREFIX, extras=EXTRAS)
    manifest.append(dict(manifest[0]))
    with pytest.raises(membership.MembershipError):
        membership.verify_candidate_membership(root, sha, PREFIX, manifest,
                                               extras=EXTRAS, working_root=root / "pack")


def test_07_3_empty_required_root_is_rejected(tmp_path):
    """An empty required root is never an equal empty set."""
    membership = _membership_owner()
    files = {name: content for name, content in CANDIDATE_FILES.items()
             if not name.startswith("lvw/frontend/dist/")}
    root, sha = _candidate_repo(tmp_path, files=files)
    with pytest.raises(membership.MembershipError):
        membership.manifest_from_tree(root, sha, PREFIX, extras=EXTRAS)


def test_07_3_symlink_member_is_rejected(tmp_path):
    """A tracked symlink is not a regular blob."""
    membership = _membership_owner()
    root, sha = _candidate_repo(tmp_path)
    link = root / PREFIX / "lvw/backend/app/alias.py"
    link.symlink_to(root / PREFIX / "lvw/backend/app/runtime.py")
    _git(root, "add", "-A")
    _commit(root, "symlink")
    sha = _git(root, "rev-parse", "HEAD").decode().strip()
    manifest = membership.manifest_from_tree(root, sha, PREFIX, extras=EXTRAS)
    with pytest.raises(membership.MembershipError):
        membership.verify_candidate_membership(root, sha, PREFIX, manifest,
                                               extras=EXTRAS, working_root=root / "pack")


def test_07_3_candidate_must_be_a_commit(tmp_path):
    """A tree object is not a candidate."""
    membership = _membership_owner()
    root, sha = _candidate_repo(tmp_path)
    tree = _git(root, "rev-parse", sha + "^{tree}").decode().strip()
    # The tree object is the candidate here. The call must reach the Git
    # object type check and not fail with a signature error.
    with pytest.raises(membership.MembershipError) as raised:
        membership.verify_candidate_membership(root, tree, PREFIX, [],
                                               extras=EXTRAS, working_root=root / "pack")
    assert "CANDIDATE_NOT_A_COMMIT" in str(raised.value), str(raised.value)


def test_07_3_complete_membership_is_accepted(tmp_path):
    """The complete set of a healthy candidate is accepted."""
    membership = _membership_owner()
    root, sha = _candidate_repo(tmp_path)
    manifest = membership.manifest_from_tree(root, sha, PREFIX, extras=EXTRAS)
    report = membership.verify_candidate_membership(root, sha, PREFIX, manifest,
                                                    extras=EXTRAS, working_root=root / "pack")
    assert report["candidate_sha"] == sha
    assert set(report["expected"]) == {item["path"] for item in manifest}


# --------------------------------------------------------------------------
# 07-4 · the terminal protocol of the reviewed profile
# --------------------------------------------------------------------------

def _terminal_owner():
    module, reason = _helper("cleanup_terminal")
    assert module is not None, (
        "07-4 DEFECT: no shared cleanup terminal owner. The new profile writes "
        "its own weaker terminal state machine and loses the reviewed budget, "
        "the durable receipt order and the one to one reconciliation of every "
        "prepared generation. (" + str(reason) + ")")
    return module


class RecordingTerminal:
    """A terminal protocol wired to recording callbacks."""

    def __init__(self, module, *, writer=None, settle=None, retain=None, run_id="review07"):
        self.written = []
        self.settled = []
        self.retained = []
        self.protocol = module.TerminalProtocol(
            read_calls=lambda: 2,
            settle=settle or (lambda actual: self.settled.append(actual) or {"actual": actual}),
            retain=retain or (lambda: self.retained.append(True)),
            write=writer or (lambda name, value: self.written.append(name)),
            run_id=run_id)

    def finish(self, result, **kwargs):
        accepted, result = self.protocol.finish(result, **kwargs)
        return accepted, result


def test_07_4_failed_operation_retains_the_whole_reservation():
    """A failed run keeps the whole reservation even with a clean cleanup."""
    module = _terminal_owner()
    terminal = RecordingTerminal(module)
    result = {"status": "FAIL_OR_BLOCKED", "known_terminal": True}
    accepted, result = terminal.finish(result, operation_status="FAIL_OR_BLOCKED",
                                        known=True, errors=[], actual_calls=2)
    assert accepted is False
    assert terminal.settled == []
    assert terminal.retained == [True]
    assert result["status"] == "FAIL_OR_BLOCKED"
    assert result["authorization_terminal"] == "RESERVATION_RETAINED"


def test_07_4_exact_two_debits_are_required_to_settle():
    """Only exactly the expected debit count may release the capacity."""
    module = _terminal_owner()
    for actual in (0, 1, 3):
        terminal = RecordingTerminal(module)
        result = {"status": "PASS_REAL_LOADED_RESTART_IMAGE", "known_terminal": True}
        accepted, result = terminal.finish(result,
                                           operation_status="PASS_REAL_LOADED_RESTART_IMAGE",
                                           known=True, errors=[], actual_calls=actual)
        assert accepted is False, (
            "07-4 DEFECT: a run with " + str(actual) + " model actions settled the budget")
        assert terminal.settled == []
        assert terminal.retained == [True]


def test_07_4_prepared_evidence_is_durable_before_the_settlement():
    """The complete evidence is synced before the capacity is released."""
    module = _terminal_owner()
    order = []

    def write(name, value):
        order.append(("write", name))

    def settle(actual):
        order.append(("settle", actual))
        return {"actual": actual}

    terminal = RecordingTerminal(module, writer=write, settle=settle)
    result = {"status": "PASS_REAL_LOADED_RESTART_IMAGE", "known_terminal": True}
    accepted, result = terminal.finish(result,
                                       operation_status="PASS_REAL_LOADED_RESTART_IMAGE",
                                       known=True, errors=[], actual_calls=2)
    assert accepted is True
    assert order == [("write", "receipt.prepared.json"), ("settle", 2),
                     ("write", "receipt.json")]


def test_07_4_prepared_write_failure_keeps_the_reservation():
    """A prepared evidence that cannot be synced never releases the capacity."""
    module = _terminal_owner()
    written = []

    def write(name, value):
        if name == "receipt.prepared.json":
            raise OSError("PREPARED_EVIDENCE_UNWRITABLE")
        written.append(name)

    terminal = RecordingTerminal(module, writer=write)
    result = {"status": "PASS_REAL_LOADED_RESTART_IMAGE", "known_terminal": True}
    errors = []
    accepted, result = terminal.finish(result,
                                       operation_status="PASS_REAL_LOADED_RESTART_IMAGE",
                                       known=True, errors=errors, actual_calls=2)
    assert accepted is False
    assert terminal.settled == []
    assert terminal.retained == [True]
    assert written == ["receipt.json"]
    assert result["status"] == "FAIL_OR_BLOCKED"


def test_07_4_final_receipt_write_failure_is_not_a_pass():
    """A terminal receipt that cannot be written is never a pass."""
    module = _terminal_owner()

    def write(name, value):
        if name == "receipt.json":
            raise OSError("TERMINAL_RECEIPT_UNWRITABLE")

    terminal = RecordingTerminal(module, writer=write)
    result = {"status": "PASS_REAL_LOADED_RESTART_IMAGE", "known_terminal": True}
    accepted, result = terminal.finish(result,
                                       operation_status="PASS_REAL_LOADED_RESTART_IMAGE",
                                       known=True, errors=[], actual_calls=2)
    assert accepted is False
    assert result["terminal_error"] == "FINAL_RECEIPT_WRITE_FAILED"
    assert result["known_terminal"] is False


def test_07_4_every_prepared_generation_is_reconciled():
    """Every prepared generation is matched against its captured identity."""
    module = _terminal_owner()
    terminal = RecordingTerminal(module)

    class Wrapper:
        returncode = 0

    first = {"nonce": "one"}
    second = {"nonce": "two"}
    history = [first, second]
    captured = {
        "one": {"native": first, "identity": {"nonce": "one", "state": "listening", "pid": 7,
                                              "birth_ticks": 9}, "wrapper": Wrapper()},
        "two": {"native": second, "identity": {"nonce": "two", "state": "listening", "pid": 8,
                                               "birth_ticks": 10}, "wrapper": Wrapper()},
    }

    def proof(native):
        terminal_identity = {"one": {"pid": 7, "birth_ticks": 9},
                             "two": {"pid": 8, "birth_ticks": 10}}
        item = terminal_identity[native["nonce"]]
        return {"nonce": native["nonce"], "state": "exited", "listener_owned": False,
                "pid": item["pid"], "birth_ticks": item["birth_ticks"]}

    known, observations = terminal.protocol.reconcile_generations(history, captured, proof)
    assert known is True
    assert len(observations) == 2
    assert all(item["matched"] for item in observations)

    # A generation whose early identity does not match keeps the terminal unknown.
    captured["two"]["identity"]["pid"] = 99
    known, observations = terminal.protocol.reconcile_generations(history, captured, proof)
    assert known is False
    assert [item["matched"] for item in observations] == [True, False]


def test_07_4_a_missing_captured_generation_keeps_the_terminal_unknown():
    """A prepared generation without its captured identity is not reconciled."""
    module = _terminal_owner()
    terminal = RecordingTerminal(module)

    class Wrapper:
        returncode = 0

    native = {"nonce": "one"}
    captured = {"one": {"native": native, "identity": {"nonce": "one", "state": "listening",
                                                        "pid": 7, "birth_ticks": 9},
                        "wrapper": Wrapper()}}

    def proof(record):
        return {"nonce": "one", "state": "exited", "listener_owned": False,
                "pid": 7, "birth_ticks": 9}

    known, observations = terminal.protocol.reconcile_generations([native], {}, proof)
    assert known is False
    assert observations[0]["matched"] is False


# --------------------------------------------------------------------------
# 07-5 · trusted input and actual execution from one source
# --------------------------------------------------------------------------

def _tool_binding_owner():
    sealer = _sealer_owner()
    verify = getattr(sealer, "verify_tool_bindings", None)
    assert verify is not None, (
        "07-5 DEFECT: the next sealer recomputes the tool digest from the tool "
        "path and ignores the digest the root ACK bound. A changed tool can be "
        "sealed again as a normal one.")
    return verify


def test_07_5_root_ack_tool_drift_is_refused(tmp_path):
    """A tool whose bytes changed after the root ACK is refused."""
    verify = _tool_binding_owner()
    tool = tmp_path / "tool"
    tool.write_bytes(b"bound\n")

    def digest(path):
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()

    bound = {"path": str(tool), "sha256": digest(tool)}

    # The bound bytes are accepted.
    bindings = verify({"python": bound}, digest)
    assert bindings["python"]["sha256"] == bound["sha256"]

    # A changed tool is refused.
    tool.write_bytes(b"changed\n")
    with pytest.raises(ValueError):
        verify({"python": bound}, digest)


def test_07_5_profile_binds_the_verified_authority_instance(monkeypatch):
    """The provider's budget import resolves to the verified authority."""
    fake = types.ModuleType("tools.local_program_authority")
    fake.model_action = lambda *args, **kwargs: None
    monkeypatch.setitem(sys.modules, "tools.local_program_authority", fake)
    profile, reason = _next_profile()
    assert profile is not None, reason
    authority = getattr(profile, "authority", None)
    assert authority is not None, (
        "07-5 DEFECT: the next profile has no verified authority instance.")
    installed = sys.modules.get("tools.local_program_authority")
    assert installed is authority, (
        "07-5 DEFECT: the provider would import an unchecked authority "
        "instance instead of the verified bytes.")
    from tools.local_program_authority import model_action
    assert model_action is authority.model_action


def test_07_5_profile_executes_only_pinned_helper_bytes(monkeypatch):
    """A helper byte that is not the pinned one is never executed."""
    profile, reason = _next_profile()
    assert profile is not None, reason
    pinned = getattr(profile, "TRUSTED_HELPERS", None)
    assert pinned, (
        "07-5 DEFECT: the next profile imports its helper modules with an "
        "ordinary import, so an unchecked bytecode cache or an already loaded "
        "module can replace the sealed helper bytes.")
    for relpath, digest in pinned.items():
        assert hashlib.sha256((PACK / relpath).read_bytes()).hexdigest() == digest
    loader = getattr(profile, "_load_trusted", None)
    assert loader is not None, (
        "07-5 DEFECT: the next profile has no trusted helper loader.")
    monkeypatch.setitem(pinned, "tools/execution/monitor_drain.py", "0" * 64)
    with pytest.raises(ValueError):
        loader("probe", "tools/execution/monitor_drain.py")


# --------------------------------------------------------------------------
# 08 · the concentrated correction 04 of the same packet
# --------------------------------------------------------------------------
#
# The seven findings of the isolated review 08 are the source of this group.
# Every node drives a real production owner or a real production entry point
# and every negative is an explicit business failure:
#
# * 08-1 the stop intent of a generation is registered before the first await
#   of the stop, the end of the retained pipe and a cancelled reader are
#   explicit states, and a generation whose cleanup is pending has no
#   identity any more;
# * 08-2 the provider publishes its lease only after the admission guard, the
#   existing lease and the identity of the generation were checked again
#   after the awaited inventory and the awaited snapshot;
# * 08-3 the pipe protocol has required predecessor stages, one frame per
#   stage and a typed identity on the terminal frame, and a generation without
#   a reader record is never a drained reader;
# * 08-4 the production terminal assembly reads the residue of the runtime
#   and of the provider and binds the listener, the provider ledger, the
#   generation audit and the two source labelled peaks into the prepared
#   evidence;
# * 08-5 the sealer verifies the root ACK, the source root, the Git
#   directory, the complete tool set and the existing cumulative ledger
#   before any output, claim, reservation or Git child process;
# * 08-6 the membership compares the expected set with an independent scan of
#   the actual selected working directories and refuses an extra member and an
#   alias of a parent directory;
# * 08-7 the production callers are the object under test: the production
#   monitor installation, the production terminal assembly, the production
#   provider send path and the production claim.

HEALTHY_SAMPLE = {"gpu_used_mib": 1000, "gpu_free_mib": 20000,
                  "gpu_total_mib": 24000, "available_ram_mib": 8000}


def _digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _admission_provider():
    return AdmissionProvider()


# --------------------------------------------------------------------------
# 08-1 · the state transitions of the managed generation
# --------------------------------------------------------------------------

def test_08_1_stop_intent_closes_the_admission_before_the_pipe_answer(tmp_path, monkeypatch):
    """The stop of a generation closes its admission before the answer.

    The original wrapper answers the stop late. The generation is already
    closed for a new analysis while the answer is still on its way.
    """
    runtime, provider, generations = _runtime(tmp_path, monkeypatch, peer_mode="slow_stop")

    async def scenario():
        await runtime.start()
        native = runtime._native
        marker = Path(str(native["owner"]) + ".stopmark")
        stop = asyncio.create_task(runtime.stop())
        for _ in range(400):
            if marker.exists():
                break
            await asyncio.sleep(0.02)
        verdict = runtime.native_admission()
        generation = runtime.current_generation()
        try:
            await asyncio.wait_for(stop, timeout=15)
        except BaseException:  # noqa: BLE001 - the teardown never fails the node
            pass
        await _finish_peer(runtime, runtime._native or native)
        return verdict, generation, marker.exists()

    verdict, generation, reached = _run_with_custody(runtime, scenario())
    assert reached, (
        "08-1 DEFECT: the stop never reached the original wrapper pipe, so the "
        "admission of the generation was never closed")
    assert verdict.get("admitted") is False, (
        "08-1 DEFECT: a generation whose stop has begun is still admitted")
    assert generation is None, (
        "08-1 DEFECT: a generation whose stop has begun still has an identity")


def test_08_1_premature_reader_eof_closes_the_admission(tmp_path, monkeypatch):
    """The retained pipe that ends while the wrapper lives closes the admission."""
    runtime, provider, generations = _runtime(tmp_path, monkeypatch,
                                              peer_mode="eof_after_listening")

    async def scenario():
        runtime.process = await runtime._spawn()
        native = runtime._native
        for _ in range(400):
            if native.get("reader_state") == "EOF":
                break
            await asyncio.sleep(0.02)
        state = native.get("reader_state")
        verdict = runtime.native_admission()
        generation = runtime.current_generation()
        await _finish_peer(runtime, native)
        return state, verdict, generation

    state, verdict, generation = _run_with_custody(runtime, scenario())
    assert state == "EOF", (
        "08-1 DEFECT: the reader of the retained pipe has no explicit "
        "terminal; the end of the pipe is invisible to the admission")
    assert verdict.get("admitted") is False, (
        "08-1 DEFECT: a generation that lost the observation of its retained "
        "pipe is still admitted")
    assert generation is None, (
        "08-1 DEFECT: a generation that lost the observation of its retained "
        "pipe still has an identity")


def test_08_1_cancelled_reader_is_an_explicit_state(tmp_path, monkeypatch):
    """A cancelled reader is a fact and never a finished observation."""
    runtime, provider, generations = _runtime(tmp_path, monkeypatch, peer_mode="ok")

    async def scenario():
        runtime.process = await runtime._spawn()
        native = runtime._native
        for _ in range(400):
            if native.get("pipe_state") is not None and \
                    "LISTENING" in native["pipe_state"].records:
                break
            await asyncio.sleep(0.02)
        task = native.get("protocol_task")
        assert task is not None, (
            "08-1 DEFECT: the retained pipe of the original wrapper has no "
            "separate reader")
        task.cancel()
        try:
            await task
        except (asyncio.CancelledError, Exception):  # noqa: BLE001
            pass
        state = native.get("reader_state")
        verdict = runtime.native_admission()
        await _finish_peer(runtime, native)
        return state, verdict

    state, verdict = _run_with_custody(runtime, scenario())
    assert state == "CANCELLED", (
        "08-1 DEFECT: a cancelled reader of the retained pipe has no explicit "
        "terminal; a cancelled observation is read as a finished one")
    assert verdict.get("admitted") is False, (
        "08-1 DEFECT: a generation whose reader was cancelled is still "
        "admitted")


def test_08_1_current_generation_rejects_a_cleanup_pending_generation(tmp_path):
    """A generation whose cleanup is pending never carries an identity."""
    provider = _admission_provider()
    runtime, state = _managed_runtime(provider, tmp_path, [
        ("ROOT_READY", {}),
        ("JOB_STARTED", {"pid": 4321, "birth_ticks": 99}),
        ("LISTENING", {"pid": 4321, "birth_ticks": 99}),
    ])
    assert not state.errors, state.errors
    assert runtime.current_generation() is not None, (
        "08-1 DEFECT: a healthy managed generation has no identity")
    runtime._cleanup_pending = {"native": runtime._native}
    try:
        verdict = runtime.native_admission()
        generation = runtime.current_generation()
    finally:
        runtime._cleanup_pending = None
    assert verdict.get("admitted") is False, (
        "08-1 DEFECT: a generation whose cleanup is pending is still admitted")
    assert generation is None, (
        "08-1 DEFECT: a generation whose cleanup is pending still has an "
        "identity")


# --------------------------------------------------------------------------
# 08-2 · the lease publication of the provider
# --------------------------------------------------------------------------

def _admission_provider_with(monkeypatch, inventory, generation_getter, guard=None):
    """A provider of the production class with a controlled admission."""
    from app import resources
    from app.provider import OllamaProvider

    async def snapshot():
        return dict(HEALTHY_SAMPLE)

    monkeypatch.setattr(resources, "snapshot", snapshot)
    provider = OllamaProvider("http://127.0.0.1:11434/api/chat", "gemma4:26b", 5)
    provider._inventory = inventory
    provider._generation_getter = generation_getter
    if guard is not None:
        provider._admission_guard = guard
    return provider


def test_08_2_acquire_refuses_when_the_generation_changes_during_the_await(monkeypatch):
    """A generation that changed while the admission was awaited gets no lease."""
    generation = {"nonce": "a" * 32, "pid": 4321, "birth_ticks": 99}
    state = {"generation": generation}

    async def inventory():
        # The managed generation is invalidated while the admission waits.
        state["generation"] = None
        return []

    provider = _admission_provider_with(monkeypatch, inventory,
                                        lambda: state["generation"])

    async def scenario():
        try:
            await provider.acquire("review08-job")
        except AppError as error:
            return error
        return None

    error = asyncio.run(scenario())
    assert error is not None, (
        "08-2 DEFECT: an admission whose managed generation changed while the "
        "inventory and the snapshot were awaited was published anyway")
    assert error.code == "RESOURCE_RELEASE_PENDING", error.code
    assert provider._lease is None, (
        "08-2 DEFECT: an admission whose managed generation changed during the "
        "await published a lease")


def test_08_2_acquire_rechecks_the_admission_guard_after_the_await(monkeypatch):
    """The admission guard of the caller runs again before the publication."""
    calls = []

    def guard():
        calls.append(len(calls) + 1)
        if len(calls) > 1:
            raise AppError("RESOURCE_RELEASE_PENDING", "本机模型进程未通过准入核对",
                           status_code=409)

    async def inventory():
        return []

    provider = _admission_provider_with(monkeypatch, inventory, lambda: None,
                                        guard=guard)

    async def scenario():
        try:
            await provider.acquire("review08-job")
        except AppError as error:
            return error
        return None

    error = asyncio.run(scenario())
    assert error is not None, (
        "08-2 DEFECT: the admission guard is not executed again after the "
        "awaited inventory and the awaited snapshot")
    assert error.code == "RESOURCE_RELEASE_PENDING", error.code
    assert provider._lease is None, (
        "08-2 DEFECT: a refused admission published a lease")
    assert len(calls) == 2, (
        "08-2 DEFECT: the admission guard ran " + str(len(calls)) +
        " times instead of twice")


def test_08_2_concurrent_acquire_never_overwrites_an_existing_lease(monkeypatch):
    """A second concurrent admission never overwrites a published lease."""
    gate = asyncio.Event()

    async def inventory():
        await gate.wait()
        return []

    provider = _admission_provider_with(monkeypatch, inventory, lambda: None)

    async def scenario():
        first = asyncio.create_task(provider.acquire("review08-job-a"))
        second = asyncio.create_task(provider.acquire("review08-job-b"))
        await asyncio.sleep(0.05)
        gate.set()
        return await asyncio.gather(first, second, return_exceptions=True)

    results = asyncio.run(scenario())
    failures = [item for item in results if isinstance(item, AppError)]
    successes = [item for item in results if item is None]
    assert len(successes) == 1 and len(failures) == 1, (
        "08-2 DEFECT: two concurrent admissions were both published; a lease "
        "can be overwritten by another admission")
    assert failures[0].code == "RESOURCE_RELEASE_PENDING", failures[0].code
    assert provider._lease is not None, (
        "08-2 DEFECT: the published lease of the winning admission is gone")
    assert provider._lease[0] in ("review08-job-a", "review08-job-b")


# --------------------------------------------------------------------------
# 08-3 · the strict protocol of the retained pipe
# --------------------------------------------------------------------------

def test_08_3_job_started_without_root_ready_is_a_protocol_error():
    """A job frame without its root frame is an illegal jump."""
    owner, reason = _protocol_owner()
    assert owner is not None, (
        "08-3 DEFECT: the native platform adapter has no pipe protocol state; "
        "the stage order of the retained pipe cannot be proven. (" +
        str(reason) + ")")
    state_class, encode_frame = owner
    state = state_class("n")
    state.feed_line(encode_frame("JOB_STARTED", "n", pid=7, birth_ticks=9))
    assert state.errors, (
        "08-3 DEFECT: a job frame without its root frame is accepted as a "
        "protocol fact")
    assert state.identity() is None
    assert state.ready() is False


def test_08_3_repeated_identical_stage_is_a_protocol_error():
    """The same stage twice is a contradiction, even with the same bytes."""
    owner, reason = _protocol_owner()
    assert owner is not None, (
        "08-3 DEFECT: the native platform adapter has no pipe protocol state; "
        "the single frame rule cannot be proven. (" + str(reason) + ")")
    state_class, encode_frame = owner
    state = state_class("n")
    state.feed_line(encode_frame("ROOT_READY", "n"))
    state.feed_line(encode_frame("JOB_STARTED", "n", pid=7, birth_ticks=9))
    state.feed_line(encode_frame("LISTENING", "n", pid=7, birth_ticks=9))
    state.feed_line(encode_frame("LISTENING", "n", pid=7, birth_ticks=9))
    assert state.errors, (
        "08-3 DEFECT: the same stage of the retained pipe twice is accepted; "
        "a repeated frame is a contradiction")
    assert state.ok() is False
    assert state.terminal() is None


def test_08_3_terminal_frame_without_identity_is_a_protocol_error():
    """A terminal frame without the identity of the original process is an error."""
    owner, reason = _protocol_owner()
    assert owner is not None, (
        "08-3 DEFECT: the native platform adapter has no pipe protocol state; "
        "the identity of the terminal frame cannot be proven. (" +
        str(reason) + ")")
    state_class, encode_frame = owner
    state = state_class("n")
    state.feed_line(encode_frame("ROOT_READY", "n"))
    state.feed_line(encode_frame("JOB_STARTED", "n", pid=7, birth_ticks=9))
    state.feed_line(encode_frame("JOB_EXITED", "n", job_empty=True))
    assert state.errors, (
        "08-3 DEFECT: a terminal frame without the identity of the original "
        "process is accepted as the proof of the terminal")
    assert state.terminal() is None
    assert state.ok() is False


def test_08_3_missing_reader_record_is_never_a_drained_reader(tmp_path):
    """A generation without a reader record is never a drained reader."""
    runtime = OllamaRuntime(_admission_provider(), None, tmp_path)
    native = {"nonce": "a" * 32}
    drain = asyncio.run(runtime._drain_protocol(native))
    assert drain == "UNKNOWN", (
        "08-3 DEFECT: a generation without a reader record is read as a "
        "drained reader; the absence of the reader is not a proof")


# --------------------------------------------------------------------------
# 08-4 · the production terminal assembly
# --------------------------------------------------------------------------

def _terminal_assembly_owners():
    profile, reason = _next_profile()
    assert profile is not None, (
        "08-4 DEFECT: no next cleanup profile entry point. The production "
        "terminal assembly of the run cannot be proven. (" + str(reason) + ")")
    finalize = getattr(profile.ProfileTerminal, "finalize", None)
    assert finalize is not None, (
        "08-4 DEFECT: the next profile has no terminal assembly.")
    parameters = inspect.signature(finalize).parameters
    assert "runtime" in parameters and "provider" in parameters, (
        "08-4 DEFECT: the production terminal assembly never reads the runtime "
        "and the provider, so a run with a remaining lease or a pending "
        "cleanup can still settle the reservation")
    assemble = getattr(profile, "assemble_prepared_evidence", None)
    assert assemble is not None, (
        "08-4 DEFECT: the production run has no evidence assembly, so the "
        "prepared receipt cannot be recomputed from the machine facts")
    return profile, finalize, assemble


def test_08_4_terminal_assembly_refuses_to_settle_while_a_lease_remains():
    """A remaining lease keeps the whole reservation."""
    profile, finalize, assemble = _terminal_assembly_owners()
    monitor_module = _monitor_owner()

    async def scenario():
        async def snapshot():
            return dict(HEALTHY_SAMPLE)

        monitor = monitor_module.ResourceMonitor(snapshot, interval=0.05,
                                                 drain_deadline=2.0)
        await monitor.start()
        reservation = RecordingReservation()
        terminal = profile.ProfileTerminal(monitor, reservation, RecordingWriter())
        runtime = types.SimpleNamespace(_owned=lambda: False, _native=None,
                                         _cleanup_pending=None)
        provider = types.SimpleNamespace(_lease=("review08-job", dict(HEALTHY_SAMPLE)))
        return await terminal.finalize(status="PASS_REAL_LOADED_RESTART_IMAGE",
                                       actual_calls=2, runtime=runtime, provider=provider)

    result = asyncio.run(scenario())
    assert result["known_terminal"] is False, (
        "08-4 DEFECT: the production terminal assembly settled a run whose "
        "provider still holds a lease")
    assert result["status"] == "FAIL_OR_BLOCKED", result["status"]


def test_08_4_prepared_evidence_binds_the_listener_the_ledger_and_the_audit():
    """The prepared evidence is recomputable from the machine facts."""
    profile, finalize, assemble = _terminal_assembly_owners()
    evidence = assemble(
        final_listener={"state": "absent", "reason": "CONNECTION_REFUSED"},
        provider_ledger={"path": "provider-ledger.jsonl", "sha256": "a" * 64,
                         "bytes": 12},
        generation_audit=[{"nonce": "a" * 32, "root": "/private/root",
                           "early": {"pid": 4321}, "final": {"pid": 4321}}],
        monitor_series=[{"observation": 1, "gpu_used_mib": 1000}],
        provider_series=[{"event": "running_resource_sample", "gpu_used_mib": 1200}],
        baseline={"gpu_used_mib": 900})
    assert evidence["final_listener"]["state"] == "absent", evidence
    assert evidence["provider_ledger"]["sha256"] == "a" * 64, evidence
    assert evidence["generation_audit"], evidence
    # The two observation series keep their own source and their own peak.
    assert evidence["monitor_series"]["source"] == "outer_monitor", evidence
    assert evidence["provider_series"]["source"] == "provider_ledger", evidence
    assert evidence["peaks"]["monitor"]["gpu_used_mib"] == 1000, evidence
    assert evidence["peaks"]["provider"]["gpu_used_mib"] == 1200, evidence
    # A missing part is an error and never a hand written summary.
    with pytest.raises(ValueError):
        assemble(final_listener=None, provider_ledger=None, generation_audit=[],
                 monitor_series=[], provider_series=[], baseline={})


def test_08_4_a_failed_evidence_assembly_keeps_the_reservation():
    """An evidence that cannot be assembled keeps the whole reservation."""
    profile, finalize, assemble = _terminal_assembly_owners()
    monitor_module = _monitor_owner()

    async def scenario():
        async def snapshot():
            return dict(HEALTHY_SAMPLE)

        monitor = monitor_module.ResourceMonitor(snapshot, interval=0.05,
                                                 drain_deadline=2.0)
        await monitor.start()
        reservation = RecordingReservation()
        terminal = profile.ProfileTerminal(monitor, reservation, RecordingWriter())
        try:
            assemble(final_listener=None, provider_ledger=None, generation_audit=[],
                     monitor_series=[], provider_series=[], baseline={})
        except ValueError as error:
            terminal.record_error("evidence.assembly", type(error).__name__)
        return await terminal.finalize(status="PASS_REAL_LOADED_RESTART_IMAGE",
                                       actual_calls=2)

    result = asyncio.run(scenario())
    assert result["known_terminal"] is False, (
        "08-4 DEFECT: a run whose evidence could not be assembled is still a "
        "known terminal")
    assert result["status"] == "FAIL_OR_BLOCKED", result["status"]


# --------------------------------------------------------------------------
# 08-5 · the root ACK of the sealer
# --------------------------------------------------------------------------

SEALER_TOOLS = ("chromium", "git", "nvidia-smi", "ollama", "powershell", "python",
                "wslpath")
# The tool of the ACK and the program that is really selected on the host.
SEALER_SELECTION = {"git": "git", "nvidia-smi": "nvidia-smi",
                    "powershell": "powershell.exe", "python": "python3",
                    "wslpath": "wslpath"}
# The explicit fallback of the shell of the host.
POWERSHELL_FALLBACK = ("/mnt/c/Windows/System32/WindowsPowerShell/v1.0/"
                       "powershell.exe")


def _seal_ledger(tmp_path):
    """An existing cumulative ledger of the controlled shape.

    The shape is the shape of the authority: the very same children table,
    the very same column names, the very same SQLite types and the very same
    primary key. A ledger with a table of the same name and a different
    structure is not a ledger of this programme.
    """
    import sqlite3
    path = tmp_path / "fixture-ledger.sqlite"
    with sqlite3.connect(path) as db:
        # The very same ledger of the controlled shape is reused. A second
        # call of the preparation never creates a second table of the same
        # name: the alias of that ledger is then refused by the sealer and
        # not by the preparation of the fixture.
        db.execute("CREATE TABLE IF NOT EXISTS children (run TEXT PRIMARY KEY, stage TEXT, "
                   "cap INTEGER, seconds INTEGER, full INTEGER, cpu INTEGER, starts TEXT, "
                   "issued REAL, expires REAL, calls INTEGER DEFAULT 0, checkpoint INTEGER DEFAULT 0, "
                   "active INTEGER DEFAULT 1, elapsed INTEGER DEFAULT 0, child_path TEXT, child_hash TEXT, "
                   "bindings_path TEXT, bindings_hash TEXT)")
    return path


def _seal_ack(tmp_path, *, ledger=None, source_root=None):
    """A root ACK of the controlled shape of this test module.

    The python of the ACK is the interpreter of the run and the ollama of
    the ACK is the fixed executable of the managed runtime. The controlled
    executable of this test module is that configuration.
    """
    source_root = source_root or PACK
    ledger_path = ledger or _seal_ledger(tmp_path)
    identity = ledger_path.stat()
    tools = tmp_path / "tools"
    tools.mkdir(exist_ok=True)
    bindings = {}
    chromium = tools / "chromium"
    chromium.write_bytes(b"fixture:chromium")
    bindings["chromium"] = {"path": str(chromium), "sha256": _digest(chromium)}
    for name, program in SEALER_SELECTION.items():
        if name == "python":
            # The interpreter that really runs this module.
            path = Path(sys.executable).resolve()
        elif name == "powershell":
            # The shell of the host with its explicit fallback. The run
            # always selects one of the two.
            path = Path(shutil.which(program) or POWERSHELL_FALLBACK)
        else:
            selected = shutil.which(program)
            if selected:
                path = Path(selected)
            else:
                path = tools / name
                path.write_bytes(("fixture:" + name).encode())
        bindings[name] = {"path": str(path), "sha256": _digest(path)}
    ollama = Path(os.environ.get("LVW_OLLAMA_EXE") or
                  "/mnt/c/Users/Administrator/AppData/Local/Programs/Ollama/ollama.exe")
    if not ollama.is_file():
        ollama = tools / "ollama"
        ollama.write_bytes(b"fixture:ollama")
    bindings["ollama"] = {"path": str(ollama), "sha256": _digest(ollama)}
    return {
        "root_ack": True,
        "source_root": str(source_root),
        "git_dir": None,
        "run_id": "review08-run",
        "ledger": {"path": str(ledger_path), "device": identity.st_dev,
                   "inode": identity.st_ino},
        "tool_bindings": bindings,
    }


def _seal_owners():
    sealer, reason = _next_sealer()
    assert sealer is not None, (
        "08-5 DEFECT: no next profile sealer entry point. The root ACK, the "
        "tools and the cumulative ledger are never verified before the "
        "reservation. (" + str(reason) + ")")
    verify = getattr(sealer, "verify_root_ack", None)
    assert verify is not None, (
        "08-5 DEFECT: the next sealer does not verify the root ACK; a run can "
        "be sealed without the acknowledged root, the tools and the ledger")
    return sealer, verify


def _verify_ack(sealer, verify, ack, tmp_path):
    return verify(ack, source_root=Path(ack["source_root"]),
                  expected_ledger=ack["ledger"]["path"], digest=_digest)


def test_08_5_sealer_refuses_a_missing_root_ack(tmp_path):
    """An ACK without the root acknowledgement is refused."""
    sealer, verify = _seal_owners()
    ack = _seal_ack(tmp_path)
    ack.pop("root_ack")
    with pytest.raises(ValueError) as raised:
        _verify_ack(sealer, verify, ack, tmp_path)
    assert "ROOT_ACK" in str(raised.value), str(raised.value)


def test_08_5_sealer_refuses_a_ledger_that_does_not_exist(tmp_path):
    """The cumulative ledger of the parent programme must already exist."""
    sealer, verify = _seal_owners()
    ack = _seal_ack(tmp_path)
    ack["ledger"]["path"] = str(tmp_path / "absent-ledger.sqlite")
    with pytest.raises(ValueError) as raised:
        _verify_ack(sealer, verify, ack, tmp_path)
    assert "LEDGER" in str(raised.value), str(raised.value)


def test_08_5_sealer_refuses_an_incomplete_tool_set(tmp_path):
    """The complete set of the acknowledged tools is required."""
    sealer, verify = _seal_owners()
    ack = _seal_ack(tmp_path)
    ack["tool_bindings"].pop("git")
    with pytest.raises(ValueError) as raised:
        _verify_ack(sealer, verify, ack, tmp_path)
    assert "TOOL" in str(raised.value), str(raised.value)


def test_08_5_sealer_refuses_a_git_dir_that_does_not_match(tmp_path):
    """The Git that will really run is the Git of the ACK."""
    sealer, verify = _seal_owners()
    ack = _seal_ack(tmp_path)
    ack["git_dir"] = str(tmp_path / "not-the-repository")
    with pytest.raises(ValueError) as raised:
        _verify_ack(sealer, verify, ack, tmp_path)
    assert "GIT" in str(raised.value), str(raised.value)


def test_08_5_the_acknowledged_roots_are_accepted(tmp_path):
    """A complete ACK of the controlled shape is accepted."""
    sealer, verify = _seal_owners()
    ack = _seal_ack(tmp_path)
    git_path = ack["tool_bindings"]["git"]["path"]
    ack["git_dir"] = sealer.actual_git_dir(Path(ack["source_root"]), git_path)
    accepted = _verify_ack(sealer, verify, ack, tmp_path)
    assert accepted["git"] == git_path, accepted
    assert accepted["ledger"]["path"] == ack["ledger"]["path"], accepted
    assert set(accepted["tool_bindings"]) == set(SEALER_TOOLS), accepted


def test_08_5_the_production_sealer_binds_the_cumulative_ledger(tmp_path):
    """The production sealer compares the ACK with the ledger of the authority."""
    sealer, verify = _seal_owners()
    ack = _seal_ack(tmp_path)
    # The production sealer uses the ledger of the verified authority, so an
    # ACK that binds another ledger is refused before any output, claim or
    # reservation exists.
    path = tmp_path / "root-ack.json"
    path.write_text(json.dumps(ack))
    with pytest.raises(ValueError) as raised:
        sealer.main(path)
    assert "LEDGER" in str(raised.value), str(raised.value)
    assert not (sealer.BASE / "runs" / ack.get("run_id", "review08")).exists()


# --------------------------------------------------------------------------
# 08-6 · the actual selected working directories
# --------------------------------------------------------------------------

def test_08_6_extra_untracked_file_in_a_selected_root_is_rejected(tmp_path):
    """An untracked file inside a selected root is refused."""
    membership = _membership_owner()
    root, sha = _candidate_repo(tmp_path)
    manifest = membership.manifest_from_tree(root, sha, PREFIX, extras=EXTRAS)
    (root / PREFIX / "lvw/backend/app/untracked.py").write_bytes(b"# new\n")
    with pytest.raises(membership.MembershipError) as raised:
        membership.verify_candidate_membership(root, sha, PREFIX, manifest,
                                               extras=EXTRAS, working_root=root / "pack")
    assert "untracked.py" in str(raised.value), str(raised.value)


def test_08_6_parent_directory_alias_of_a_member_is_rejected(tmp_path):
    """A parent directory that is an alias of a path outside the root is refused."""
    membership = _membership_owner()
    root, sha = _candidate_repo(tmp_path)
    manifest = membership.manifest_from_tree(root, sha, PREFIX, extras=EXTRAS)
    pack = root / PREFIX
    outside = tmp_path / "outside"
    outside.mkdir()
    shutil.copytree(pack / "lvw/backend/app", outside / "app")
    shutil.rmtree(pack / "lvw/backend/app")
    (pack / "lvw/backend/app").symlink_to(outside / "app")
    with pytest.raises(membership.MembershipError) as raised:
        membership.verify_candidate_membership(root, sha, PREFIX, manifest,
                                               extras=EXTRAS, working_root=pack)
    assert "ALIAS" in str(raised.value).upper(), str(raised.value)


# --------------------------------------------------------------------------
# 08-7 · the production callers
# --------------------------------------------------------------------------

def test_08_7_production_monitor_installation_stops_the_run_flow_and_drains():
    """The production monitor stops the run flow and the teardown drains it."""
    profile, reason = _next_profile()
    assert profile is not None, (
        "08-7 DEFECT: no next cleanup profile entry point. The production "
        "monitor installation of the run cannot be proven. (" + str(reason) + ")")
    install = getattr(profile, "install_run_monitor", None)
    assert install is not None, (
        "08-7 DEFECT: the production run has no monitor installation; the "
        "continuous monitor of the run is never bound to the abort wiring")
    assert "install_run_monitor" in profile.run.__code__.co_names, (
        "08-7 DEFECT: the production run does not call the monitor "
        "installation boundary")
    state = {"aborted": False, "drain": None, "blocking": []}

    async def snapshot():
        return {"gpu_used_mib": 23552, "gpu_free_mib": 448,
                "gpu_total_mib": 24000, "available_ram_mib": 8000}

    async def scenario():
        async def run_flow():
            wiring = profile.AbortWiring(asyncio.current_task())
            monitor = await install(wiring, snapshot, interval=5.0, drain_deadline=2.0)
            try:
                await asyncio.sleep(5)
            except asyncio.CancelledError:
                state["aborted"] = True
                raise
            finally:
                # The teardown keeps the monitoring and finishes it.
                state["drain"] = await monitor.stop()
                state["blocking"] = list(monitor.blocking)

        task = asyncio.create_task(run_flow())
        try:
            await asyncio.wait_for(task, timeout=15)
        except BaseException:  # noqa: BLE001 - the abort of the run is the oracle
            pass

    asyncio.run(scenario())
    assert state["aborted"] is True, (
        "08-7 DEFECT: a blocking observation of the production monitor never "
        "stopped the run flow")
    assert state["drain"] is not None and state["drain"]["state"] == "DRAINED", (
        "08-7 DEFECT: the teardown of the run flow did not drain the monitor")
    assert state["blocking"], (
        "08-7 DEFECT: the blocking observation was not retained by the monitor")


def _fixture_root_identity(tmp_path, profile):
    """The real privacy facts of a private root of this test.

    The root is a real private directory under the temporary directory of
    the test and the facts are read by the real audit of the profile. A node
    never hands a hand written set of truths to the terminal and the rule
    that a root which cannot be observed any more is missing evidence stays
    in force.
    """
    root = Path(tmp_path).resolve() / "lvw-review07-generation-root"
    root.mkdir(mode=0o700, exist_ok=True)
    os.chmod(root, 0o700)
    identity = profile.root_privacy_facts(root)
    assert identity is not None, (
        "09-2 DEFECT: the audit of the profile read no facts of the private "
        "root of this test")
    return identity


def test_08_7_production_terminal_assembly_settles_only_without_residue(tmp_path):
    """The production terminal assembly settles only a run without residue."""
    profile, finalize, assemble = _terminal_assembly_owners()
    monitor_module = _monitor_owner()
    written = {}

    class Writer:
        def write(self, name, value):
            written[name] = value
            return name

    # The private root of the fixture is a real private directory and
    # the real audit of the profile reads its facts. The node never
    # hands a hand written set of truths to the terminal.
    root_identity = _fixture_root_identity(tmp_path, profile)

    async def scenario(residue):
        entered = threading.Event()

        async def snapshot():
            # The observation is really dispatched before the terminal of the
            # run begins. A stop that arrives before the first observation
            # would prove nothing about the series of the run.
            entered.set()
            return dict(HEALTHY_SAMPLE)

        monitor = monitor_module.ResourceMonitor(snapshot, interval=0.05,
                                                 drain_deadline=2.0)
        await monitor.start()
        while not entered.is_set():
            await asyncio.sleep(0.01)
        reservation = RecordingReservation()
        terminal = profile.ProfileTerminal(monitor, reservation, Writer())
        runtime = types.SimpleNamespace(_owned=lambda: False, _native=None,
                                         _cleanup_pending=None)
        provider = types.SimpleNamespace(_lease=residue)
        evidence = assemble(
            final_listener={"state": "absent"},
            provider_ledger={"path": "provider-ledger.jsonl", "sha256": "b" * 64},
            generation_audit=[{"nonce": "a" * 32,
                              "root_identity": root_identity,
                              "prior_identity": root_identity}],
            monitor_series=[{"gpu_used_mib": 1000}],
            provider_series=[{"gpu_used_mib": 1100}],
            baseline={"gpu_used_mib": 900})
        result = await terminal.finalize(status="PASS_REAL_LOADED_RESTART_IMAGE",
                                         actual_calls=2, runtime=runtime,
                                         provider=provider, evidence=evidence)
        return reservation, result

    reservation, result = asyncio.run(scenario(None))
    assert reservation.settled is True and reservation.retained is False, (
        "08-7 DEFECT: the production terminal assembly did not settle a run "
        "without residue")
    prepared = written.get("receipt.prepared.json")
    assert prepared is not None, (
        "08-7 DEFECT: the production terminal assembly wrote no prepared "
        "evidence")
    assert prepared["final_listener"]["state"] == "absent", prepared
    assert prepared["provider_ledger"]["sha256"] == "b" * 64, prepared
    assert prepared["peaks"]["monitor"]["gpu_used_mib"] == 1000, prepared
    assert prepared["peaks"]["provider"]["gpu_used_mib"] == 1100, prepared
    # The same assembly with a remaining lease keeps the whole reservation.
    reservation, result = asyncio.run(scenario(("review08-job", dict(HEALTHY_SAMPLE))))
    assert reservation.settled is False and reservation.retained is True, (
        "08-7 DEFECT: the production terminal assembly settled a run with a "
        "remaining lease")
    assert result["known_terminal"] is False, result


def _fixture_authority(ledger_path):
    """The verified authority with an isolated fixture ledger.

    The bytes of the production authority are used. Only the ledger is the
    fixture ledger of this test, so the cumulative ledger of the parent
    programme and the real model are never touched. Every receipt of a test
    that uses this authority is a fixture receipt and never a production
    receipt.
    """
    from tools import local_program_authority as real

    class FixtureAuthority:
        COMPLETE_APPROVAL = real.COMPLETE_APPROVAL
        LEDGER = Path(ledger_path)

        def __init__(self):
            self.actions = []

        def approved(self, root=real.ROOT):
            self.actions.append("approved")
            return real.approved(root)

        def digest(self, path):
            return real.digest(path)

        def reserve(self, run, stage, budget, seconds, full, **kwargs):
            self.actions.append("reserve")
            kwargs.pop("ledger", None)
            return real.reserve(run, stage, budget, seconds, full,
                                ledger=self.LEDGER, **kwargs)

        def bind(self, run, child):
            self.actions.append("bind")
            return real.bind(run, child, ledger=self.LEDGER)

        def bind_execution(self, run, bindings_path):
            self.actions.append("bind_execution")
            return real.bind_execution(run, bindings_path, ledger=self.LEDGER)

        def settle(self, run, observed_calls):
            self.actions.append("settle")
            return real.settle(run, observed_calls, ledger=self.LEDGER)

        def close_retaining_reservation(self, run):
            self.actions.append("retain")
            return real.close_retaining_reservation(run, ledger=self.LEDGER)

        def model_action(self, child_path):
            """The real debit of the real authority on the isolated ledger.

            The bytes of the production authority do the debit. The facade
            only proves that the child of this run is bound to the isolated
            fixture ledger, so the cumulative ledger of the parent programme
            is never written by a fixture.
            """
            self.actions.append("model_action")
            child = json.loads(Path(child_path).read_text())
            if child.get("budget_ledger") != str(self.LEDGER):
                raise ValueError("FIXTURE_LEDGER_MISMATCH")
            return real.model_action(child_path)

    return FixtureAuthority()


def _fixture_child(authority, ledger, run_id, *, budget, frozen_files, samples=()):
    """A valid child authorization of the fixture ledger.

    The child carries the real program of the parent programme and the real
    digest of a real source member, so the debit owner of the production
    authority accepts it as an authorization and never as an empty document.
    """
    return {"kind": "RESOURCE_CLEANUP_NEXT_LOADED_CHILD/1", "run_id": run_id,
            "stage_id": "R1", "program": authority.COMPLETE_APPROVAL,
            "program_sha256": authority.digest(PACK / authority.COMPLETE_APPROVAL),
            "budget_ledger": str(ledger), "budget": budget,
            "frozen_files": list(frozen_files), "samples": list(samples),
            "issued_at": time.time(), "expires_at": time.time() + 300,
            "execution_bindings_required": False, "fixture": True}


def _fixture_source_binding(authority):
    """One real source member of the candidate as a frozen file."""
    path = "tools/local_program_authority.py"
    return [{"path": path, "sha256": authority.digest(PACK / path)}]


def test_08_7_production_provider_send_debits_the_isolated_ledger_before_the_send(
        tmp_path, monkeypatch, png_bytes):
    """The production send path debits the verified authority before the send.

    The real debit owner of the production authority is used, with an
    isolated fixture ledger and a valid fixture child authorization. The
    cumulative ledger of the parent programme and the real model are never
    touched.
    """
    import httpx
    import sqlite3
    from app.provider import OllamaProvider
    from tools import local_program_authority as real

    ledger = tmp_path / "fixture-ledger.sqlite"
    authority = _fixture_authority(ledger)
    run_id = "review08-provider"
    budget = {"model_calls": 2, "provider_calls": 2}
    child = _fixture_child(authority, ledger, run_id, budget=budget,
                           frozen_files=_fixture_source_binding(authority))
    child_path = tmp_path / "child.json"
    child_path.write_text(json.dumps(child, sort_keys=True))
    authority.reserve(run_id, "R1", budget, 360, full=False)
    authority.bind(run_id, child_path)

    observed = []
    real_client = httpx.AsyncClient

    async def handler(request):
        # The transport reads the fixture ledger while the send is on its way.
        with sqlite3.connect(ledger) as db:
            row = db.execute("SELECT calls FROM children WHERE run=?",
                             (run_id,)).fetchone()
        observed.append(row[0] if row else None)
        content = {"observations": ["observed"], "inferences": [], "unknowns": [],
                   "prompt_zh": "提示词", "prompt": "prompt", "negative": "negative",
                   "tags": []}
        return httpx.Response(200, json={"done": True, "done_reason": "stop",
                                          "message": {"content": json.dumps(content)}})

    monkeypatch.setattr("app.provider.httpx.AsyncClient",
                        lambda **kwargs: real_client(**kwargs,
                                                     transport=httpx.MockTransport(handler)))
    monkeypatch.delenv("LVW_REQUIRE_BUDGET", raising=False)
    monkeypatch.setenv("LVW_AUTHORIZATION_CHILD", str(child_path))
    real_ledger = Path(real.LEDGER)
    before = ((real_ledger.stat().st_size, real_ledger.stat().st_mtime_ns)
              if real_ledger.exists() else None)
    provider = OllamaProvider("http://127.0.0.1:11434/api/chat", "gemma4:26b", 30,
                              ledger_path=tmp_path / "provider.jsonl")
    image = tmp_path / "sample.png"
    image.write_bytes(png_bytes)
    raw, spec = asyncio.run(provider.analyze(image, mode="documentary"))
    assert observed == [1], (
        "08-7 DEFECT: the budget debit of the production provider did not "
        "happen before the model send: " + str(observed))
    assert spec.text_zh == "提示词", spec.text_zh
    assert provider._sent is True
    after = ((real_ledger.stat().st_size, real_ledger.stat().st_mtime_ns)
             if real_ledger.exists() else None)
    assert before == after, (
        "08-7 DEFECT: the cumulative ledger of the parent programme was "
        "touched by the provider send")


def test_08_7_a_refused_budget_debit_never_reaches_the_model(tmp_path, monkeypatch, png_bytes):
    """A refused debit of the real owner never sends the model."""
    import httpx
    from app.provider import OllamaProvider
    from tools import local_program_authority as real

    ledger = tmp_path / "fixture-ledger.sqlite"
    authority = _fixture_authority(ledger)
    run_id = "review08-provider-refused"
    budget = {"model_calls": 1, "provider_calls": 1}
    child = _fixture_child(authority, ledger, run_id, budget=budget,
                           frozen_files=_fixture_source_binding(authority))
    child_path = tmp_path / "child.json"
    child_path.write_text(json.dumps(child, sort_keys=True))
    authority.reserve(run_id, "R1", budget, 360, full=False)
    authority.bind(run_id, child_path)
    # The single debit of this child is consumed before the send.
    real.model_action(child_path)

    observed = []
    real_client = httpx.AsyncClient

    async def handler(request):
        observed.append("send")
        content = {"observations": ["observed"], "inferences": [], "unknowns": [],
                   "prompt_zh": "提示词", "prompt": "prompt", "negative": "negative",
                   "tags": []}
        return httpx.Response(200, json={"done": True, "done_reason": "stop",
                                          "message": {"content": json.dumps(content)}})

    monkeypatch.setattr("app.provider.httpx.AsyncClient",
                        lambda **kwargs: real_client(**kwargs,
                                                     transport=httpx.MockTransport(handler)))
    monkeypatch.delenv("LVW_REQUIRE_BUDGET", raising=False)
    monkeypatch.setenv("LVW_AUTHORIZATION_CHILD", str(child_path))
    provider = OllamaProvider("http://127.0.0.1:11434/api/chat", "gemma4:26b", 30,
                              ledger_path=tmp_path / "provider.jsonl")
    image = tmp_path / "sample.png"
    image.write_bytes(png_bytes)

    async def scenario():
        try:
            await provider.analyze(image, mode="documentary")
        except ValueError as error:
            return error
        return None

    error = asyncio.run(scenario())
    assert error is not None, (
        "08-7 DEFECT: an analysis whose budget debit was refused was sent to "
        "the model")
    assert "WAIT_BUDGET" in str(error), str(error)
    assert observed == [], (
        "08-7 DEFECT: the model was sent although the budget debit of the "
        "production owner was refused")
    assert provider._sent is False


def _run_tool_bindings():
    """The complete set of the tools of one run, as the run selects them.

    The ollama of the run is the fixed executable of the managed runtime and
    the controlled executable of this test module is that configuration.
    """
    ollama = os.environ.get("LVW_OLLAMA_EXE") or \
        "/mnt/c/Users/Administrator/AppData/Local/Programs/Ollama/ollama.exe"
    powershell = (shutil.which("powershell.exe")
                  or "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe")
    paths = {"python": str(Path(sys.executable).resolve()),
             "chromium": str(Path(sys.executable).resolve()),
             "nvidia-smi": shutil.which("nvidia-smi") or "nvidia-smi",
             "ollama": ollama,
             "powershell": powershell,
             "wslpath": shutil.which("wslpath") or "wslpath",
             "git": shutil.which("git") or "git"}
    return {name: {"path": path, "sha256": _digest(path)} for name, path in paths.items()}


def test_08_7_the_production_run_installs_the_monitor_and_aborts_on_a_blocking_observation(
        tmp_path, monkeypatch):
    """The actual run entry installs the monitor, aborts and finishes the teardown.

    Only the external boundaries of the run are substituted: the GPU probe,
    the model provider, the native generation and the browser. The monitor
    wiring, the abort wiring, the cleanup decision and the terminal assembly
    of the run are the production ones, and the reservation is the isolated
    fixture ledger of this test.
    """
    profile, reason = _next_profile()
    assert profile is not None, (
        "08-7 DEFECT: no next cleanup profile entry point; the run cannot be "
        "driven. (" + str(reason) + ")")
    sealer, sealer_reason = _next_sealer()
    assert sealer is not None, (
        "08-7 DEFECT: no next profile sealer entry point; the run cannot be "
        "sealed. (" + str(sealer_reason) + ")")

    # The browser of the run is an external boundary.
    playwright = types.ModuleType("playwright")
    api = types.ModuleType("playwright.async_api")
    api.async_playwright = lambda: None
    playwright.async_api = api
    monkeypatch.setitem(sys.modules, "playwright", playwright)
    monkeypatch.setitem(sys.modules, "playwright.async_api", api)

    # The GPU probe of the run is the production probe with a controlled
    # answer: the admission sample is good, the observation of the monitor is
    # a threshold violation.
    samples = {"calls": 0}

    async def snapshot():
        samples["calls"] += 1
        if samples["calls"] == 1:
            return {"gpu_used_mib": 400, "gpu_free_mib": 24000,
                    "gpu_total_mib": 24400, "available_ram_mib": 8000}
        return {"gpu_used_mib": 23552, "gpu_free_mib": 448,
                "gpu_total_mib": 24000, "available_ram_mib": 8000}

    monkeypatch.setattr("app.resources.snapshot", snapshot)

    class ControlledProvider:
        """The model provider is an external boundary of the run."""

        model = "gemma4:26b"
        _lease = None
        ledger_path = None

        def __init__(self, *args, **kwargs):
            self.calls = []

        async def readiness(self):
            return {"ready": True, "model": self.model, "reason": None, "loaded": True}

        async def listener_state(self):
            return {"state": "absent", "reason": "CONNECTION_REFUSED"}

        async def _inventory(self):
            return []

        def _record(self, *args, **kwargs):
            return None

    # The cancellation of the run flow is observed at the external boundary
    # itself. The boundary records what it observed and re-raises it
    # unchanged, so the assertion below reads an observation and never a
    # guess about a field that may not exist.
    cancellations = []

    class ControlledRuntime:
        """The native generation is an external boundary of the run."""

        def __init__(self, *args, **kwargs):
            self._native = None
            self._cleanup_pending = None
            self._native_history = []
            self.process = None

        async def start(self):
            # The native generation waits for the abort of the run flow. The
            # cancellation that the blocking observation caused is observed
            # here and it is re-raised unchanged.
            try:
                await asyncio.sleep(60)
            except asyncio.CancelledError:
                cancellations.append("CancelledError")
                raise

        def _owned(self):
            return False

        async def close(self):
            return None

        async def status(self):
            return {"ollama": {}}

    monkeypatch.setattr("app.provider.OllamaProvider", ControlledProvider)
    monkeypatch.setattr("app.runtime.OllamaRuntime", ControlledRuntime)

    # The child of the run is sealed by the real sealer against the isolated
    # fixture ledger of this test.
    ledger = tmp_path / "fixture-ledger.sqlite"
    ledger.touch()
    identity = ledger.stat()
    ledger_identity = {"path": str(ledger), "device": identity.st_dev,
                        "inode": identity.st_ino}
    authority = _fixture_authority(ledger)
    tools = _run_tool_bindings()
    git_path = tools["git"]["path"]
    git_dir = sealer.actual_git_dir(PACK, git_path)
    candidate_sha = _git(PACK, "rev-parse", "HEAD").decode().strip()
    out = tmp_path / "run"
    budget = {"model_calls": 2, "provider_calls": 2, "api_starts": 1,
              "ollama_starts": 2, "headless_browser_starts": 1, "full_checkpoints": 0}
    sealer.seal_candidate(PACK, candidate_sha, out=out, authority=authority, budget=budget,
                          run_id="review08-run", tool_bindings=tools, git=git_path,
                          ledger=ledger_identity, git_dir=git_dir, source_root=PACK,
                          extra_child={"port": 18999,
                                       # The kind of this run is bound by the
                                       # sealed child of this controlled run.
                                       "result_kind": "synthetic_cpu_fixture",
                                       "chromium_executable": tools["chromium"]["path"],
                                       "model_tag": "gemma4:26b",
                                       "model_digest": "5571076f3d70050487b26b341705799e0ab29b808164f90d20d4cf84f699d251"})
    child_path = out / "authorization.json"
    child = json.loads(child_path.read_text())
    monkeypatch.setenv("LVW_DATA_ROOT", child["data_root"])
    monkeypatch.setenv("TMPDIR", child["private_root"])
    monkeypatch.setenv("LVW_AUTHORIZATION_CHILD", str(child_path))
    # The run uses the verified authority of the isolated fixture ledger.
    monkeypatch.setattr(profile, "authority", authority)

    exit_code = asyncio.run(profile.run(child_path))
    assert exit_code == 1, (
        "08-7 DEFECT: the production run reported a pass although a blocking "
        "observation aborted the run flow")
    # The run flow was really aborted by the blocking observation: the
    # external boundary of the run observed the cancellation and re-raised it.
    assert cancellations == ["CancelledError"], (
        "08-7 DEFECT: the run flow was not aborted by the blocking "
        "observation. (" + str(cancellations) + ")")
    receipt = json.loads((out / "receipt.json").read_text())
    assert receipt["status"] == "FAIL_OR_BLOCKED", receipt["status"]
    # The production terminal persisted the type of the exception that really
    # ended the run. It is never read from a status and never guessed.
    assert receipt.get("error_type") == "CancelledError", receipt.get("error_type")
    assert any(item.get("step") == "run" and item.get("error") == "CancelledError"
               for item in receipt.get("errors", [])), receipt.get("errors")
    # A run whose provider ledger could not be archived is never a known
    # cleanup. The archive error stays in the receipt and is not hidden.
    assert receipt.get("known_terminal") is False, receipt.get("known_terminal")
    # The teardown kept the monitoring and finished it.
    assert receipt["drain"]["state"] == "DRAINED", receipt["drain"]
    assert receipt["observations"], (
        "08-7 DEFECT: the production run archived no observation of its "
        "monitor")
    assert any(item.get("reason") == "RESOURCE_THRESHOLD_VIOLATION"
               for item in receipt["blocking"]), receipt["blocking"]
    # The reservation of the interrupted run is kept whole.
    assert "settle" not in authority.actions, authority.actions
    assert "retain" in authority.actions, authority.actions


def test_08_7_production_create_claim_failure_retains_the_reservation(tmp_path):
    """A claim that cannot be written keeps the whole reservation."""
    profile, reason = _next_profile()
    assert profile is not None, (
        "08-7 DEFECT: no next cleanup profile entry point. The production "
        "claim of the run cannot be proven. (" + str(reason) + ")")
    create_claim = getattr(profile, "create_claim", None)
    assert create_claim is not None, (
        "08-7 DEFECT: the next profile has no claim entry point.")
    parameters = inspect.signature(create_claim).parameters
    assert "reservation" in parameters, (
        "08-7 DEFECT: the production claim does not take the reservation of "
        "the run; a failed claim settles or keeps the wrong reservation")
    out = tmp_path / "run"
    out.mkdir()
    reservation = RecordingReservation()
    written = {}

    class Writer:
        def write(self, name, value):
            written[name] = value
            return name

    def failing_write(descriptor, body):
        raise OSError("CLAIM_WRITE_FAILED")

    accepted = profile.create_claim({"run_id": "review08-run"}, out, reservation,
                                    writer=Writer(), write_claim=failing_write)
    assert accepted is False, (
        "08-7 DEFECT: a claim that could not be written is reported as "
        "accepted")
    assert reservation.settled is False and reservation.retained is True, (
        "08-7 DEFECT: a failed claim did not keep the whole reservation")
    assert (out / "run.claim").exists(), (
        "08-7 DEFECT: the claim of the run was not created before the failure")
    assert "receipt.json" in written, (
        "08-7 DEFECT: the failed claim wrote no terminal receipt")


# --------------------------------------------------------------------------
# 09 · the concentrated correction 05 of the same packet
# --------------------------------------------------------------------------
#
# The five findings of the isolated review 09 are the source of this group.
# Every node drives a real production owner or a real production entry point
# and every negative is an explicit business failure:
#
# * 09-1 the identity of the original process is one exact positive integer
#   in every frame and in the disk proof, and the cancellation of the
#   retained reader and the cancellation of the caller are two different
#   facts;
# * 09-2 the prepared evidence is assembled after the drain and binds the
#   drained series, the explicit end state of the runtime and of the provider
#   and the proven private root of every prepared generation;
# * 09-3 the tool of the root ACK is the tool that really runs and the
#   cumulative ledger is the very regular file of the authority with the very
#   structure of the authority;
# * 09-4 the actual scan fails closed: an unreadable selected subtree is a
#   refusal and the working root is never an alias;
# * 09-5 one production run drives the success chain and the terminal
#   faults of the run itself.

FIXED_OLLAMA_EXECUTABLE = ("/mnt/c/Users/Administrator/AppData/Local/Programs/"
                           "Ollama/ollama.exe")


@pytest.fixture(autouse=True)
def _controlled_runtime_executable():
    """The fixed executable of the managed runtime of this test module.

    The configuration of the product is the only source of that path. The
    controlled executable of this module is the real fixed executable, so the
    rule of the tool selection is the very same rule on every host.
    """
    previous = os.environ.get("LVW_OLLAMA_EXE")
    if previous is None and Path(FIXED_OLLAMA_EXECUTABLE).is_file():
        os.environ["LVW_OLLAMA_EXE"] = FIXED_OLLAMA_EXECUTABLE
    try:
        yield os.environ.get("LVW_OLLAMA_EXE")
    finally:
        if previous is None:
            os.environ.pop("LVW_OLLAMA_EXE", None)
        else:
            os.environ["LVW_OLLAMA_EXE"] = previous


def _refused(callable_, *args, **kwargs):
    """Run one production owner and report whether it refused.

    A refusal is an explicit business answer of the owner. A missing owner
    is never counted as a refusal.
    """
    try:
        callable_(*args, **kwargs)
    except ValueError as error:
        return True, str(error)
    except Exception as error:  # noqa: BLE001 - the owner refused in its own way
        return True, type(error).__name__ + ":" + str(error)
    return False, ""


# --------------------------------------------------------------------------
# 09-1 · the exact typed identity and the cancellation custody
# --------------------------------------------------------------------------

def test_09_1_a_float_identity_in_the_listener_frame_denies_the_admission(
        tmp_path, monkeypatch):
    """A listener frame with a float identity denies the admission.

    The very same number of another type is another identity. The frame is
    not a fact and the generation is never admitted with it.
    """
    owner, reason = _protocol_owner()
    assert owner is not None, (
        "09-1 DEFECT: the native platform adapter has no pipe protocol state; "
        "the identity of the original process cannot be bound to the frames. ("
        + str(reason) + ")")
    state_class, encode_frame = owner
    runtime, provider, generations = _runtime(tmp_path, monkeypatch,
                                              peer_mode="job_then_die")

    async def scenario():
        await runtime._spawn()
        await asyncio.sleep(0.3)
        generation = generations[0]
        state = generation["pipe_state"]
        state.feed_line(encode_frame("LISTENING", generation["nonce"],
                                     pid=4321.0, birth_ticks=99.0))
        return runtime.native_admission(), state

    verdict, state = _run_with_custody(runtime, scenario())
    assert state.errors, (
        "09-1 DEFECT: a listener frame with a float identity was accepted; "
        "the same value of another type is another identity")
    assert verdict.get("admitted") is False, verdict
    assert "IDENTITY" in str(verdict.get("reason")), verdict


def test_09_1_a_boolean_identity_is_never_an_identity():
    """A boolean is never the identity of the original process."""
    owner, reason = _protocol_owner()
    assert owner is not None, (
        "09-1 DEFECT: the native platform adapter has no pipe protocol state. ("
        + str(reason) + ")")
    state_class, encode_frame = owner
    state = state_class("n")
    state.feed_line(encode_frame("ROOT_READY", "n"))
    state.feed_line(encode_frame("JOB_STARTED", "n", pid=1, birth_ticks=1))
    # true compares equal to one, but it is not the identity of the process.
    state.feed_line(encode_frame("LISTENING", "n", pid=True, birth_ticks=True))
    assert state.errors, (
        "09-1 DEFECT: a listener frame with a boolean identity was accepted; "
        "true compares equal to one but it is not an identity")
    assert "LISTENING" not in state.records, state.records


def test_09_1_a_float_identity_in_the_terminal_frame_keeps_the_custody():
    """A terminal frame with a float identity is never a proof."""
    owner, reason = _protocol_owner()
    assert owner is not None, (
        "09-1 DEFECT: the native platform adapter has no pipe protocol state. ("
        + str(reason) + ")")
    state_class, encode_frame = owner
    state = state_class("n")
    state.feed_line(encode_frame("ROOT_READY", "n"))
    state.feed_line(encode_frame("JOB_STARTED", "n", pid=4321, birth_ticks=99))
    state.feed_line(encode_frame("LISTENING", "n", pid=4321, birth_ticks=99))
    state.feed_line(encode_frame("JOB_EXITED", "n", job_empty=True,
                                 pid=4321.0, birth_ticks=99.0))
    assert state.errors, (
        "09-1 DEFECT: a terminal frame with a float identity was accepted; the "
        "Job-empty proof may never rest on a value of another type")
    assert state.terminal() is None, state.terminal()
    assert state.ok() is False, state.errors


def test_09_1_a_float_identity_in_the_disk_proof_is_refused(tmp_path):
    """The disk owner record with a float identity is never a proof."""
    from app.native_runtime import ProtocolState, proof
    root = tmp_path / "generation"
    root.mkdir(mode=0o700)
    owner = root / "generation.owner.json"
    owner.write_text(json.dumps({"nonce": "n", "state": "exited", "pid": 4321.0,
                                 "birth_ticks": 99, "listener_owned": False,
                                 "job_owned": True, "job_empty": True}))
    state = ProtocolState("n")
    state.feed_line(b'LVWPROTO1 {"nonce":"n","stage":"ROOT_READY"}\n')
    state.feed_line(b'LVWPROTO1 {"nonce":"n","stage":"JOB_STARTED","pid":4321,'
                     b'"birth_ticks":99}\n')
    value = {"pipe_state": state, "owner": owner, "nonce": "n", "job_required": True}
    assert proof(value) == {}, (
        "09-1 DEFECT: the disk owner proof with a float identity was accepted; "
        "the disk record may never rest on a value of another type")


def test_09_1_a_cancelled_reader_is_recorded_as_unknown(tmp_path):
    """A cancelled retained reader is an unknown drain and keeps the custody."""
    runtime = OllamaRuntime(Provider(), None, tmp_path)

    async def scenario():
        async def reader():
            await asyncio.sleep(30)

        task = asyncio.create_task(reader())
        await asyncio.sleep(0)
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        native = {"protocol_task": task}
        try:
            drain = await runtime._drain_protocol(native)
        except asyncio.CancelledError:
            drain = "CANCELLED_PROPAGATED"
        return drain, native

    drain, native = asyncio.run(scenario())
    assert drain == "UNKNOWN", (
        "09-1 DEFECT: a cancelled retained reader was read as a drained reader "
        "or escaped as the cancellation of the caller: " + str(drain))
    assert native.get("drain") == "UNKNOWN", native


def test_09_1_a_cancelled_caller_is_not_swallowed(tmp_path):
    """The cancellation of the caller is never swallowed and never a drain."""
    runtime = OllamaRuntime(Provider(), None, tmp_path)

    async def scenario():
        async def reader():
            await asyncio.sleep(30)

        task = asyncio.create_task(reader())
        native = {"protocol_task": task}

        async def caller():
            await runtime._drain_protocol(native)

        waiter = asyncio.create_task(caller())
        await asyncio.sleep(0.05)
        waiter.cancel()
        try:
            await waiter
        except asyncio.CancelledError:
            return "CANCELLED_PROPAGATED", native
        return "NOT_CANCELLED", native

    outcome, native = asyncio.run(scenario())
    assert outcome == "CANCELLED_PROPAGATED", (
        "09-1 DEFECT: the cancellation of the caller was swallowed by the drain "
        "of the retained reader")
    assert native.get("drain") == "UNKNOWN", (
        "09-1 DEFECT: the unknown drain of the retained reader was not recorded "
        "before the cancellation of the caller propagated")


# --------------------------------------------------------------------------
# 09-2 · the drained evidence and the explicit end state
# --------------------------------------------------------------------------

def test_09_2_the_prepared_evidence_binds_the_drained_series_and_its_peak(tmp_path):
    """The prepared evidence carries the series of the drained monitor.

    The observation that was still in flight when the stop arrived is a
    result of the run. The receipt may not keep the series that was copied
    before the drain.
    """
    profile, reason = _next_profile()
    assert profile is not None, (
        "09-2 DEFECT: no next cleanup profile entry point; the terminal "
        "assembly of the run cannot be proven. (" + str(reason) + ")")
    monitor_module = _monitor_owner()
    written = {}

    class Writer:
        def write(self, name, value):
            written[name] = value
            return name

    # The private root of the fixture is a real private directory and
    # the real audit of the profile reads its facts. The node never
    # hands a hand written set of truths to the terminal.
    root_identity = _fixture_root_identity(tmp_path, profile)

    async def scenario():
        entered = threading.Event()

        async def snapshot():
            # The observation that is still in flight when the stop arrives
            # is the highest reading of the run and it is a healthy one. The
            # observation is really dispatched before the terminal begins:
            # a stop that arrives before the first observation would prove
            # nothing about the series of the run.
            entered.set()
            await asyncio.sleep(0.2)
            return {"gpu_used_mib": 20000, "gpu_free_mib": 4400,
                    "gpu_total_mib": 24400, "available_ram_mib": 8000}

        monitor = monitor_module.ResourceMonitor(snapshot, interval=0.05,
                                                 drain_deadline=5.0)
        await monitor.start()
        while not entered.is_set():
            await asyncio.sleep(0.01)
        reservation = RecordingReservation()
        terminal = profile.ProfileTerminal(monitor, reservation, Writer())
        evidence = profile.assemble_prepared_evidence(
            final_listener={"state": "absent"},
            provider_ledger={"path": "provider-ledger.jsonl", "sha256": "b" * 64},
            generation_audit=[{"nonce": "a" * 32,
                              "root_identity": root_identity,
                              "prior_identity": root_identity}],
            monitor_series=[{"gpu_used_mib": 1000}],
            provider_series=[{"gpu_used_mib": 1100}],
            baseline={"gpu_used_mib": 900})
        return await terminal.finalize(status="PASS_REAL_LOADED_RESTART_IMAGE",
                                       actual_calls=2, evidence=evidence)

    result = asyncio.run(scenario())
    prepared = written.get("receipt.prepared.json")
    assert prepared is not None, (
        "09-2 DEFECT: the production terminal assembly wrote no prepared "
        "evidence")
    peak = ((prepared.get("peaks") or {}).get("monitor") or {}).get("gpu_used_mib")
    assert peak == 20000, (
        "09-2 DEFECT: the prepared evidence kept the peak of the series that "
        "was copied before the drain; the drained observation is the peak of "
        "the run: " + str(prepared.get("peaks")))
    samples = ((prepared.get("monitor_series") or {}).get("samples") or [])
    assert samples and samples[0].get("gpu_used_mib") == 20000, samples


def test_09_2_the_production_run_assembles_the_evidence_after_the_drain():
    """The run hands the raw facts to the terminal, never an old receipt."""
    profile, reason = _next_profile()
    assert profile is not None, (
        "09-2 DEFECT: no next cleanup profile entry point; the terminal "
        "assembly of the run cannot be proven. (" + str(reason) + ")")
    assert "assemble_prepared_evidence" not in profile.run.__code__.co_names, (
        "09-2 DEFECT: the production run assembles the prepared evidence "
        "before the monitor is stopped and drained, so the receipt keeps an "
        "older observation series")
    parameters = inspect.signature(profile.ProfileTerminal.finalize).parameters
    assert "evidence_facts" in parameters, (
        "09-2 DEFECT: the production terminal assembly never receives the raw "
        "facts of the run; it can only receive an already assembled receipt")


def test_09_2_the_prepared_evidence_carries_the_explicit_terminal_facts(tmp_path):
    """The prepared evidence carries the end state of the runtime and the lease."""
    profile, reason = _next_profile()
    assert profile is not None, (
        "09-2 DEFECT: no next cleanup profile entry point; the terminal "
        "assembly of the run cannot be proven. (" + str(reason) + ")")
    monitor_module = _monitor_owner()
    written = {}

    class Writer:
        def write(self, name, value):
            written[name] = value
            return name

    # The private root of the fixture is a real private directory and
    # the real audit of the profile reads its facts. The node never
    # hands a hand written set of truths to the terminal.
    root_identity = _fixture_root_identity(tmp_path, profile)

    async def scenario():
        async def snapshot():
            return dict(HEALTHY_SAMPLE)

        monitor = monitor_module.ResourceMonitor(snapshot, interval=0.05,
                                                 drain_deadline=2.0)
        await monitor.start()
        reservation = RecordingReservation()
        terminal = profile.ProfileTerminal(monitor, reservation, Writer())
        runtime = types.SimpleNamespace(_owned=lambda: False, _native=None,
                                        _cleanup_pending=None,
                                        process=types.SimpleNamespace(pid=4321,
                                                                     returncode=0))
        provider = types.SimpleNamespace(_lease=None)
        evidence = profile.assemble_prepared_evidence(
            final_listener={"state": "absent"},
            provider_ledger={"path": "provider-ledger.jsonl", "sha256": "b" * 64},
            generation_audit=[{"nonce": "a" * 32,
                              "root_identity": root_identity,
                              "prior_identity": root_identity}],
            monitor_series=[{"gpu_used_mib": 1000}],
            provider_series=[{"gpu_used_mib": 1100}],
            baseline={"gpu_used_mib": 900})
        return await terminal.finalize(status="PASS_REAL_LOADED_RESTART_IMAGE",
                                       actual_calls=2, evidence=evidence,
                                       runtime=runtime, provider=provider)

    asyncio.run(scenario())
    prepared = written.get("receipt.prepared.json")
    assert prepared is not None, (
        "09-2 DEFECT: the production terminal assembly wrote no prepared "
        "evidence")
    facts = prepared.get("terminal_facts")
    assert isinstance(facts, dict) and facts, (
        "09-2 DEFECT: the prepared evidence carries no explicit end state of "
        "the runtime and of the provider; a word like closed is never a fact")
    assert facts.get("runtime_native_cleared") is True, facts
    assert facts.get("runtime_cleanup_pending_cleared") is True, facts
    assert facts.get("provider_lease") is None, facts
    process = facts.get("runtime_process")
    assert isinstance(process, dict) and process.get("returncode") == 0, facts
    assert process.get("pid") == 4321, facts


# --------------------------------------------------------------------------
# 09-3 · the tool of the run and the ledger of the authority
# --------------------------------------------------------------------------

def test_09_3_the_sealer_refuses_an_ollama_binding_that_is_not_the_runtime_executable(
        tmp_path):
    """The ollama of the root ACK is the executable of the managed runtime."""
    sealer, verify = _seal_owners()
    ack = _seal_ack(tmp_path)
    git_path = ack["tool_bindings"]["git"]["path"]
    ack["git_dir"] = sealer.actual_git_dir(Path(ack["source_root"]), git_path)
    other = tmp_path / "other-ollama.exe"
    other.write_bytes(b"not the executable of the managed runtime")
    ack["tool_bindings"]["ollama"] = {"path": str(other), "sha256": _digest(other)}
    refused, message = _refused(_verify_ack, sealer, verify, ack, tmp_path)
    assert refused and "TOOL" in message, (
        "09-3 DEFECT: the sealer accepted a root ACK that binds another "
        "Ollama executable; the file with the bound digest is not the "
        "executable of the managed runtime. (" + str(message) + ")")


def test_09_3_the_sealer_refuses_a_ledger_with_an_incompatible_schema(tmp_path):
    """The cumulative ledger has the very structure of the authority."""
    import sqlite3
    sealer, verify = _seal_owners()
    ledger = tmp_path / "incompatible-ledger.sqlite"
    with sqlite3.connect(ledger) as db:
        db.execute("CREATE TABLE children (run TEXT PRIMARY KEY, calls INTEGER)")
    identity = ledger.stat()
    ack = _seal_ack(tmp_path)
    git_path = ack["tool_bindings"]["git"]["path"]
    ack["git_dir"] = sealer.actual_git_dir(Path(ack["source_root"]), git_path)
    ack["ledger"] = {"path": str(ledger), "device": identity.st_dev,
                     "inode": identity.st_ino}
    refused, message = _refused(_verify_ack, sealer, verify, ack, tmp_path)
    assert refused, (
        "09-3 DEFECT: the sealer accepted a cumulative ledger whose children "
        "table has an incompatible structure; a table with the very same "
        "name is not the ledger of the authority. (" + str(message) + ")")


def test_09_3_the_sealer_refuses_a_ledger_that_is_an_alias(tmp_path):
    """The cumulative ledger is never an alias of another file."""
    sealer, verify = _seal_owners()
    ledger = _seal_ledger(tmp_path)
    alias = tmp_path / "ledger-alias.sqlite"
    alias.symlink_to(ledger)
    identity = alias.lstat()
    ack = _seal_ack(tmp_path)
    git_path = ack["tool_bindings"]["git"]["path"]
    ack["git_dir"] = sealer.actual_git_dir(Path(ack["source_root"]), git_path)
    ack["ledger"] = {"path": str(alias), "device": identity.st_dev,
                     "inode": identity.st_ino}
    refused, message = _refused(_verify_ack, sealer, verify, ack, tmp_path)
    assert refused, (
        "09-3 DEFECT: the sealer accepted a cumulative ledger that is an "
        "alias; the bound inode is the inode of the link and the database "
        "reads the resolved target. (" + str(message) + ")")


def test_09_3_the_profile_uses_the_one_rule_of_the_tools_and_of_the_ledger():
    """The profile verifies the tools and the ledger with the rule of the sealer."""
    profile, reason = _next_profile()
    assert profile is not None, (
        "09-3 DEFECT: no next cleanup profile entry point; the admission of "
        "the run cannot be proven. (" + str(reason) + ")")
    names = profile.validate.__code__.co_names
    assert "verify_tool_selection" in names, (
        "09-3 DEFECT: the production profile does not verify the selected "
        "tools with the one rule of the sealer")
    assert "verify_ledger" in names, (
        "09-3 DEFECT: the production profile does not verify the cumulative "
        "ledger with the one rule of the sealer")


# --------------------------------------------------------------------------
# 09-4 · the actual scan fails closed
# --------------------------------------------------------------------------

def test_09_4_an_unreadable_selected_subtree_is_never_skipped(tmp_path, monkeypatch):
    """A selected subtree that cannot be enumerated is a refusal."""
    membership = _membership_owner()
    root, sha = _candidate_repo(tmp_path)
    manifest = membership.manifest_from_tree(root, sha, PREFIX, extras=EXTRAS)
    blocked = root / PREFIX / "lvw/backend/app/blocked"
    blocked.mkdir()
    (blocked / "extra.py").write_bytes(b"# hidden\n")
    real_scandir = os.scandir

    def guarded(path, *args, **kwargs):
        if str(path).endswith("blocked"):
            raise PermissionError(13, "Permission denied", str(path))
        return real_scandir(path, *args, **kwargs)

    monkeypatch.setattr(os, "scandir", guarded)
    refused, message = _refused(
        membership.verify_candidate_membership, root, sha, PREFIX, manifest,
        extras=EXTRAS, working_root=root / "pack")
    assert refused, (
        "09-4 DEFECT: an unreadable selected subtree was skipped; the extra "
        "code of that subtree disappeared from the actual scan. ("
        + str(message) + ")")


def test_09_4_a_symlinked_working_root_is_refused(tmp_path):
    """The working root of the comparison is never an alias."""
    membership = _membership_owner()
    root, sha = _candidate_repo(tmp_path)
    manifest = membership.manifest_from_tree(root, sha, PREFIX, extras=EXTRAS)
    alias = tmp_path / "pack-alias"
    alias.symlink_to(root / "pack")
    refused, message = _refused(
        membership.verify_candidate_membership, root, sha, PREFIX, manifest,
        extras=EXTRAS, working_root=alias)
    assert refused, (
        "09-4 DEFECT: the verifier accepted a working root that is an alias "
        "of the real package directory. (" + str(message) + ")")


def test_09_4_a_symlinked_ancestor_of_the_working_root_is_refused(tmp_path):
    """No ancestor of the working root may be an alias."""
    membership = _membership_owner()
    root, sha = _candidate_repo(tmp_path)
    manifest = membership.manifest_from_tree(root, sha, PREFIX, extras=EXTRAS)
    alias = tmp_path / "alias-holder"
    alias.symlink_to(root)
    refused, message = _refused(
        membership.verify_candidate_membership, root, sha, PREFIX, manifest,
        extras=EXTRAS, working_root=alias / "pack")
    assert refused, (
        "09-4 DEFECT: the verifier accepted a working root whose ancestor is "
        "an alias of another location. (" + str(message) + ")")


# --------------------------------------------------------------------------
# 09-5 · one production run drives the success chain and the terminal faults
# --------------------------------------------------------------------------

CONTROLLED_MODEL = "gemma4:26b"
CONTROLLED_DIGEST = "5571076f3d70050487b26b341705799e0ab29b808164f90d20d4cf84f699d251"


class _ControlledResponse:
    """One response of the controlled public API.

    The page of the run is a browser boundary and the run reads the response
    of the browser: its status, its url and its body. The stand-in exposes
    exactly those attributes of the browser response, so the run reads the
    very same facts it would read from the real browser.
    """

    def __init__(self, url, status_code, payload):
        self.url = url
        self.status_code = status_code
        self._payload = payload

    @property
    def status(self):
        """The status of the browser response."""
        return self.status_code

    @property
    def ok(self):
        return 200 <= self.status_code < 300

    async def json(self):
        return self._payload


class _ControlledPending:
    """The pending response of one controlled action."""

    def __init__(self, page):
        self.page = page

    async def __aenter__(self):
        return self

    async def __aexit__(self, *arguments):
        return False

    @property
    def value(self):
        async def _value():
            return self.page.response
        return _value()


class _ControlledDownload:
    """The pending download of one controlled action."""

    def __init__(self, page):
        self.page = page

    async def __aenter__(self):
        return self

    async def __aexit__(self, *arguments):
        return False

    @property
    def value(self):
        async def _value():
            return self.page.download
        return _value()


class _ControlledDownloadFile:
    """The downloaded file of the controlled export."""

    def __init__(self, path):
        self._path = path

    async def path(self):
        return self._path


class _ControlledPage:
    """The page of the controlled run.

    The page is an external boundary of the run. It drives the very same
    public endpoints of the very same application. It proves the control
    flow of the run and it never claims to be a real browser.
    """

    def __init__(self, driver):
        self.driver = driver
        self.draft = ""
        self.upload = None
        self.run_value = None
        self.response = None
        self.download = None

    # -- the events of the page -----------------------------------------------
    def on(self, event, callback):
        return None

    async def goto(self, url, wait_until=None):
        await self.driver.call("GET", "/")
        return None

    def locator(self, selector):
        return _ControlledLocator(self, selector)

    def get_by_test_id(self, name):
        return _ControlledLocator(self, name)

    def get_by_role(self, role, name=None, exact=False):
        return _ControlledLocator(self, name)

    async def screenshot(self, full_page=False):
        return b"controlled-screenshot"

    async def evaluate(self, expression):
        return True

    async def set_viewport_size(self, size):
        return None

    def expect_response(self, predicate, timeout=None):
        return _ControlledPending(self)

    def expect_download(self):
        return _ControlledDownload(self)

    # -- the actions of the page ----------------------------------------------
    async def fill(self, selector, value):
        self.draft = value

    async def input_value(self, selector):
        return self.draft

    async def click(self, name):
        await self.driver.action(name, self)

    async def set_input_files(self, path):
        self.upload = path

    async def wait_for(self):
        return None

    async def is_enabled(self):
        return True


class _ControlledLocator:
    """One element of the controlled page."""

    def __init__(self, page, name):
        self.page = page
        self.name = name

    async def click(self):
        await self.page.click(self.name)

    async def fill(self, value):
        await self.page.fill(self.name, value)

    async def input_value(self):
        return await self.page.input_value(self.name)

    async def set_input_files(self, path):
        await self.page.set_input_files(path)

    async def wait_for(self):
        return None

    async def is_enabled(self):
        return True


class _ControlledServer:
    """The public service of the controlled run. It never opens a socket."""

    def __init__(self, driver, config):
        self.driver = driver
        self.config = config
        self.app = config.app
        self.started = True
        self.should_exit = False
        # The application of the run is the one the controlled page drives.
        driver.app = config.app

    async def serve(self, sockets=None):
        while not self.should_exit:
            await asyncio.sleep(0.02)


class _ControlledSocket:
    """The socket of the controlled run. It never binds and never listens."""

    def bind(self, address):
        return None

    def close(self):
        return None


class _ControlledRun:
    """The controlled driver of the production run of the next profile.

    Only the external boundaries are replaced: the browser, the service
    socket and the model transport. The monitor wiring, the runtime, the
    provider, the terminal assembly, the archive of the provider ledger and
    the settlement of the reservation stay the production ones.
    """

    def __init__(self, tmp_path, monkeypatch, *, fault=None):
        self.tmp_path = tmp_path
        self.monkeypatch = monkeypatch
        self.fault = fault
        self.page = _ControlledPage(self)
        self.generations = []
        self.observed_debits = []
        self.model_loaded = False
        self.loaded_generation = 0
        self.snapshot_calls = 0
        # The flag of the completed cleanup and the hook of the cleanup are
        # two different things. The flag never shadows the async hook.
        self.cleanup_done = False
        self.after_analysis = False
        # The number of the listener probes of the run. It is an observation
        # of the driver and it never decides an injection.
        self.listener_calls = 0
        # The process of the generation that was alive when the transport
        # asked for it. It is the fact of the exit of that generation after
        # the runtime cleared its own reference to it.
        self.last_process = None
        # The custody of every generation that the fixture captured.
        self.custody = []
        # The identity of the descriptor of the claim of the run.
        self.claim_identity = None
        # The order of the facts of the claim that could not be closed: the
        # failure of the injected close, the fallback of the owner and the
        # immediate observation of the descriptor.
        self.claim_close_events = []
        # The output of the production of a run whose claim could not be
        # closed. The report of a terminal receipt that could not be
        # written is a fact of the production and it is observed here
        # instead of being printed into the report of the test.
        self.terminal_output = ""
        self.base = "http://127.0.0.1:18999"

    # -- the service of the run ------------------------------------------------
    async def call(self, method, path, **kwargs):
        import httpx
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app),
                                     base_url=self.base) as client:
            return await client.request(method, path, **kwargs)

    # -- the model transport ---------------------------------------------------
    def terminal_proof(self, native):
        """The terminal proof of one generation, read from its own owner file.

        The proof carries the nonce and the identity of the original process
        of that very generation. It is the fact that the runtime itself
        reconciles and it is never the state of the reader of the pipe.
        """
        owner = native.get("owner")
        if owner is None:
            return None
        try:
            return json.loads(Path(owner).read_text())
        except (OSError, ValueError):
            return None

    def service_alive(self) -> bool:
        """The liveness of the original service is the liveness of its process.

        The reader of the retained pipe may still wait for the end of the
        pipe after the original process has exited. The transport of the
        controlled run therefore answers the real liveness of the process and
        never the state of the reader alone: a process that exited is a
        service that is gone, even when its reader has not consumed the end
        of the pipe yet.

        The runtime clears its own process when a generation is cleaned up.
        The exit of the original wrapper is then read from the very process
        that the transport saw while it was alive, or from the terminal
        proof that matches the nonce and the identity of that generation.
        A generation that is still starting has neither and it is alive.

        Before the first generation of the run there is no service at all,
        exactly like on the real host: the runtime starts it. The service
        dies with its own wrapper and a later generation is a new service.
        """
        runtime = getattr(getattr(self, "app", None), "state", None)
        runtime = getattr(runtime, "runtime", None)
        process = getattr(runtime, "process", None)
        if process is not None:
            # The real process of the generation that is alive now.
            self.last_process = process
            return process.returncode is None
        last = getattr(self, "last_process", None)
        if last is not None:
            # The runtime cleared its process: the generation was cleaned up
            # and the original wrapper is the fact of the exit.
            return last.returncode is None
        if not self.generations:
            return False
        native = self.generations[-1]
        proof = self.terminal_proof(native)
        if (isinstance(proof, dict) and proof.get("state") == "exited"
                and proof.get("nonce") == native.get("nonce")):
            # The terminal proof matches the identity of that generation: the
            # generation is gone even when its reader has not consumed the
            # end of the pipe yet.
            return False
        # A generation that is still starting has no process and no terminal
        # proof yet and it is alive while its reader waits for the first
        # frame.
        return True

    def debit_count(self):
        import sqlite3
        try:
            with sqlite3.connect(self.ledger) as db:
                row = db.execute("SELECT calls FROM children WHERE run=?",
                                 (self.run_id,)).fetchone()
            return row[0] if row else None
        except Exception:  # noqa: BLE001 - an unreadable fixture ledger is no fact
            return None

    def ollama_handler(self, request):
        import httpx
        path = request.url.path
        if path == "/api/tags":
            if not self.service_alive():
                raise httpx.ConnectError("the original service is gone")
            return httpx.Response(200, json={"models": [
                {"name": CONTROLLED_MODEL, "model": CONTROLLED_MODEL,
                 "digest": CONTROLLED_DIGEST}]})
        if path == "/api/ps":
            if not self.service_alive():
                raise httpx.ConnectError("the original service is gone")
            models = []
            if self.model_loaded and self.loaded_generation == len(self.generations):
                models = [{"name": CONTROLLED_MODEL, "model": CONTROLLED_MODEL,
                           "digest": CONTROLLED_DIGEST, "size_vram": 1024}]
            return httpx.Response(200, json={"models": models})
        if path == "/api/generate":
            try:
                body = json.loads(request.content.decode() or "{}")
            except ValueError:
                body = {}
            if body.get("keep_alive") == 0:
                self.model_loaded = False
            else:
                self.model_loaded = True
                self.loaded_generation = len(self.generations)
            return httpx.Response(200, json={"done": True, "done_reason": "stop",
                                              "response": ""})
        if path == "/api/chat":
            # The transport observes the isolated fixture ledger while the
            # send is on its way. The debit of the send must already be there.
            self.observed_debits.append(self.debit_count())
            content = {"observations": ["observed"], "inferences": [],
                       "unknowns": [], "prompt_zh": "提示词", "prompt": "prompt",
                       "negative": "negative", "tags": []}
            return httpx.Response(200, json={"done": True, "done_reason": "stop",
                                              "message": {"content": json.dumps(content)}})
        raise httpx.ConnectError("unexpected endpoint: " + path)

    # -- the actions of the page ----------------------------------------------
    async def action(self, name, page):
        if name == "resource-cleanup":
            response = await self.call("POST", "/api/v1/runtime/resources/cleanup",
                                       headers={"X-LVW-Control": "local-ui"})
            page.response = _ControlledResponse(
                self.base + "/api/v1/runtime/resources/cleanup",
                response.status_code, response.json())
            await self.after_cleanup()
            return
        if name == "runtime-start":
            response = await self.call("POST", "/api/v1/runtime/ollama/start",
                                       headers={"X-LVW-Control": "local-ui"})
            page.response = _ControlledResponse(
                self.base + "/api/v1/runtime/ollama/start",
                response.status_code, response.json())
            return
        if name == "analyze":
            await self.analyze(page)
            return
        if name == "采纳到人工稿":
            value = page.run_value or {}
            page.draft = ((value.get("parsed_spec") or {}).get("text_zh") or "")
            return
        if name == "导出 JSON":
            page.download = self.export(page)
            return
        raise AssertionError("UNCONTROLLED_ACTION:" + str(name))

    async def analyze(self, page):
        source = Path(page.upload)
        files = {"file": (source.name, source.read_bytes(), "image/png")}
        response = await self.call("POST", "/api/v1/media", files=files,
                                   headers={"Idempotency-Key": "controlled-media-01"})
        media = response.json()["data"]
        body = {"media_ref_id": media["id"], "shot_id": None, "mode": "documentary",
                "config_profile": "standard"}
        response = await self.call("POST", "/api/v1/jobs/analyze", json=body,
                                   headers={"Idempotency-Key": "controlled-job-01"})
        job = response.json()["data"]
        terminal = {"status": "unknown"}
        for _ in range(400):
            response = await self.call("GET", "/api/v1/jobs/" + job["id"])
            terminal = response.json()["data"]
            if terminal.get("status") in {"succeeded", "failed", "cancelled",
                                          "partial", "interrupted"}:
                break
            await asyncio.sleep(0.02)
        result_ref = terminal.get("result_ref")
        if not result_ref:
            raise AssertionError("CONTROLLED_ANALYSIS_WITHOUT_A_RESULT")
        response = await self.call("GET", "/api/v1/model-runs/" + result_ref)
        page.run_value = response.json()["data"]
        page.response = _ControlledResponse(
            self.base + "/api/v1/model-runs/" + result_ref,
            response.status_code, response.json())
        # The analysis of the run is complete.
        self.after_analysis = True
        if self.fault == "lease_residue":
            # The lease of the run is still published after the analysis. The
            # body of the run is healthy and only the final fact of the run
            # carries the residue.
            provider = self.app.state.analysis.provider
            provider._lease = ("review09-run-job", dict(HEALTHY_SAMPLE))
        if self.fault == "pending_residue":
            # A pending cleanup of the runtime is still held after the
            # analysis. The body of the run is healthy and only the final
            # fact of the run carries the residue.
            runtime = self.app.state.runtime
            runtime._cleanup_pending = {"native": None, "identity": None,
                                        "lease": None, "lease_generation": None,
                                        "gpu_max_mib": 0}

    def export(self, page):
        value = page.run_value or {}
        payload = {"source": {"model_run_id": value.get("id")},
                   "outputs": {"natural_zh": ((value.get("parsed_spec") or {})
                                              .get("text_zh") or "")}}
        path = self.tmp_path / ("controlled-export-" + str(value.get("id")) + ".json")
        path.write_text(json.dumps(payload))
        return _ControlledDownloadFile(str(path))

    async def after_cleanup(self):
        """The fault of the controlled run that happens after the cleanup."""
        self.cleanup_done = True
        if self.fault != "root":
            return
        for native in self.generations:
            owner = native.get("owner")
            if owner is None:
                continue
            root = Path(owner).parent
            moved = root.with_name(root.name + "-moved")
            try:
                root.rename(moved)
                root.symlink_to(moved, target_is_directory=True)
            except OSError:
                pass
            return


def _drive_production_run(tmp_path, monkeypatch, *, fault=None):
    """Drive the production run of the next profile in the controlled world.

    The run entry, the monitor wiring, the runtime, the provider, the
    terminal assembly, the archive of the provider ledger and the settlement
    of the reservation are the production ones. Only the browser, the service
    socket and the model transport are replaced.
    """
    import contextlib
    import functools
    import io
    import httpx
    import uvicorn
    from app.provider import OllamaProvider

    profile, reason = _next_profile()
    assert profile is not None, (
        "09-5 DEFECT: no next cleanup profile entry point; the production run "
        "cannot be driven. (" + str(reason) + ")")
    sealer, sealer_reason = _next_sealer()
    assert sealer is not None, (
        "09-5 DEFECT: no next profile sealer entry point; the run cannot be "
        "sealed. (" + str(sealer_reason) + ")")

    driver = _ControlledRun(tmp_path, monkeypatch, fault=fault)

    # -- the browser boundary --------------------------------------------------
    class Browser:
        async def new_context(self, viewport=None, accept_downloads=False):
            return Context()

        async def close(self):
            return None

    class Context:
        def __init__(self):
            self.request = Request()

        async def route(self, pattern, handler):
            return None

        async def new_page(self):
            return driver.page

        async def close(self):
            return None

        async def set_viewport_size(self, size):
            return None

    class Request:
        async def get(self, url):
            from urllib.parse import urlsplit
            response = await driver.call("GET", urlsplit(url).path)
            return _ControlledResponse(url, response.status_code, response.json())

    class Chromium:
        async def launch(self, headless=False, executable_path=None):
            return Browser()

    class Playwright:
        chromium = Chromium()

        async def stop(self):
            return None

    class Manager:
        async def start(self):
            return Playwright()

    playwright = types.ModuleType("playwright")
    api = types.ModuleType("playwright.async_api")
    api.async_playwright = lambda: Manager()
    playwright.async_api = api
    monkeypatch.setitem(sys.modules, "playwright", playwright)
    monkeypatch.setitem(sys.modules, "playwright.async_api", api)

    # -- the model transport --------------------------------------------------
    real_client = httpx.AsyncClient

    def client_factory(*args, **kwargs):
        transport = kwargs.pop("transport", None)
        if transport is None:
            transport = httpx.MockTransport(driver.ollama_handler)
        kwargs["transport"] = transport
        return real_client(*args, **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", client_factory)

    # The custody of every generation of the run is captured by the fixture
    # itself. The runtime may clear its own reference to the wrapper before
    # the fixture reaps it, and the fixture never reaps a process of another
    # owner.
    # The runtime of a production run is created by the profile itself, so
    # the spawn hook is installed on the class. The custody of every
    # generation is taken in the spawn, before any close and before any
    # failed start can clear the reference of the runtime.
    driver.custody, spawn_hook = _own_every_generation_custody()
    monkeypatch.setattr(OllamaRuntime, "_spawn", spawn_hook)

    # -- the probes of the run -------------------------------------------------
    # The outer monitor of the run, the provider and the final probes of the
    # run are three different roles. The driver knows the role of the outer
    # monitor because it hands its own observable probe to the real
    # installation of the monitor. The provider and the final probes share
    # the plain probe of the resources and neither of them ever receives the
    # sample or the block of the monitor.
    monitor_state = {"entered": asyncio.Event(), "release": asyncio.Event(),
                     "tasks": []}

    async def monitor_probe():
        """The probe of the outer monitor of the run.

        The observation is dispatched by the real monitor and it stays in
        flight until the driver releases it. The driver can therefore prove
        that the observation was really dispatched before the run enters its
        real stop.
        """
        if fault not in ("late_high", "drain_unknown"):
            return dict(HEALTHY_SAMPLE)
        monitor_state["entered"].set()
        await monitor_state["release"].wait()
        if fault == "late_high":
            # The healthy high sample of the run. It is the answer of the
            # real monitor and it never reaches the provider or the final
            # probes.
            return {"gpu_used_mib": 20000, "gpu_free_mib": 4000,
                    "gpu_total_mib": 24000, "available_ram_mib": 8000}
        return dict(HEALTHY_SAMPLE)

    async def snapshot():
        """The probe of the provider and of the final probes of the run."""
        driver.snapshot_calls += 1
        if fault == "late_probe" and driver.after_analysis:
            # The probe of the run fails after the analysis. The final
            # observations of the run are then incomplete.
            raise RuntimeError("CONTROLLED_RESOURCE_PROBE_FAILED")
        if fault in ("late_high", "drain_unknown") and driver.snapshot_calls > 1:
            # The read only probe of the run waits until the real monitor has
            # really dispatched its observation. The observation is therefore
            # in flight before the run enters its real stop, and an
            # observation that is already in flight is never released by a
            # global switch.
            try:
                await asyncio.wait_for(monitor_state["entered"].wait(), 30)
            except asyncio.TimeoutError as error:
                raise AssertionError(
                    "CONTROLLED_MONITOR_OBSERVATION_NOT_DISPATCHED") from error
        return dict(HEALTHY_SAMPLE)

    monkeypatch.setattr("app.resources.snapshot", snapshot)

    # The installation of the real monitor receives the observable probe of
    # the outer monitor. The original function is called and it is never
    # replaced.
    real_install = profile.install_run_monitor

    async def install_with_observable_probe(wiring, probe, **kwargs):
        monitor = await real_install(wiring, monitor_probe, **kwargs)
        # The real monitor of the run. Its observation that was in flight and
        # its own loop task are awaited to their end inside the loop of the
        # run.
        monitor_state["monitor"] = monitor
        if fault == "late_high":
            # The healthy high sample is released once the real monitor has
            # entered its own stop state, so the observation that is still in
            # flight completes with it and the drain of the run is a known
            # one.
            async def release_when_stopping():
                while monitor.state != "STOP_REQUESTED":
                    await asyncio.sleep(0.02)
                monitor_state["release"].set()

            monitor_state["tasks"].append(asyncio.create_task(release_when_stopping()))
        return monitor

    monkeypatch.setattr(profile, "install_run_monitor", install_with_observable_probe)

    # -- the listener probe ----------------------------------------------------
    async def listener_state(self):
        driver.listener_calls += 1
        if fault == "listener" and driver.cleanup_done:
            return {"state": "responding", "reason": "CONNECTION_ESTABLISHED"}
        return {"state": "absent", "reason": "CONNECTION_REFUSED"}

    monkeypatch.setattr(OllamaProvider, "listener_state", listener_state)

    # -- the lease release -----------------------------------------------------
    if fault == "lease":
        async def release(self, job_id):
            return False

        monkeypatch.setattr(OllamaProvider, "release", release)

    # -- the claim of the run --------------------------------------------------
    if fault == "claim":
        real_os = os

        class OsProxy:
            """Every system call of the run but the write of the claim."""

            def __getattr__(self, name):
                return getattr(real_os, name)

            def write(self, descriptor, data):
                raise OSError("CONTROLLED_CLAIM_WRITE_FAILED")

        monkeypatch.setattr(profile, "os", OsProxy())
    if fault == "claim_close":
        real_os = os

        class CloseProxy:
            """Every system call of the run but the close of the claim.

            The injection is bound to the identity of the claim of this
            round and to its lifetime, and never to the number of a
            descriptor alone: a number that the claim released and that
            another file took in the meantime is closed by the real system
            call and is never failed by the injection.
            """

            def __init__(self):
                self.claim_descriptor = None
                self.claim_identity = None
                self.injection_live = False

            def __getattr__(self, name):
                return getattr(real_os, name)

            def open(self, path, *args, **kwargs):
                descriptor = real_os.open(path, *args, **kwargs)
                if str(path).endswith("run.claim"):
                    self.claim_descriptor = descriptor
                    # The identity of the claim descriptor is recorded, so
                    # the proof that it is closed is a proof about that very
                    # descriptor and not about a count.
                    info = real_os.fstat(descriptor)
                    self.claim_identity = {"fd": descriptor,
                                            "path": str(path),
                                            "device": info.st_dev,
                                            "inode": info.st_ino}
                    driver.claim_identity = dict(self.claim_identity)
                    # The injection lives with the claim of this round.
                    self.injection_live = True
                return descriptor

            def is_the_claim(self, descriptor):
                """The descriptor is the claim of this round itself.

                The number of the descriptor is not the identity of the
                claim: the identity is the number together with the device
                and the inode that the claim opened.
                """
                if self.claim_identity is None:
                    return False
                if descriptor != self.claim_descriptor:
                    return False
                try:
                    info = real_os.fstat(descriptor)
                except OSError:
                    return False
                return (info.st_dev, info.st_ino) == (self.claim_identity["device"],
                                                      self.claim_identity["inode"])

            def close(self, descriptor):
                if self.injection_live and self.is_the_claim(descriptor):
                    # The order of the facts of the claim is recorded: the
                    # injection of the failure comes first, the fallback of
                    # the owner comes next and the immediate observation of
                    # the descriptor comes last.
                    driver.claim_close_events.append(
                        {"step": "close_failed", "fd": descriptor})
                    raise OSError("CONTROLLED_CLAIM_CLOSE_FAILED")
                return real_os.close(descriptor)

        close_proxy = CloseProxy()
        monkeypatch.setattr(profile, "os", close_proxy)

        # The fallback of the owner closes the descriptor with the real
        # system call. The fixture observes that descriptor at the very
        # boundary of that call: the real syscall is delegated unchanged,
        # its error is never swallowed, and the identity of the descriptor
        # and of the pipe it opened are read there and not at the end of the
        # round. Only the descriptor that this round captured is observed
        # and only the descriptor that this round captured is ever closed.
        # The observation is bound to the identity of the claim and never to
        # the number of a descriptor alone.
        real_real_close = profile._REAL_CLOSE

        def observing_real_close(descriptor):
            captured = driver.claim_identity
            is_claimed = (captured is not None
                          and descriptor == captured["fd"]
                          and close_proxy.is_the_claim(descriptor))
            if is_claimed:
                driver.claim_close_events.append(
                    {"step": "fallback_close", "fd": descriptor})
            result = real_real_close(descriptor)
            if is_claimed:
                # The real close of the claim ends the lifetime of the
                # injection: the number of the descriptor is free again and
                # every file that takes it is closed by the real system call.
                close_proxy.injection_live = False
                # The immediate observation, before any other I/O of the run.
                entry = {"step": "immediate_observation", "fd": descriptor}
                try:
                    info = real_os.fstat(descriptor)
                except OSError as error:
                    entry["closed"] = True
                    entry["errno"] = error.errno
                    entry["identity"] = None
                else:
                    entry["closed"] = False
                    entry["errno"] = None
                    entry["identity"] = [info.st_dev, info.st_ino]
                entry["claimed_identity"] = [captured["device"],
                                             captured["inode"]]
                driver.claim_close_events.append(entry)
            return result

        monkeypatch.setattr(profile, "_REAL_CLOSE", observing_real_close)
    if fault == "archive_write":
        real_write_bytes = profile.EvidenceWriter.write_bytes

        def failing_write_bytes(self, name, data):
            if name == "provider-ledger.jsonl":
                raise OSError("CONTROLLED_ARCHIVE_WRITE_FAILED")
            return real_write_bytes(self, name, data)

        monkeypatch.setattr(profile.EvidenceWriter, "write_bytes", failing_write_bytes)

    # -- the service socket ----------------------------------------------------
    class SocketModule:
        @staticmethod
        def socket(*args, **kwargs):
            return _ControlledSocket()

    monkeypatch.setattr(profile, "socket", SocketModule)
    monkeypatch.setattr(uvicorn, "Server", functools.partial(_ControlledServer, driver))

    # -- the original wrapper peer --------------------------------------------
    peer = _peer_script(tmp_path)
    _install_generation_root(monkeypatch, root=None)
    _install_peer_program(monkeypatch, None, types.SimpleNamespace(), peer, "ok",
                          log=driver.generations)
    monkeypatch.setattr(OllamaRuntime, "STARTUP_PROBE_ATTEMPTS", 60, raising=False)
    monkeypatch.setattr(OllamaRuntime, "STARTUP_PROBE_INTERVAL", 0.05, raising=False)

    # -- the sealed child ------------------------------------------------------
    ledger = tmp_path / "fixture-ledger.sqlite"
    ledger.touch()
    identity = ledger.stat()
    ledger_identity = {"path": str(ledger), "device": identity.st_dev,
                       "inode": identity.st_ino}
    authority = _fixture_authority(ledger)
    tools = _run_tool_bindings()
    git_path = tools["git"]["path"]
    git_dir = sealer.actual_git_dir(PACK, git_path)
    candidate_sha = _git(PACK, "rev-parse", "HEAD").decode().strip()
    out = tmp_path / "run"
    budget = {"model_calls": 2, "provider_calls": 2, "api_starts": 1,
              "ollama_starts": 2, "headless_browser_starts": 1, "full_checkpoints": 0}
    sealer.seal_candidate(PACK, candidate_sha, out=out, authority=authority, budget=budget,
                          run_id="review09-run", tool_bindings=tools, git=git_path,
                          ledger=ledger_identity, git_dir=git_dir, source_root=PACK,
                          extra_child={"port": 18999,
                                       # The kind of this run is bound by the
                                       # sealed child of this controlled run.
                                       "result_kind": "synthetic_cpu_fixture",
                                       "chromium_executable": tools["chromium"]["path"],
                                       "model_tag": CONTROLLED_MODEL,
                                       "model_digest": CONTROLLED_DIGEST,
                                       "drain_deadline_seconds": (
                                           2.0 if fault == "drain_unknown" else 30.0)})
    child_path = out / "authorization.json"
    child = json.loads(child_path.read_text())
    monkeypatch.setenv("LVW_DATA_ROOT", child["data_root"])
    monkeypatch.setenv("TMPDIR", child["private_root"])
    monkeypatch.setenv("LVW_AUTHORIZATION_CHILD", str(child_path))
    monkeypatch.setattr(profile, "authority", authority)
    driver.ledger = str(ledger)
    driver.run_id = "review09-run"
    async def move_the_root_after_the_reconciliation():
        """The private root of a generation vanishes after its reconciliation.

        The reconciliation of the generations writes its own fact into the
        output of the run. The root is moved away once that fact exists and
        before the audit of the private roots reads it, so the path of that
        root is absent and its privacy facts are missing.
        """
        fact = out / "native-final.json"
        for _ in range(3000):
            if fact.exists():
                break
            await asyncio.sleep(0.01)
        for native in driver.generations:
            owner = native.get("owner")
            if owner is None:
                continue
            root = Path(owner).parent
            moved = root.with_name(root.name + "-moved")
            try:
                root.rename(moved)
            except OSError:
                pass
            if fault == "root_replaced":
                # A new private directory with the same owner and the same
                # mode takes the place of the original root. The privacy of
                # the current directory is proven and the identity of the
                # original root is not.
                root.mkdir(mode=0o700, exist_ok=True)
                os.chmod(root, 0o700)
            break

    async def run_the_profile():
        try:
            if fault in ("root_missing", "root_replaced"):
                monitor_state["tasks"].append(
                    asyncio.create_task(move_the_root_after_the_reconciliation()))
            if fault == "claim_close":
                # The output of the production is observed, so the report of
                # a terminal receipt that could not be written is a fact of
                # the run and not a line that disappears into the report of
                # the test.
                buffer = io.StringIO()
                with contextlib.redirect_stdout(buffer):
                    outcome = await profile.run(child_path)
                driver.terminal_output = buffer.getvalue()
                return outcome
            return await profile.run(child_path)
        finally:
            # The fixture releases its own blocked probe and its own tasks
            # inside the loop of the run and before the loop closes. The
            # terminal of the run is never rewritten and the automatic
            # cancellation of the loop never stands in for the drain of the
            # monitor.
            monitor_state["release"].set()
            for task in monitor_state["tasks"]:
                task.cancel()
            if monitor_state["tasks"]:
                await asyncio.gather(*monitor_state["tasks"], return_exceptions=True)
            # The real monitor of the run is reaped here: the observation
            # that was in flight and the loop task of the monitor are
            # awaited to their end inside the loop of the run. The stop of
            # the monitor is never called again and the terminal of the run
            # is never rewritten, so the unknown drain stays unknown.
            # The fixture reaps the original wrapper, its readers and its
            # transport of every generation it captured, inside the loop that
            # owns them, also when the run ended with an unknown custody.
            # Every generation is released on its own: a generation that
            # cannot be released never skips the generations after it and the
            # failure is reported and never swallowed.
            cleanup_failures = []
            for item in driver.custody:
                try:
                    await _finish_peer(None, custody=item)
                except BaseException as error:  # noqa: BLE001 - it is reported
                    cleanup_failures.append(error)
            monitor = monitor_state.get("monitor")
            if monitor is not None:
                pending = [task for task in (getattr(monitor, "_inflight", None),
                                            getattr(monitor, "_task", None))
                           if task is not None and not task.done()]
                if pending:
                    _, still = await asyncio.wait(pending, timeout=15)
                    if still:
                        cleanup_failures.append(AssertionError(
                            "CONTROLLED_MONITOR_NOT_REAPED:" + str(len(still))))
            if cleanup_failures:
                raise AssertionError("FIXTURE_CLEANUP_FAILED:" + "; ".join(
                    repr(error) for error in cleanup_failures))

    exit_code = asyncio.run(run_the_profile())
    return {"exit_code": exit_code, "out": out, "authority": authority,
            "driver": driver, "child": child, "child_path": child_path,
            "profile": profile, "ledger": ledger}


def test_09_5_the_production_run_settles_after_two_real_debits(tmp_path, monkeypatch):
    """The production run settles after two real debits of the authority.

    The debits are the debits of the real authority on an isolated fixture
    ledger, and the transport of the model observes them before the send.
    The cumulative ledger of the parent programme is never written.
    """
    from tools import local_program_authority as real
    real_ledger = Path(real.LEDGER)
    before = ((real_ledger.stat().st_size, real_ledger.stat().st_mtime_ns)
              if real_ledger.exists() else None)
    result = _drive_production_run(tmp_path, monkeypatch)
    driver = result["driver"]
    authority = result["authority"]
    assert result["exit_code"] == 0, (
        "09-5 DEFECT: the production run did not reach a known terminal. ("
        + str((result["out"] / "receipt.json").exists()) + ")")
    receipt = json.loads((result["out"] / "receipt.json").read_text())
    assert receipt.get("known_terminal") is True, receipt.get("known_terminal")
    assert receipt.get("status") == "PASS_REAL_LOADED_RESTART_IMAGE", receipt.get("status")
    # The two debits are the debits of the real authority on the isolated
    # fixture ledger and the transport saw the debit of the send already.
    assert driver.observed_debits == [2], (
        "09-5 DEFECT: the model transport did not observe the budget debit of "
        "the send before the request: " + str(driver.observed_debits))
    import sqlite3
    with sqlite3.connect(result["ledger"]) as db:
        calls = db.execute("SELECT calls FROM children WHERE run=?",
                           ("review09-run",)).fetchone()[0]
    assert calls == 2, (
        "09-5 DEFECT: the production run did not debit the authority exactly "
        "twice: " + str(calls))
    assert "settle" in authority.actions, authority.actions
    assert "retain" not in authority.actions, authority.actions
    prepared = json.loads((result["out"] / "receipt.prepared.json").read_text())
    facts = prepared.get("terminal_facts")
    assert isinstance(facts, dict) and facts, (
        "09-5 DEFECT: the prepared evidence of the production run carries no "
        "explicit end state of the runtime and of the provider: " + str(prepared))
    assert facts.get("runtime_native_cleared") is True, facts
    assert facts.get("runtime_cleanup_pending_cleared") is True, facts
    assert facts.get("provider_lease") is None, facts
    peaks = prepared.get("peaks") or {}
    assert (peaks.get("monitor") or {}).get("samples", 0) >= 1, peaks
    ledger_record = prepared.get("provider_ledger") or {}
    assert ledger_record.get("sha256"), ledger_record
    audit = prepared.get("generation_audit")
    assert audit, prepared
    for row in audit:
        identity = row.get("root_identity") or {}
        assert identity.get("privacy"), (
            "09-5 DEFECT: the prepared evidence carries a generation without "
            "the proven identity of its private root: " + str(row))
    after = ((real_ledger.stat().st_size, real_ledger.stat().st_mtime_ns)
             if real_ledger.exists() else None)
    assert before == after, (
        "09-5 DEFECT: the cumulative ledger of the parent programme was "
        "written by the controlled run")


@pytest.mark.parametrize("fault", ["listener", "lease", "root", "late_probe"])
def test_09_5_the_production_run_retains_the_reservation_when_a_final_fact_is_missing(
        tmp_path, monkeypatch, fault):
    """A missing final fact of the run keeps the whole reservation."""
    markers = {"listener": "LISTENER_NOT_ABSENT",
               "lease": "RUNTIME_OR_PROVIDER_RESIDUE",
               "root": "EVIDENCE_INCOMPLETE",
               "late_probe": "FINAL_OBSERVATIONS_INCOMPLETE"}
    result = _drive_production_run(tmp_path, monkeypatch, fault=fault)
    authority = result["authority"]
    receipt = json.loads((result["out"] / "receipt.json").read_text())
    assert result["exit_code"] == 1, (
        "09-5 DEFECT: the production run reported a pass although the final "
        "fact of the run was missing. (" + fault + ")")
    assert receipt.get("known_terminal") is False, receipt.get("known_terminal")
    assert receipt.get("status") == "FAIL_OR_BLOCKED", receipt.get("status")
    assert "settle" not in authority.actions, authority.actions
    assert "retain" in authority.actions, authority.actions
    marker = markers[fault]
    named = any(item.get("reason") == marker for item in (receipt.get("blocking") or []))
    named = named or any(marker in json.dumps(item) for item in (receipt.get("errors") or []))
    assert named, (
        "09-5 DEFECT: the run did not name the missing final fact of the run "
        "in its terminal receipt. (" + fault + " -> " + marker + ")")


def test_09_5_a_claim_that_cannot_be_written_keeps_the_reservation_and_leaks_nothing(
        tmp_path, monkeypatch):
    """A claim that cannot be written keeps the reservation and leaks nothing."""
    import os as real_os
    before = len(real_os.listdir("/proc/self/fd"))
    result = _drive_production_run(tmp_path, monkeypatch, fault="claim")
    authority = result["authority"]
    assert result["exit_code"] == 1, (
        "09-5 DEFECT: the production run reported a pass although its claim "
        "could not be written")
    assert "settle" not in authority.actions, authority.actions
    assert "retain" in authority.actions, authority.actions
    receipt = json.loads((result["out"] / "receipt.json").read_text())
    failures = receipt.get("cleanup_errors") or []
    assert any(item.get("step") == "claim.write" for item in failures), failures
    assert receipt.get("status") == "FAIL_OR_BLOCKED", receipt.get("status")
    after = len(real_os.listdir("/proc/self/fd"))
    assert after <= before + 1, (
        "09-5 DEFECT: the failed claim of the run leaked a file descriptor: "
        + str(before) + " -> " + str(after))


# The refusal contract of the real owners, one row per variant of the public
# wait. The key is the mechanism of the fixture, the variant and the place of
# the event: at the awaited point of the acquire or before it. The phase is
# the evaluation of the real admission guard that refuses, the source is the
# owner that refuses, the predicate is the reason or the code of that owner
# and the outcome is the refusal that the owner raised. Every value is a
# value of the production code: the reason of the admission verdict of the
# runtime, the error of the protocol state of the retained pipe, the state of
# the retained reader and the code and the message of the AppError of the
# provider. No state is invented here and a variant without a row fails the
# node instead of falling back to a default.
WAIT_REFUSAL_CONTRACT = {
    ("peer", "generation_stopped", True): {
        "source": "provider", "phase": "post_await",
        "code": "RESOURCE_RELEASE_PENDING",
        "message": "本机模型代际在准入期间改变",
        "generation_reconciled": True},
    ("peer", "stop_intent", True): {
        "source": "guard", "phase": "post_await",
        "reason": "NATIVE_STOP_REQUESTED", "stop_acknowledged": False},
    ("peer", "identity_drift", True): {
        "source": "guard", "phase": "post_await",
        "reason": "NATIVE_PROTOCOL_PROTOCOL_IDENTITY_MISMATCH",
        "protocol_error": "PROTOCOL_IDENTITY_MISMATCH"},
    ("peer", "protocol_error", True): {
        "source": "guard", "phase": "post_await",
        "reason": "NATIVE_PROTOCOL_PROTOCOL_FRAME_MALFORMED",
        "protocol_error": "PROTOCOL_FRAME_MALFORMED"},
    ("peer", "managed_generation_replacement", True): {
        "source": "provider", "phase": "post_await",
        "code": "RESOURCE_RELEASE_PENDING",
        "message": "本机模型代际在准入期间改变",
        "generation_changed": True},
    ("peer", "reader_eof", False): {
        "source": "guard", "phase": "submit",
        "reason": "NATIVE_READER_EOF", "reader_state": "EOF"},
    ("peer", "reader_cancel", False): {
        "source": "guard", "phase": "submit",
        "reason": "NATIVE_READER_CANCELLED", "reader_state": "CANCELLED"},
    ("peer", "reader_error", False): {
        "source": "guard", "phase": "submit",
        "reason": "NATIVE_PROTOCOL_PROTOCOL_READER_ConnectionResetError",
        "reader_state": "ERROR"},
    ("peer", "occupied_lease", False): {
        "source": "guard", "phase": "submit",
        "code": "RESOURCE_RELEASE_PENDING", "lease_preserved": True},
    ("peer", "float_identity", False): {
        "source": "guard", "phase": "submit",
        "reason": "NATIVE_PROTOCOL_PROTOCOL_IDENTITY_MALFORMED",
        "protocol_error": "PROTOCOL_IDENTITY_MALFORMED",
        "stop_accepted": False},
    ("peer", "bool_identity", False): {
        "source": "guard", "phase": "submit",
        "reason": "NATIVE_PROTOCOL_PROTOCOL_IDENTITY_MALFORMED",
        "protocol_error": "PROTOCOL_IDENTITY_MALFORMED",
        "stop_accepted": False},
    ("pipe", "stop_intent", True): {
        "source": "guard", "phase": "post_await",
        "reason": "NATIVE_STOP_REQUESTED", "stop_acknowledged": False},
    ("pipe", "reader_eof", True): {
        "source": "guard", "phase": "post_await",
        "reason": "NATIVE_READER_EOF", "reader_state": "EOF"},
    ("pipe", "reader_cancel", True): {
        "source": "guard", "phase": "post_await",
        "reason": "NATIVE_READER_CANCELLED", "reader_state": "CANCELLED"},
    ("pipe", "reader_error", True): {
        "source": "guard", "phase": "post_await",
        "reason": "NATIVE_PROTOCOL_PROTOCOL_READER_OSError",
        "reader_state": "ERROR"},
    ("pipe", "identity_drift", True): {
        "source": "guard", "phase": "post_await",
        "reason": "NATIVE_PROTOCOL_PROTOCOL_IDENTITY_MISMATCH",
        "protocol_error": "PROTOCOL_IDENTITY_MISMATCH"},
    ("pipe", "protocol_error", True): {
        "source": "guard", "phase": "post_await",
        "reason": "NATIVE_PROTOCOL_PROTOCOL_FRAME_MALFORMED",
        "protocol_error": "PROTOCOL_FRAME_MALFORMED"},
    ("pipe", "occupied_lease", True): {
        "source": "guard", "phase": "post_await",
        "code": "RESOURCE_RELEASE_PENDING", "lease_preserved": True},
    ("pipe", "managed_generation_replacement", True): {
        "source": "provider", "phase": "post_await",
        "code": "RESOURCE_RELEASE_PENDING",
        "message": "本机模型代际在准入期间改变",
        "generation_changed": True},
    ("pipe", "float_identity", True): {
        "source": "guard", "phase": "post_await",
        "reason": "NATIVE_PROTOCOL_PROTOCOL_IDENTITY_MALFORMED",
        "protocol_error": "PROTOCOL_IDENTITY_MALFORMED",
        "stop_accepted": False},
    ("pipe", "bool_identity", True): {
        "source": "guard", "phase": "post_await",
        "reason": "NATIVE_PROTOCOL_PROTOCOL_IDENTITY_MALFORMED",
        "protocol_error": "PROTOCOL_IDENTITY_MALFORMED",
        "stop_accepted": False},
}


# The public result of every variant of the public wait, one row per
# variant, with the same key as the refusal contract above. The refusal of
# the owner is not the public result: the public result is what the client
# of the real API sees.
#
# The pre submit refusals are the real refusal of the entry of the analyze
# endpoint: the guard of the service raises before the job exists
# (main.py:156), the handler of the AppError maps the error of the owner to
# the status of the error and to the envelope of the error (main.py:72-76),
# and there is no job terminal at all. A failed job is never a substitute
# for that refusal and none is invented here.
#
# The refusals that happen with a job are the real terminal of that job:
# the acquire of the provider refuses, the service catches the error of the
# owner (service.py:193-194), the cleanup of the service decides whether
# the resources were released (service.py:213-220) and the terminal carries
# the status, the error code and the resource state (service.py:240-244).
# The resource state follows the real rule of the cleanup: a refusal
# without a lease of this round and without an existing lease leaves no
# lease behind and the resources are released, and a refusal with the lease
# of an earlier job keeps that very lease, so the resources stay unknown.
# A released resource is never claimed for the lease of the earlier job.
WAIT_PUBLIC_RESULT = {
    ('peer', 'generation_stopped', True): {
        "public": "job_terminal", "job_status": "failed",
        "job_error_code": "RESOURCE_RELEASE_PENDING",
        "job_resource_state": "released"},
    ('peer', 'stop_intent', True): {
        "public": "job_terminal", "job_status": "failed",
        "job_error_code": "RESOURCE_RELEASE_PENDING",
        "job_resource_state": "released"},
    ('peer', 'identity_drift', True): {
        "public": "job_terminal", "job_status": "failed",
        "job_error_code": "RESOURCE_RELEASE_PENDING",
        "job_resource_state": "released"},
    ('peer', 'protocol_error', True): {
        "public": "job_terminal", "job_status": "failed",
        "job_error_code": "RESOURCE_RELEASE_PENDING",
        "job_resource_state": "released"},
    ('peer', 'managed_generation_replacement', True): {
        "public": "job_terminal", "job_status": "failed",
        "job_error_code": "RESOURCE_RELEASE_PENDING",
        "job_resource_state": "released"},
    ('peer', 'reader_eof', False): {
        "public": "http_refusal", "http_status": 409,
        "error_code": "RESOURCE_RELEASE_PENDING",
        "error_message": '本机模型进程未通过准入核对',
        "error_reason": 'NATIVE_READER_EOF'},
    ('peer', 'reader_cancel', False): {
        "public": "http_refusal", "http_status": 409,
        "error_code": "RESOURCE_RELEASE_PENDING",
        "error_message": '本机模型进程未通过准入核对',
        "error_reason": 'NATIVE_READER_CANCELLED'},
    ('peer', 'reader_error', False): {
        "public": "http_refusal", "http_status": 409,
        "error_code": "RESOURCE_RELEASE_PENDING",
        "error_message": '本机模型进程未通过准入核对',
        "error_reason": 'NATIVE_PROTOCOL_PROTOCOL_READER_ConnectionResetError'},
    ('peer', 'occupied_lease', False): {
        "public": "http_refusal", "http_status": 409,
        "error_code": "RESOURCE_RELEASE_PENDING",
        "error_message": '请先完成资源清理终态核对',
        "error_reason": None},
    ('peer', 'float_identity', False): {
        "public": "http_refusal", "http_status": 409,
        "error_code": "RESOURCE_RELEASE_PENDING",
        "error_message": '本机模型进程未通过准入核对',
        "error_reason": 'NATIVE_PROTOCOL_PROTOCOL_IDENTITY_MALFORMED'},
    ('peer', 'bool_identity', False): {
        "public": "http_refusal", "http_status": 409,
        "error_code": "RESOURCE_RELEASE_PENDING",
        "error_message": '本机模型进程未通过准入核对',
        "error_reason": 'NATIVE_PROTOCOL_PROTOCOL_IDENTITY_MALFORMED'},
    ('pipe', 'stop_intent', True): {
        "public": "job_terminal", "job_status": "failed",
        "job_error_code": "RESOURCE_RELEASE_PENDING",
        "job_resource_state": "released"},
    ('pipe', 'reader_eof', True): {
        "public": "job_terminal", "job_status": "failed",
        "job_error_code": "RESOURCE_RELEASE_PENDING",
        "job_resource_state": "released"},
    ('pipe', 'reader_cancel', True): {
        "public": "job_terminal", "job_status": "failed",
        "job_error_code": "RESOURCE_RELEASE_PENDING",
        "job_resource_state": "released"},
    ('pipe', 'reader_error', True): {
        "public": "job_terminal", "job_status": "failed",
        "job_error_code": "RESOURCE_RELEASE_PENDING",
        "job_resource_state": "released"},
    ('pipe', 'identity_drift', True): {
        "public": "job_terminal", "job_status": "failed",
        "job_error_code": "RESOURCE_RELEASE_PENDING",
        "job_resource_state": "released"},
    ('pipe', 'protocol_error', True): {
        "public": "job_terminal", "job_status": "failed",
        "job_error_code": "RESOURCE_RELEASE_PENDING",
        "job_resource_state": "released"},
    ('pipe', 'occupied_lease', True): {
        "public": "job_terminal", "job_status": "failed",
        "job_error_code": "RESOURCE_RELEASE_PENDING",
        "job_resource_state": "unknown"},
    ('pipe', 'managed_generation_replacement', True): {
        "public": "job_terminal", "job_status": "failed",
        "job_error_code": "RESOURCE_RELEASE_PENDING",
        "job_resource_state": "released"},
    ('pipe', 'float_identity', True): {
        "public": "job_terminal", "job_status": "failed",
        "job_error_code": "RESOURCE_RELEASE_PENDING",
        "job_resource_state": "released"},
    ('pipe', 'bool_identity', True): {
        "public": "job_terminal", "job_status": "failed",
        "job_error_code": "RESOURCE_RELEASE_PENDING",
        "job_resource_state": "released"},
}


def _wait_event_observed(state, native, expectation):
    """The exact event of the variant was observed by the real owner.

    The reader variants are observed by the state of the retained reader and
    the protocol variants by the exact error of the protocol state. A
    recorded STOP_REQUESTED is never a typed refusal: the injected stop must
    not be accepted as a fact of the protocol.
    """
    if "reader_state" in expectation:
        return native.get("reader_state") == expectation["reader_state"]
    if "protocol_error" not in expectation:
        # The variant has no event of the reader and no event of the
        # protocol: the lease of an earlier job is the only fact.
        return True
    errors = list(state.errors) if state is not None else []
    if expectation["protocol_error"] not in errors:
        return False
    if expectation.get("stop_accepted") is False and state is not None:
        if "STOP_REQUESTED" in state.records:
            return False
    return True


def _wait_event_facts(native):
    """The facts of the event, read before the aftercare of the fixture."""
    state = native.get("pipe_state")
    return {
        "reader_state": native.get("reader_state"),
        "errors": list(state.errors) if state is not None else [],
        "records": sorted(state.records) if state is not None else [],
        "stop_requested": bool(native.get("stop_requested")),
        "stop_acknowledged": bool(state is not None
                                  and "STOP_REQUESTED" in state.records),
    }


def _public_analysis_race(tmp_path, monkeypatch, png_bytes, *, point="inventory",
                           injection="generation_stopped", mechanism="peer"):
    """The public analysis with the acquire held at one awaited point.

    The real application, the real runtime with its protocol conformant
    wrapper and the real provider are the ones under test. The acquire of
    the real provider is held at its awaited inventory or at its awaited
    snapshot while the generation of the run is replaced.

    The barrier belongs to the acquire alone. The startup of the runtime and
    its readiness probe finish first and are never held, and the context of
    the acquire task keeps the barrier out of every other task. Every wait is
    bounded and the scenario always releases the barrier and reconciles the
    runtime and its peer, also when the scenario fails.

    The injection is one of the real events of the runtime and of the
    provider: the generation of the run is replaced while the acquire waits,
    the stop of the generation begins before the original wrapper answers
    it, the retained reader reaches the end of the pipe, the retained reader
    is cancelled, the retained reader observes a frame that is not a protocol
    fact, the protocol of the generation contradicts the identity it bound,
    or a lease of an earlier job is still published. The point is None when
    the event is observed before the acquire reaches its awaited inventory.

    The result of the driver is the public result of the real API: the
    refusal of the entry of the analyze endpoint, with its status and its
    envelope of the error, when the refusal happens before the job exists,
    and the terminal of the job, with its status, its error code and its
    resource state, when the refusal happens with a job.
    """
    import contextvars
    import httpx
    from app.config import Settings
    from app.main import create_app
    from app.provider import OllamaProvider

    ledger = tmp_path / "fixture-ledger.sqlite"
    authority = _fixture_authority(ledger)
    run_id = "review09-lease"
    budget = {"model_calls": 2, "provider_calls": 2}
    child = _fixture_child(authority, ledger, run_id, budget=budget,
                           frozen_files=_fixture_source_binding(authority))
    child_path = tmp_path / "child.json"
    child_path.write_text(json.dumps(child, sort_keys=True))
    authority.reserve(run_id, "R1", budget, 360, full=False)
    authority.bind(run_id, child_path)
    monkeypatch.setenv("LVW_AUTHORIZATION_CHILD", str(child_path))
    monkeypatch.delenv("LVW_REQUIRE_BUDGET", raising=False)

    released = asyncio.Event()
    holds = {"inventory": 0, "snapshot": 0}
    sent = []
    peer_mode = {"identity_drift": "identity_drift",
                 "reader_eof": "eof_after_listening",
                 "protocol_error": "protocol_error",
                 "float_identity": "identity_float",
                 "bool_identity": "identity_bool",
                 "stop_intent": "slow_stop"}.get(injection, "ok")
    if (mechanism == "pipe"
            and injection not in ("stop_intent", "occupied_lease",
                                  "managed_generation_replacement")):
        # The events of the reader and of the protocol are triggered by the
        # fixture at the wait point itself. No delay and no guessing of a
        # phase of the run: the real reader of the retained pipe reads the
        # event and the real protocol state of the runtime judges it.
        peer_mode = "ok"
    # The lease of an earlier job is published before the scenario runs and
    # it is read after it. The holder keeps both facts.
    held = {"lease": None}

    async def handler(request):
        path = request.url.path
        if path == "/api/ps":
            # The inventory of the readiness probe is never held. Only the
            # awaited inventory of the acquire waits for the barrier.
            return httpx.Response(200, json={"models": []})
        if path == "/api/tags":
            if not runtime._owned():
                # The original service is gone with its own generation.
                raise httpx.ConnectError("the original service is gone")
            return httpx.Response(200, json={"models": [
                {"name": CONTROLLED_MODEL, "model": CONTROLLED_MODEL,
                 "digest": "a" * 64}]})
        if path == "/api/chat":
            sent.append(path)
            return httpx.Response(200, json={"done": True,
                                              "message": {"content": "{}"}})
        raise httpx.ConnectError("unexpected endpoint: " + path)

    real_client = httpx.AsyncClient

    def client_factory(*args, **kwargs):
        transport = kwargs.pop("transport", None)
        if transport is None:
            transport = httpx.MockTransport(handler)
        kwargs["transport"] = transport
        return real_client(*args, **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", client_factory)

    provider = OllamaProvider("http://127.0.0.1:11434/api/chat", CONTROLLED_MODEL, 30,
                              ledger_path=tmp_path / "provider.jsonl")
    executable = tmp_path / "ollama.exe"
    executable.write_bytes(b"fixture")
    runtime = OllamaRuntime(provider, executable, tmp_path)
    _install_generation_root(monkeypatch, root=None)
    peer = _peer_script(tmp_path)
    _install_peer_program(monkeypatch, runtime, provider, peer, peer_mode)
    monkeypatch.setattr(OllamaRuntime, "STARTUP_PROBE_ATTEMPTS", 60, raising=False)
    monkeypatch.setattr(OllamaRuntime, "STARTUP_PROBE_INTERVAL", 0.05, raising=False)
    monkeypatch.setattr(OllamaRuntime, "STOP_TIMEOUT_SECONDS", 2, raising=False)
    monkeypatch.setattr(OllamaRuntime, "PROTOCOL_DRAIN_SECONDS", 2, raising=False)
    app = create_app(Settings(data_root=tmp_path), provider=provider, runtime=runtime)

    # The barrier lives in the context of the acquire task alone.
    in_acquire = contextvars.ContextVar("review09_in_acquire", default=False)

    # The admission guard of the real service is observed, never replaced.
    # The spy delegates to the real owner and it records what the real owner
    # decided: the phase of the evaluation, the facts of the generation at
    # that very moment and the refusal that the owner raised. It never
    # decides anything and it never invents a success.
    # The service calls its own guard for the submit of the job and the
    # provider calls the same guard for the acquire. Both paths are observed
    # by the one spy and the phase tells them apart.
    guard_owner = getattr(provider._admission_guard, "__self__", None)
    assert guard_owner is not None, (
        "09-5 DEFECT: the admission guard of the service is not a method of "
        "its owner; the refusal of the acquire cannot be observed")
    real_guard = guard_owner.ensure_resource_admission
    admission_log = []
    acquire_evaluations = {"count": 0}

    def _phase():
        if not in_acquire.get():
            # The guard of the submit of the job is outside the acquire.
            return "submit"
        index = acquire_evaluations["count"]
        acquire_evaluations["count"] += 1
        # The real guard runs before the first await of the acquire and once
        # more after the last one.
        return "pre_await" if index == 0 else "post_await"

    def observing_guard():
        entry = {"phase": _phase(), "outcome": None}
        native = getattr(runtime, "_native", None) or {}
        state = native.get("pipe_state")
        # The facts of the generation at the decision boundary: the intent of
        # the stop, the answer of the original wrapper, the state of the
        # retained reader and the errors of the protocol state.
        entry["stop_requested"] = bool(native.get("stop_requested"))
        entry["stop_acknowledged"] = bool(
            state is not None and "STOP_REQUESTED" in state.records)
        entry["reader_state"] = native.get("reader_state")
        entry["errors"] = list(state.errors) if state is not None else []
        entry["records"] = sorted(state.records) if state is not None else []
        # Whether the runtime owns a managed generation of this round at the
        # decision boundary, and which identity it owns.
        entry["managed"] = bool(native)
        entry["identity"] = runtime.current_generation()
        admission_log.append(entry)
        try:
            real_guard()
        except BaseException as error:  # noqa: BLE001 - it is recorded and re-raised
            entry["outcome"] = "refused"
            entry["error_type"] = type(error).__name__
            entry["code"] = getattr(error, "code", None)
            entry["message"] = getattr(error, "message", None)
            entry["reason"] = (getattr(error, "details", None) or {}).get("reason")
            raise
        entry["outcome"] = "admitted"
        return None

    guard_owner.ensure_resource_admission = observing_guard
    provider._admission_guard = observing_guard

    real_acquire = provider.acquire
    # The refusal of the acquire is observed, never decided. The wrapper
    # delegates to the real acquire and it records the refusal that the real
    # owner raised: its type, its code, its message and the reason of its
    # details. The refusal is never swallowed and the error is re-raised
    # unchanged.
    acquire_refusal = {}

    async def acquire(job_id):
        token = in_acquire.set(True)
        try:
            return await real_acquire(job_id)
        except BaseException as error:  # noqa: BLE001 - it is recorded and re-raised
            acquire_refusal.update({
                "error_type": type(error).__name__,
                "code": getattr(error, "code", None),
                "message": getattr(error, "message", None),
                "reason": (getattr(error, "details", None) or {}).get("reason"),
            })
            raise
        finally:
            in_acquire.reset(token)

    provider.acquire = acquire

    real_inventory = provider._inventory

    async def inventory():
        if point == "inventory" and in_acquire.get():
            holds["inventory"] += 1
            await asyncio.wait_for(released.wait(), 60)
        return await real_inventory()

    provider._inventory = inventory

    async def snapshot():
        if point == "snapshot" and in_acquire.get():
            holds["snapshot"] += 1
            await asyncio.wait_for(released.wait(), 60)
        return dict(HEALTHY_SAMPLE)

    monkeypatch.setattr("app.resources.snapshot", snapshot)

    async def scenario():
        task = None
        stop_task = None
        # The custody of every generation of this runtime is taken in the
        # spawn, before the startup and before any close can clear the
        # reference of the runtime.
        custody = _own_generation_custody(runtime)
        try:
            # The startup of the runtime completes first. The barrier of the
            # acquire is never reached during the startup.
            await runtime.start()
            if custody:
                held["pipe_state"] = (custody[-1]["native"] or {}).get("pipe_state")
            # The target predicate of the injection is the decided admission
            # of the real owner. The fixture waits for that fact before it
            # injects anything, so the refusal that follows is the refusal
            # of the injected event and never the refusal of a generation
            # that was still starting.
            for _ in range(400):
                verdict = runtime.native_admission()
                if verdict.get("admitted") or verdict.get("reason") not in (
                        "NATIVE_ROOT_NOT_READY", "NATIVE_JOB_IDENTITY_MISSING"):
                    break
                await asyncio.sleep(0.02)
            else:
                raise AssertionError("CONTROLLED_ADMISSION_NOT_DECIDED")
            held["verdict_before"] = dict(verdict)
            held["generation_before"] = runtime.current_generation()
            if mechanism == "peer" and point is None and injection in (
                    "reader_eof", "identity_drift", "protocol_error",
                    "float_identity", "bool_identity"):
                # The event that the peer itself produces is observed by the
                # real owner before the analysis starts, so the refusal of
                # the acquire is the refusal of that event and never a race
                # between the frame of the peer and the guard.
                expectation = WAIT_REFUSAL_CONTRACT[
                    (mechanism, injection, False)]
                for _ in range(400):
                    native = runtime._native or {}
                    if _wait_event_observed(native.get("pipe_state"),
                                            native, expectation):
                        break
                    await asyncio.sleep(0.02)
                else:
                    raise AssertionError("CONTROLLED_EVENT_NOT_OBSERVED")
                held["event"] = _wait_event_facts(native)
            if mechanism == "peer" and injection == "reader_cancel":
                # The retained reader of the generation is cancelled before
                # the analysis. This is the early refusal of the peer and it
                # is not the event of a wait point.
                native = runtime._native or {}
                reader = native.get("protocol_task")
                assert reader is not None, (
                    "10-5 DEFECT: the generation has no retained reader to "
                    "cancel")
                reader.cancel()
                await asyncio.sleep(0.05)
            if mechanism == "peer" and injection == "reader_error":
                # The external pipe of the retained reader fails before the
                # analysis. This is the early refusal of the peer and it is
                # not the event of a wait point.
                stream = getattr(runtime.process, "stdout", None)
                assert stream is not None, (
                    "10-5 DEFECT: the generation has no retained pipe to "
                    "fail")
                stream.set_exception(ConnectionResetError(
                    "CONTROLLED_READER_ERROR"))
                await asyncio.sleep(0.05)
            if mechanism == "peer" and injection == "occupied_lease":
                # A lease of an earlier job is published before the
                # analysis. This is the early refusal of the provider and it
                # is not the event of a wait point.
                held["lease"] = ("review09-earlier-job", dict(HEALTHY_SAMPLE))
                provider._lease = held["lease"]
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport,
                                         base_url="http://127.0.0.1:18899") as client:
                response = await client.post("/api/v1/media",
                                             headers={"Idempotency-Key": "review09-media"},
                                             files={"file": ("sample.png", png_bytes,
                                                             "image/png")})
                media_id = response.json()["data"]["id"]
                body = {"media_ref_id": media_id, "shot_id": None, "mode": "documentary",
                        "config_profile": "standard"}
                # The jobs of the service are counted and named before the
                # entry of the analysis, so that the state of the service
                # itself proves whether the entry created a task.
                jobs_before = sorted(app.state.analysis.jobs)
                task = asyncio.create_task(client.post(
                    "/api/v1/jobs/analyze", json=body,
                    headers={"Idempotency-Key": "review09-job"}))
                if point is not None:
                    for _ in range(400):
                        if holds[point]:
                            break
                        await asyncio.sleep(0.02)
                    assert holds[point], (
                        "09-5 DEFECT: the acquire of the public analysis never "
                        "reached its awaited " + point)
                    if mechanism == "pipe" and injection in (
                            "reader_eof", "reader_error", "reader_cancel",
                            "identity_drift", "protocol_error",
                            "float_identity", "bool_identity"):
                        # The event is triggered by the fixture at the wait
                        # point. The real reader of the retained pipe reads
                        # it and the real protocol state of the runtime
                        # judges it.
                        native = runtime._native or {}
                        stream = getattr(runtime.process, "stdout", None)
                        assert stream is not None, (
                            "10-6 DEFECT: the generation has no retained pipe "
                            "to trigger the event in")
                        if injection == "reader_eof":
                            stream.feed_eof()
                        elif injection == "reader_error":
                            stream.set_exception(OSError(
                                "CONTROLLED_READER_ERROR"))
                        elif injection == "reader_cancel":
                            reader = native.get("protocol_task")
                            assert reader is not None, (
                                "10-6 DEFECT: the generation has no retained "
                                "reader to cancel")
                            reader.cancel()
                        else:
                            frame = {"identity_drift": {"pid": 4322,
                                                        "birth_ticks": 100},
                                     "protocol_error": None,
                                     "float_identity": {"pid": 4321.0,
                                                        "birth_ticks": 99},
                                     "bool_identity": {"pid": True,
                                                       "birth_ticks": 99}}[injection]
                            if frame is None:
                                # A frame of the protocol whose payload is
                                # broken. The real reader reads it and the
                                # real protocol state refuses it.
                                payload = b"LVWPROTO1 {not a protocol frame}\n"
                            else:
                                payload = ("LVWPROTO1 " + json.dumps(
                                    {"nonce": native.get("nonce"),
                                     "stage": "STOP_REQUESTED",
                                     **frame}) + "\n").encode()
                            stream.feed_data(payload)
                        # The event has to be observed by the real owner
                        # before the acquire continues, and it has to be the
                        # exact event of this variant. A generic latch that
                        # accepts any error or a recorded STOP_REQUESTED
                        # would accept a regression that reads a malformed
                        # identity as an accepted stop.
                        expectation = WAIT_REFUSAL_CONTRACT[
                            (mechanism, injection, True)]
                        for _ in range(400):
                            if _wait_event_observed(native.get("pipe_state"),
                                                    native, expectation):
                                break
                            await asyncio.sleep(0.01)
                        else:
                            raise AssertionError(
                                "CONTROLLED_READER_EVENT_NOT_OBSERVED")
                        held["event"] = _wait_event_facts(native)
                    elif mechanism == "pipe" and injection == "occupied_lease":
                        # The lease of an earlier job is published while the
                        # acquire waits. The acquire must refuse it and it
                        # must never overwrite it.
                        held["lease"] = ("review09-earlier-job",
                                          dict(HEALTHY_SAMPLE))
                        provider._lease = held["lease"]
                    elif injection in ("identity_drift", "protocol_error",
                                     "float_identity", "bool_identity"):
                        # The protocol of the generation contradicts itself
                        # while the acquire waits. The scenario waits for the
                        # real reader to record the error before the acquire
                        # continues. The generation itself is not stopped, so
                        # the contradiction is the only reason of the denial.
                        # The error that the real reader records is the exact
                        # error of this variant and the injected stop is not
                        # accepted as a fact of the protocol.
                        native = runtime._native or {}
                        expectation = WAIT_REFUSAL_CONTRACT[
                            (mechanism, injection, point is not None)]
                        for _ in range(400):
                            if _wait_event_observed(native.get("pipe_state"),
                                                    native, expectation):
                                break
                            await asyncio.sleep(0.02)
                        else:
                            raise AssertionError(
                                "CONTROLLED_PROTOCOL_ERROR_NOT_RECORDED")
                        held["event"] = _wait_event_facts(native)
                    elif injection == "stop_intent":
                        # The stop of the generation begins while the acquire
                        # waits and before the original wrapper answers it.
                        stop_task = asyncio.create_task(runtime.stop())
                        # The intent of the stop is a fact of the generation
                        # and the wrapper has not answered it yet.
                        for _ in range(400):
                            native = runtime._native or {}
                            if native.get("stop_requested"):
                                break
                            await asyncio.sleep(0.01)
                        else:
                            raise AssertionError(
                                "CONTROLLED_STOP_INTENT_NOT_REGISTERED")
                        answered = [row for row in (native.get("pipe_state").records.values()
                                                   if native.get("pipe_state") else {})
                                    if row.get("stage") == "STOP_REQUESTED"]
                        assert not answered, (
                            "10-6 DEFECT: the original wrapper answered the "
                            "stop before the acquire was released")
                        held["event"] = {"stop_requested": True,
                                         "stop_acknowledged": bool(answered)}
                    elif injection == "managed_generation_replacement":
                        # The managed generation of the run is really
                        # replaced: the production runtime stops its own
                        # generation and starts a new managed generation of
                        # its own. The identity of the generation changes
                        # while the acquire waits.
                        # The identity of the admitted managed generation is
                        # read from the real owner before the replacement and
                        # after it, before the acquire is released, so the
                        # two identities can be told apart.
                        held["generation_before"] = runtime.current_generation()
                        await runtime.stop()
                        await runtime.start()
                        for _ in range(400):
                            if runtime.current_generation() is not None:
                                break
                            await asyncio.sleep(0.02)
                        else:
                            raise AssertionError(
                                "CONTROLLED_REPLACEMENT_NOT_ADMITTED")
                        held["generation_after"] = runtime.current_generation()
                        # The new managed generation is owned by the spawn
                        # hook of this runtime, exactly like the first one.
                        # It is never captured a second time here, so the
                        # custody of a generation is never duplicated.
                    else:
                        # The generation of the run changes while the acquire
                        # waits.
                        await runtime.stop()
                        # The identity of the managed generation is read from
                        # the real owner after the stop and before the
                        # acquire is released. The stop of the peer proves
                        # the terminal of the generation, so the runtime owns
                        # no managed generation any more and the identity
                        # after the stop is gone.
                        held["generation_after"] = runtime.current_generation()
                    released.set()
                response = await asyncio.wait_for(task, 60)
                payload = response.json()
                # The jobs of the service are counted and named before and
                # after the entry of the analysis. The proof that the entry
                # created no task is the state of the service itself and
                # never a value that the fixture constructs.
                jobs_after = sorted(app.state.analysis.jobs)
                if not isinstance(payload, dict) or "data" not in payload:
                    # The public analysis was denied before a job existed.
                    # The refusal of the entry of the analyze endpoint is the
                    # real HTTP refusal: the status of the response and the
                    # complete JSON body of the response, with every field
                    # that it carries.
                    return {"status": "denied",
                            "http_status": response.status_code,
                            "payload": payload,
                            "jobs_before": jobs_before,
                            "jobs_after": jobs_after}
                job_id = payload["data"]["id"]
                # The terminal of the job is queried from the public API
                # until the job reaches a terminal state of its own
                # contract. A job that never reaches one is a failure of
                # the node and not a reason to read a state in flight.
                terminal = None
                for _ in range(400):
                    answer = await client.get("/api/v1/jobs/" + job_id)
                    terminal = answer.json()["data"]
                    if terminal.get("status") not in ("queued", "preparing",
                                                       "running", "partial",
                                                       "cancelling"):
                        break
                    await asyncio.sleep(0.02)
                return {"job_id": job_id, **terminal}
        finally:
            # The barrier is always released and the runtime and its peer are
            # always reconciled, also when the scenario fails. The node never
            # depends on an outer kill of the parent process.
            released.set()
            if stop_task is not None and not stop_task.done():
                stop_task.cancel()
                try:
                    await asyncio.wait_for(stop_task, 10)
                except (asyncio.CancelledError, asyncio.TimeoutError, Exception):
                    pass
            if task is not None and not task.done():
                task.cancel()
                try:
                    await asyncio.wait_for(task, 10)
                except (asyncio.CancelledError, asyncio.TimeoutError, Exception):
                    pass
            try:
                await asyncio.wait_for(runtime.close(), 15)
            except (asyncio.TimeoutError, Exception):
                pass
            # Every generation that this driver captured is released here, one
            # by one, with the closure check of the original process, of both
            # reader tasks, of the transport and of every end of its pipes. A
            # generation that cannot be released never skips the generations
            # after it and the failure is reported and never swallowed.
            cleanup_failures = []
            for item in custody:
                try:
                    await _finish_peer(None, custody=item)
                except BaseException as error:  # noqa: BLE001 - it is reported
                    cleanup_failures.append(error)
            if cleanup_failures:
                raise AssertionError("FIXTURE_CLEANUP_FAILED:" + "; ".join(
                    repr(error) for error in cleanup_failures))

    terminal = asyncio.run(scenario())
    pipe = held.get("pipe_state")
    return {"provider": provider, "sent": sent, "terminal": terminal,
            "original_lease": held["lease"],
            "protocol_errors": list(getattr(pipe, "errors", []) or []),
            "ledger": tmp_path / "provider.jsonl",
            "admission_log": list(admission_log),
            "acquire_refusal": dict(acquire_refusal),
            "event": held.get("event"),
            "generation_before": held.get("generation_before"),
            "generation_after": held.get("generation_after"),
            "verdict_before": held.get("verdict_before"),
            "variant": injection,
            "mechanism": mechanism,
            "point": point}


def _assert_no_lease_published(result, point):
    """The lease of the analysis is never published and the model never sent.

    A lease that was already published is never overwritten: it stays the
    very lease it was.
    """
    provider = result["provider"]
    original = result.get("original_lease")
    if original is None:
        assert provider._lease is None, (
            "09-5 DEFECT: the public analysis published a lease although the "
            "generation of the run changed during its awaited " + point)
    else:
        # The lease of the earlier job keeps its identity and not only its
        # value: the very object that was published is still published.
        assert provider._lease is original, (
            "09-5 DEFECT: the public analysis overwrote the lease of an "
            "earlier job although it was still published: "
            + str(provider._lease))
    assert result["sent"] == [], (
        "09-5 DEFECT: the public analysis sent the model although the "
        "generation of the run changed during its awaited " + point)
    ledger_path = result["ledger"]
    ledger_text = ledger_path.read_text() if ledger_path.exists() else ""
    assert "lease_acquired" not in ledger_text, (
        "09-5 DEFECT: the provider recorded a lease although the generation "
        "of the run changed during its awaited " + point)
    assert result["terminal"].get("status") in {"failed", "denied"}, (
        "09-5 DEFECT: the public analysis did not end in a failed job: "
        + str(result["terminal"]))
    # The negative side effects are not a proof of the refusal. The refusal
    # itself is the one of the variant, with its own phase, its own owner and
    # its own predicate.
    _assert_wait_refusal(result, result["variant"])
    # The refusal of the owner is not the public result. The public result
    # is what the client of the real API sees, and it is the one of the
    # variant.
    _assert_public_result(result, result["variant"])


def _assert_public_result(result, variant):
    """The public result of the public wait is the one of its variant.

    A failed job, a denied response and a model that is never sent are not a
    proof of a refusal, and a failed job is never a substitute for the
    refusal of the entry of the analyze endpoint. The public result is the
    real HTTP refusal of that entry when the refusal happens before the job
    exists, and the real terminal of the job when the refusal happens with
    a job.
    """
    contract = WAIT_PUBLIC_RESULT[
        (result["mechanism"], result["variant"], result["point"] is not None)]
    terminal = result["terminal"]
    if contract["public"] == "http_refusal":
        # The body of the response is the body of the production, with every
        # field that it carries, and it is validated in one pass against the
        # Error object of the public contract of the product: the required
        # keys, the allowed keys and their types. A field that the contract
        # does not allow, a data or a job id or an id of its own, fails the
        # validation of the contract.
        from test_contract import validate_response
        validate_response("/api/v1/jobs/analyze", "post",
                          str(terminal.get("http_status")),
                          terminal.get("payload"))
        # The entry of the analyze endpoint refused the analysis with the
        # real refusal of the owner: the status, the code, the message of
        # the owner and the details of the owner.
        assert terminal.get("http_status") == contract["http_status"], (
            "09-5 DEFECT: the public analysis of the variant " + variant
            + " was refused with another status than the one of its "
            "contract: " + str(terminal))
        error = terminal["payload"]["error"]
        assert error["code"] == contract["error_code"], (
            "09-5 DEFECT: the public analysis of the variant " + variant
            + " was refused with another code than the one of its "
            "contract: " + str(error))
        assert error["message"] == contract["error_message"], (
            "09-5 DEFECT: the public analysis of the variant " + variant
            + " was refused with another message than the one of the owner: "
            + str(error))
        if contract["error_reason"] is None:
            # The branch of the guard that refuses the lease of an earlier
            # job raises without details, and the details are exactly that
            # empty object.
            assert error["details"] == {}, (
                "09-5 DEFECT: the public analysis of the variant " + variant
                + " was refused with other details than the empty object of "
                "the owner: " + str(error))
        else:
            assert error["details"] == {"reason": contract["error_reason"]}, (
                "09-5 DEFECT: the public analysis of the variant " + variant
                + " was refused with other details than the reason object of "
                "the owner: " + str(error))
        # The proof that the entry created no task is the state of the
        # service itself: the jobs of the service are the same before and
        # after the entry, in their names and in their number.
        assert terminal.get("jobs_before") == terminal.get("jobs_after"), (
            "09-5 DEFECT: the entry of the analysis of the variant " + variant
            + " created a task although it refused the analysis: "
            + str(terminal.get("jobs_before")) + " -> "
            + str(terminal.get("jobs_after")))
        assert len(terminal.get("jobs_after") or []) == len(
            terminal.get("jobs_before") or []), (
            "09-5 DEFECT: the number of the jobs of the service changed "
            "during the entry of the variant " + variant + ": "
            + str(terminal.get("jobs_before")) + " -> "
            + str(terminal.get("jobs_after")))
        return terminal
    # The job exists and its terminal is the real terminal of that job: the
    # status, the error code and the resource state of the job.
    assert terminal.get("job_id") is not None, (
        "09-5 DEFECT: the public analysis of the variant " + variant
        + " has no job to read the terminal of: " + str(terminal))
    assert terminal.get("status") == contract["job_status"], (
        "09-5 DEFECT: the public analysis of the variant " + variant
        + " ended in another status than the one of its contract: "
        + str(terminal))
    assert terminal.get("error_code") == contract["job_error_code"], (
        "09-5 DEFECT: the public analysis of the variant " + variant
        + " ended in another error code than the one of its contract: "
        + str(terminal))
    assert terminal.get("resource_state") == contract["job_resource_state"], (
        "09-5 DEFECT: the public analysis of the variant " + variant
        + " ended in another resource state than the one of its contract: "
        + str(terminal))
    return terminal


def _assert_wait_refusal(result, variant):
    """The refusal of the public wait is the refusal of its own variant.

    A failed job, a denied response and a model that is never sent are not a
    proof of a refusal: they are the same for every variant. The phase, the
    owner and the predicate of the refusal are the ones of the contract of
    the variant, and they are read at the decision boundary of the real
    owner, before the aftercare of the fixture.
    """
    contract = WAIT_REFUSAL_CONTRACT[
        (result["mechanism"], result["variant"], result["point"] is not None)]
    log = result["admission_log"]
    if contract["source"] == "guard":
        refusals = [entry for entry in log
                    if entry["phase"] == contract["phase"]
                    and entry["outcome"] == "refused"]
        assert len(refusals) == 1, (
            "09-5 DEFECT: the real admission guard of the public analysis "
            "refused " + str(len(refusals)) + " times at the phase "
            + contract["phase"] + " and the variant is " + variant + ": "
            + str(log))
        refusal = refusals[0]
        if "reason" in contract:
            assert refusal.get("reason") == contract["reason"], (
                "09-5 DEFECT: the public analysis of the variant " + variant
                + " was refused for another reason than the one of its "
                "contract: " + str(refusal))
        if "code" in contract:
            assert refusal.get("code") == contract["code"], (
                "09-5 DEFECT: the public analysis of the variant " + variant
                + " was refused with another code than the one of its "
                "contract: " + str(refusal))
        if "stop_acknowledged" in contract:
            assert refusal.get("stop_acknowledged") is False, (
                "09-5 DEFECT: the original wrapper answered the stop before "
                "the admission of the variant " + variant + " decided: "
                + str(refusal))
            assert refusal.get("stop_requested") is True, (
                "09-5 DEFECT: the intent of the stop was not registered when "
                "the admission of the variant " + variant + " decided: "
                + str(refusal))
        if "reader_state" in contract:
            assert refusal.get("reader_state") == contract["reader_state"], (
                "09-5 DEFECT: the retained reader of the variant " + variant
                + " was not in the state of its contract when the admission "
                "decided: " + str(refusal))
        if "protocol_error" in contract:
            assert contract["protocol_error"] in (refusal.get("errors") or []), (
                "09-5 DEFECT: the real retained reader did not record the "
                "error of the variant " + variant + ": " + str(refusal))
            if contract.get("stop_accepted") is False:
                assert "STOP_REQUESTED" not in (refusal.get("records") or []), (
                    "09-5 DEFECT: the injected stop of the variant " + variant
                    + " was accepted as a fact of the protocol although its "
                    "identity is malformed: " + str(refusal))
        return refusal
    # The provider itself refused the acquire: the managed generation of the
    # run changed while the acquire was waiting.
    evaluations = [entry for entry in log
                   if entry["phase"] == contract["phase"]]
    assert len(evaluations) == 1, (
        "09-5 DEFECT: the real admission guard of the public analysis did "
        "not run exactly once at the phase " + contract["phase"]
        + " for the variant " + variant + ": " + str(log))
    assert evaluations[0]["outcome"] == "admitted", (
        "09-5 DEFECT: the admission guard refused the variant " + variant
        + " although its own contract is the refusal of the provider: "
        + str(evaluations[0]))
    refusal = result["acquire_refusal"]
    assert refusal.get("code") == contract["code"], (
        "09-5 DEFECT: the provider refused the variant " + variant
        + " with another code than the one of its contract: "
        + str(refusal))
    assert refusal.get("message") == contract["message"], (
        "09-5 DEFECT: the provider refused the variant " + variant
        + " with another message than the one of its contract: "
        + str(refusal))
    before = result.get("generation_before")
    after = result.get("generation_after")
    # The generation before the event was an admitted managed generation of
    # this round.
    assert before is not None, (
        "09-5 DEFECT: the managed generation of the variant " + variant
        + " was not an admitted managed identity before the event: "
        + str(before))
    verdict = result.get("verdict_before") or {}
    assert verdict.get("admitted") is True, (
        "09-5 DEFECT: the managed generation of the variant " + variant
        + " was not admitted before the event: " + str(verdict))
    if contract.get("generation_reconciled"):
        # The stop of the peer proved the terminal of the generation, so the
        # runtime owns no managed generation of this round any more. The
        # admission of the guard admits that external scope and the refusal
        # is the one of the provider.
        assert after is None, (
            "09-5 DEFECT: the managed generation of the variant " + variant
            + " was not reconciled by its stop: " + str(after))
        assert evaluations[0].get("managed") is False, (
            "09-5 DEFECT: the runtime still owned a managed generation of "
            "this round when the admission of the variant " + variant
            + " decided: " + str(evaluations[0]))
        assert evaluations[0].get("identity") is None, (
            "09-5 DEFECT: the runtime still carried an identity of a managed "
            "generation when the admission of the variant " + variant
            + " decided: " + str(evaluations[0]))
        return refusal
    # The managed generation was replaced: there are two different admitted
    # managed identities, the one before the event and the one after it.
    assert after is not None, (
        "09-5 DEFECT: the managed generation of the variant " + variant
        + " was not admitted after the replacement: "
        + str(before) + " -> " + str(after))
    assert before != after, (
        "09-5 DEFECT: the managed generation of the variant " + variant
        + " was not really replaced: " + str(before))
    return refusal


def test_09_5_the_public_analysis_never_publishes_a_lease_while_the_generation_changes(
        tmp_path, monkeypatch, png_bytes):
    """The public analysis never publishes a lease while the generation changes.

    The acquire is held at its awaited inventory while the generation of the
    run is replaced, and the lease may never be published and the model may
    never be sent.
    """
    result = _public_analysis_race(tmp_path, monkeypatch, png_bytes,
                                   point="inventory")
    _assert_no_lease_published(result, "inventory")


def test_09_5_the_public_analysis_never_publishes_a_lease_while_the_generation_changes_at_the_snapshot(
        tmp_path, monkeypatch, png_bytes):
    """The public analysis never publishes a lease at its awaited snapshot.

    The acquire is held at the awaited snapshot of the resources while the
    generation of the run is replaced. The lease may never be published and
    the model may never be sent.
    """
    result = _public_analysis_race(tmp_path, monkeypatch, png_bytes,
                                   point="snapshot")
    _assert_no_lease_published(result, "snapshot")


# --------------------------------------------------------------------------
# 10 · the concentrated correction 06 of the same packet
#
# 09-1 every frame that carries an identity must agree with the identity the
#       job frame bound, and the contradiction is never washed away by a
#       later terminal;
# 09-2 a vanished generation root is missing evidence and never an owned
#       cleanup, and the NTFS audit reads the very same Windows root as the
#       native owner and validates every kind of access rule;
# 09-3 the seven tools share one selection rule, the cumulative ledger
#       carries the defaults the unchanged authority relies on, and the raw
#       package root of an entry is refused when it is an alias;
# 09-5 the production run, the claim, the admission and the public analysis
#       are driven with the real owners and every negative reaches its own
#       predicate.
# --------------------------------------------------------------------------

@pytest.mark.parametrize("drift", ["pid", "birth", "half"])
def test_10_1_a_later_frame_that_contradicts_the_bound_identity_is_a_protocol_error(drift):
    """Every frame that carries an identity must agree with the bound one.

    The comparison is not limited to the listener and the terminal frame. A
    contradiction is a protocol error and a later valid terminal never
    washes it away.
    """
    owner, reason = _protocol_owner()
    assert owner is not None, (
        "10-1 DEFECT: the native platform adapter has no pipe protocol state; "
        "the identity of the original process cannot be bound to the frames. ("
        + str(reason) + ")")
    state_class, encode_frame = owner
    state = state_class("n")
    state.feed_line(encode_frame("ROOT_READY", "n"))
    state.feed_line(encode_frame("JOB_STARTED", "n", pid=7, birth_ticks=9))
    state.feed_line(encode_frame("LISTENING", "n", pid=7, birth_ticks=9))
    assert state.errors == [], (
        "10-1 DEFECT: the frames of a healthy generation were refused: "
        + str(state.errors))
    if drift == "pid":
        state.feed_line(encode_frame("STOP_REQUESTED", "n", pid=8, birth_ticks=9))
        expected = "PROTOCOL_IDENTITY_MISMATCH"
    elif drift == "birth":
        state.feed_line(encode_frame("STOP_REQUESTED", "n", pid=7, birth_ticks=10))
        expected = "PROTOCOL_IDENTITY_MISMATCH"
    else:
        state.feed_line(encode_frame("STOP_REQUESTED", "n", pid=7))
        expected = "PROTOCOL_IDENTITY_MALFORMED"
    assert state.errors == [expected], (
        "10-1 DEFECT: a frame that contradicts the identity bound to the "
        "generation was accepted: " + str(state.errors))
    # The contradiction is never washed away by a later valid terminal.
    state.feed_line(encode_frame("JOB_EXITED", "n", job_empty=True, pid=7, birth_ticks=9))
    assert state.errors == [expected], (
        "10-1 DEFECT: a later valid terminal washed the contradiction away: "
        + str(state.errors))
    assert state.ready() is False
    assert state.terminal() is None


def test_10_1_the_fieldless_stop_frame_stays_a_legal_frame():
    """The original stop frame carries no identity and it stays legal."""
    owner, reason = _protocol_owner()
    assert owner is not None, (
        "10-1 DEFECT: the native platform adapter has no pipe protocol state; "
        "the legal stop frame cannot be proven. (" + str(reason) + ")")
    state_class, encode_frame = owner
    state = state_class("n")
    state.feed_line(encode_frame("ROOT_READY", "n"))
    state.feed_line(encode_frame("JOB_STARTED", "n", pid=7, birth_ticks=9))
    state.feed_line(encode_frame("LISTENING", "n", pid=7, birth_ticks=9))
    state.feed_line(encode_frame("STOP_REQUESTED", "n"))
    assert state.errors == [], (
        "10-1 DEFECT: the legal stop frame without an identity was refused: "
        + str(state.errors))
    assert state.ok() is True


def test_10_2_the_audit_of_an_ntfs_root_refuses_any_other_access_rule():
    """The audit records every kind of access rule and it refuses the others.

    The privacy of a root is never announced after the rules that are not an
    allow were filtered away. The real probe is not executed here: the very
    same predicate of the audit is exercised with the answer of the probe.
    """
    profile, reason = _next_profile()
    assert profile is not None, (
        "10-2 DEFECT: no next cleanup profile entry point; the audit of the "
        "private root cannot be proven. (" + str(reason) + ")")
    row = {"privacy": "ntfs_acl", "owner_sid": "S-1-5-21", "dacl_protected": True,
           "allowed_sids": ["S-1-5-21", "S-1-5-18"], "other_rule_sids": [],
           "no_other_ace": True, "reparse": False,
           "current_sid": "S-1-5-21", "system_sid": "S-1-5-18",
           "owner_is_current_user": True,
           "allowed_are_current_and_system": True}
    assert profile.ntfs_acl_proven(row) is True, (
        "10-2 DEFECT: the audit refused a private NTFS root that carries its "
        "own proven access control facts")
    # The proof of a generation needs the identity of the original root. An
    # NTFS root that carries only an owner and an access control list stays
    # unknown and never pretends to be the proof of the original root.
    assert profile.root_facts_proven({"root_identity": row,
                                      "prior_identity": row}) is False, (
        "10-2 DEFECT: the audit accepted a private NTFS root that carries no "
        "stable identity of the original root")
    denied = dict(row)
    denied["other_rule_sids"] = ["S-1-1-0"]
    denied["no_other_ace"] = False
    assert profile.ntfs_acl_proven(denied) is False, (
        "10-2 DEFECT: the audit accepted a private NTFS root that carries an "
        "access rule that is not an allow")
    allowed = dict(row)
    allowed["allowed_sids"] = ["S-1-5-21", "S-1-1-0"]
    allowed["allowed_are_current_and_system"] = False
    assert profile.ntfs_acl_proven(allowed) is False, (
        "10-2 DEFECT: the audit accepted a private NTFS root that allows an "
        "identity that is neither the current user nor SYSTEM")


WSL_ROOT = "/mnt/c/Windows/Temp/lvw-root"
WINDOWS_ROOT = "C:\\Windows\\Temp\\lvw-root"
# The leaf of the root is never handed to the converter of the host: the
# conversion of a path that exists resolves a junction of that path and it
# would hand the target of the link to the Windows probe. The converter is
# therefore asked for the parent of the root alone.
WSL_PARENT = "/mnt/c/Windows/Temp"
WINDOWS_PARENT = "C:\\Windows\\Temp"
# The known mount rule of this machine. The profile reads it from the mount
# table of the host and the nodes supply a local text fixture of that table,
# because the isolated copy of the baseline has no Windows drive mounted.
WSL_MOUNT_POINT = "/mnt/c"
WSL_MOUNT_PREFIX = "C:\\"
# The mount table of this machine as it was observed, with the drive of the
# Windows file system and the other mounts of the host.
OBSERVED_MOUNTS = "\n".join([
    "none /mnt/wsl tmpfs rw,relatime 0 0",
    "C:\\134 /mnt/c 9p rw,noatime,aname=drvfs;path=C:\\;uid=1000;gid=1000;"
    "symlinkroot=/mnt/,cache=0x5,access=client,msize=65536,trans=fd,rfd=6,wfd=6 0 0",
    "tmpfs /run tmpfs rw,nosuid,nodev,mode=755 0 0",
])
# A mount of another driver over the parent of the root, and one over the
# leaf of the root itself. The effective mount of the path is the most
# specific one and it is never the drive underneath it.
UNSUPPORTED_PARENT_MOUNT = "none /mnt/c/Windows/Temp 9p rw,aname=other;path=other 0 0"
UNSUPPORTED_LEAF_MOUNT = "none /mnt/c/Windows/Temp/lvw-root 9p rw,aname=other;path=other 0 0"
# Two mounts of the same point with two different rules.
AMBIGUOUS_MOUNTS = ("C:\\134 /mnt/c/Windows/Temp 9p rw,aname=drvfs;path=C:\\ 0 0\n"
                     "D:\\134 /mnt/c/Windows/Temp 9p rw,aname=drvfs;path=D:\\ 0 0")
# The lines of the mount table that the rule of this machine refuses. Every
# one of them covers the parent and the leaf of the root, so the refusal is
# the rule of the line alone and never a difference of coverage.
UNSUPPORTED_DRIVE_LINES = {
    "a_lookalike_driver": "C:\\134 /mnt/c/Windows 9p rw,aname=drvfs-other;path=C:\\ 0 0",
    "another_file_system": "C:\\134 /mnt/c/Windows ext4 rw,aname=drvfs;path=C:\\ 0 0",
    "no_aname_configuration": "C:\\134 /mnt/c/Windows 9p rw,cache=0x5 0 0",
    "two_aname_configurations": "C:\\134 /mnt/c/Windows 9p rw,aname=drvfs;path=C:\\;aname=other 0 0",
    "an_aname_that_is_not_the_first_token": "C:\\134 /mnt/c/Windows 9p rw,uid=1000;aname=drvfs;path=C:\\ 0 0",
    "a_missing_path": "C:\\134 /mnt/c/Windows 9p rw,aname=drvfs;uid=1000 0 0",
    "two_paths": "C:\\134 /mnt/c/Windows 9p rw,aname=drvfs;path=C:\\;path=D:\\ 0 0",
    "an_empty_path": "C:\\134 /mnt/c/Windows 9p rw,aname=drvfs;path= 0 0",
    "a_network_path": "C:\\134 /mnt/c/Windows 9p rw,aname=drvfs;path=\\\\server\\share 0 0",
    "a_relative_path": "C:\\134 /mnt/c/Windows 9p rw,aname=drvfs;path=relative 0 0",
}
# The junction of the round and the target that it points at. The leaf of
# the junction keeps its own name and the target is a different directory.
WSL_TARGET = "/mnt/c/Windows/Temp/lvw-target"
WINDOWS_TARGET = "C:\\Windows\\Temp\\lvw-target"


class _CompletedProbe:
    """The recorded answer of the access rules of one directory."""

    returncode = 0
    stdout = json.dumps({"owner": "S-1-5-21", "protected": True,
                          "rules": [{"identity": "S-1-5-21", "type": "Allow"}],
                          "reparse": False, "current_sid": "S-1-5-21",
                          "system_sid": "S-1-5-18"}) + "\n"


class _AnsweredProbe:
    """The recorded answer of the host for one Windows probe."""

    returncode = 0

    def __init__(self, text):
        self.stdout = text


def _probe_answers(mapping=WINDOWS_PARENT, mapping_error=None, calls=None, answer=None):
    """The two answers of the host, separately and with the exact argv.

    The conversion of the path of the native owner and the probe of the
    access rules of the audit are two different external commands. Only
    those two are answered and any other command is refused and exposed.

    The conversion is asked for the parent of the root alone, because the
    conversion of a path that exists resolves a junction of that path and
    it would hand the target of the link to the Windows probe.

    The recorded answer of the Windows probe is optional. The 10-2 nodes
    keep the answer that carries the access control facts only and the 11-1
    nodes answer the same probe with the native identity of the directory.
    """
    import subprocess

    def fake_check_output(command, *args, **kwargs):
        if calls is not None:
            calls.append(("check_output", list(command)))
        if list(command[:2]) != ["wslpath", "-w"]:
            raise AssertionError("UNEXPECTED_CONVERSION:" + repr(command))
        if mapping_error is not None:
            raise mapping_error
        return mapping + "\n"

    def fake_run(command, *args, **kwargs):
        if calls is not None:
            calls.append(("run", list(command)))
        if not Path(command[0]).name.lower().startswith("powershell"):
            raise AssertionError("UNEXPECTED_COMMAND:" + repr(command))
        if answer is None:
            return _CompletedProbe()
        return _AnsweredProbe(answer)

    return fake_check_output, fake_run


def _mount_table(profile, text):
    """The mount table that the real parser of the profile reads.

    The rule is read from the table of the host. The nodes supply a local
    text fixture and the real parser of the profile answers from it: the
    nodes never mock the rule that the parser answers. The original reader
    is returned and it is put back by the caller.
    """
    original = profile._ntfs_mount_table
    profile._ntfs_mount_table = lambda: text
    return original


def test_10_2_the_audit_of_an_ntfs_root_reads_the_windows_path_of_the_native_owner():
    """The audit maps the path with the very rule of the native owner.

    The native owner converts the path of the root before it opens it. The
    audit reads the very same Windows root and never another pathname. The
    two external answers of the host are simulated separately: the conversion
    of the path and the access rules of the directory. The real conversion
    of the native owner and the real audit of the profile execute.

    The conversion is asked for the parent of the root alone and the leaf
    of the root is preserved by it, because the conversion of a path that
    exists resolves a junction of that path. The mount table of the host is
    supplied as a local text fixture, because the isolated copy of the
    baseline has no Windows drive mounted.
    """
    import subprocess
    profile, reason = _next_profile()
    assert profile is not None, (
        "10-2 DEFECT: no next cleanup profile entry point; the audit of the "
        "private root cannot be proven. (" + str(reason) + ")")
    calls = []
    fake_check_output, fake_run = _probe_answers(calls=calls)
    real_check_output = subprocess.check_output
    real_run = subprocess.run
    original_mount = _mount_table(profile, OBSERVED_MOUNTS)
    subprocess.check_output = fake_check_output
    subprocess.run = fake_run
    try:
        facts = profile.ntfs_root_facts(Path(WSL_ROOT))
    finally:
        subprocess.check_output = real_check_output
        subprocess.run = real_run
        profile._ntfs_mount_table = original_mount
    assert facts is not None, (
        "10-2 DEFECT: the audit of a private NTFS root answered no facts at "
        "all for a path that the native owner maps")
    # The native owner received the WSL path of the parent of the root and
    # its own conversion answered the Windows path of that parent.
    assert [kind for kind, _ in calls] == ["check_output", "run"], calls
    assert calls[0][1][2] == WSL_PARENT, calls[0]
    # The audit opened the very same root that the native owner created.
    script = calls[1][1][-1]
    assert ("$p='" + WINDOWS_ROOT + "'") in script, script
    assert facts.get("no_other_ace") is True, facts
    # The path that the Windows probe really received is a diagnostic of
    # the collection of this root.
    assert facts.get("probe_path") == WINDOWS_ROOT, facts


def test_10_2_a_path_that_the_host_cannot_map_leaves_the_audit_unknown():
    """A root that the host cannot map is unknown and never a proof."""
    import subprocess
    profile, reason = _next_profile()
    assert profile is not None, (
        "10-2 DEFECT: no next cleanup profile entry point; the audit of the "
        "private root cannot be proven. (" + str(reason) + ")")
    calls = []
    fake_check_output, fake_run = _probe_answers(
        mapping_error=OSError("CONTROLLED_MAPPING_FAILED"), calls=calls)
    real_check_output = subprocess.check_output
    real_run = subprocess.run
    subprocess.check_output = fake_check_output
    subprocess.run = fake_run
    try:
        facts = profile.ntfs_root_facts(Path(WSL_ROOT))
    finally:
        subprocess.check_output = real_check_output
        subprocess.run = real_run
    assert facts is None, (
        "10-2 DEFECT: the audit answered facts for a root that the host "
        "cannot map: " + str(facts))
    assert [kind for kind, _ in calls] == ["check_output"], calls


# --------------------------------------------------------------------------
# The stable identity of a real NTFS root. The identity is observed by the
# production probe of the profile through a native file handle of the
# Windows host and it is compared with the identity that the capture of the
# same run observed. The recorded answers of the host are simulated at the
# very same boundary as the 10-2 nodes do and every predicate that decides
# is a production predicate of the profile.
# --------------------------------------------------------------------------

IDENTITY_VOLUME = "305419896"
IDENTITY_FILE_INDEX = "0000000200000015"
IDENTITY_ATTRIBUTES = "16"
IDENTITY_DEFAULT = object()
IDENTITY_ABSENT = object()


def _identity_record(volume=IDENTITY_VOLUME, file_index=IDENTITY_FILE_INDEX,
                     attributes=IDENTITY_ATTRIBUTES):
    """The one answer of a native handle, in the shape of the real probe."""
    return "OK:" + volume + ":" + file_index + ":" + attributes


def _identity_answer(before=IDENTITY_DEFAULT, after=IDENTITY_DEFAULT, **overrides):
    """The recorded answer of the host for the probe of one NTFS root.

    The answer carries the access control facts and the two native reads
    that bracket them. A field that is absent from the recorded answer is
    a field that the host did not report at all.
    """
    row = {"owner": "S-1-5-21", "protected": True,
           "rules": [{"identity": "S-1-5-21", "type": "Allow"},
                     {"identity": "S-1-5-18", "type": "Allow"}],
           "reparse": False, "current_sid": "S-1-5-21",
           "system_sid": "S-1-5-18"}
    if before is IDENTITY_DEFAULT:
        row["identity_before"] = _identity_record()
    elif before is not IDENTITY_ABSENT:
        row["identity_before"] = before
    if after is IDENTITY_DEFAULT:
        row["identity_after"] = _identity_record()
    elif after is not IDENTITY_ABSENT:
        row["identity_after"] = after
    for key, value in overrides.items():
        if value is IDENTITY_ABSENT:
            row.pop(key, None)
        else:
            row[key] = value
    return json.dumps(row)


def _probe_facts(profile, answer, calls=None, mapping=None, mapping_error=None,
                 mounts=OBSERVED_MOUNTS, root=WSL_ROOT):
    """The facts that the production probe reads from the recorded host.

    The conversion of the path and the Windows probe are the two external
    commands of the audit and only those two are answered. The mount table
    of the host is supplied as a local text fixture, because the isolated
    copy of the baseline has no Windows drive mounted: the real parser of
    the profile answers from that text.
    """
    import subprocess
    fake_check_output, fake_run = _probe_answers(
        mapping=WINDOWS_PARENT if mapping is None else mapping,
        mapping_error=mapping_error, calls=calls, answer=answer)
    real_check_output = subprocess.check_output
    real_run = subprocess.run
    original_mount = _mount_table(profile, mounts)
    subprocess.check_output = fake_check_output
    subprocess.run = fake_run
    try:
        return profile.ntfs_root_facts(Path(root))
    finally:
        subprocess.check_output = real_check_output
        subprocess.run = real_run
        profile._ntfs_mount_table = original_mount


def test_11_1_the_capture_and_the_final_observation_prove_the_same_ntfs_root():
    """The identity of the native handle proves the root of the capture.

    The capture and the final observation are two answers of the very same
    production probe and they carry the very same volume and the very same
    file identity. The identity is the one of the directory that the native
    handle held and never a path, a device and inode of a Linux view of it
    or a nonce.
    """
    profile, reason = _next_profile()
    assert profile is not None, (
        "11-1 DEFECT: no next cleanup profile entry point; the identity of a "
        "private NTFS root cannot be proven. (" + str(reason) + ")")
    capture = _probe_facts(profile, _identity_answer())
    final = _probe_facts(profile, _identity_answer())
    assert capture is not None and final is not None, (
        "11-1 DEFECT: the audit answered no facts of the private NTFS root "
        "of the capture: " + str(capture))
    assert capture["stable_identity"] == [305419896, 0x200000015], capture
    assert capture["stable_identity_status"] == "observed", capture
    assert final["stable_identity"] == capture["stable_identity"], final
    row = {"root_identity": final, "prior_identity": capture}
    assert profile.root_facts_proven(row) is True, (
        "11-1 DEFECT: the audit refused a private NTFS root whose capture and "
        "whose final observation carry the very same native identity: "
        + str(row))


def test_11_1_a_root_on_another_volume_is_never_the_root_of_the_capture():
    """Another volume is another root and the gap is named."""
    profile, reason = _next_profile()
    assert profile is not None, (
        "11-1 DEFECT: no next cleanup profile entry point; the identity of a "
        "private NTFS root cannot be proven. (" + str(reason) + ")")
    capture = _probe_facts(profile, _identity_answer())
    final = _probe_facts(profile, _identity_answer(before=_identity_record(volume="3735928559"),
                                                    after=_identity_record(volume="3735928559")))
    row = {"root_identity": final, "prior_identity": capture}
    assert profile.root_facts_proven(row) is False, (
        "11-1 DEFECT: the audit accepted a private NTFS root whose final "
        "observation came from another volume: " + str(row))
    assert profile.root_evidence_reason(row) == "NTFS_VOLUME_IDENTITY_MISMATCH", (
        "11-1 DEFECT: the audit did not name the volume of the final "
        "observation: " + str(profile.root_evidence_reason(row)))


def test_11_1_a_root_with_another_file_identity_is_never_the_root_of_the_capture():
    """Another file identity is another root and the gap is named.

    The directory at the path was replaced by another one. The gap is a
    mismatch of the file identity and it is never named as a removal.
    """
    profile, reason = _next_profile()
    assert profile is not None, (
        "11-1 DEFECT: no next cleanup profile entry point; the identity of a "
        "private NTFS root cannot be proven. (" + str(reason) + ")")
    capture = _probe_facts(profile, _identity_answer())
    final = _probe_facts(profile, _identity_answer(
        before=_identity_record(file_index="0000000200000099"),
        after=_identity_record(file_index="0000000200000099")))
    row = {"root_identity": final, "prior_identity": capture}
    assert profile.root_facts_proven(row) is False, (
        "11-1 DEFECT: the audit accepted a private NTFS root whose final "
        "observation held another file identity: " + str(row))
    reason_text = profile.root_evidence_reason(row)
    assert reason_text == "NTFS_FILE_IDENTITY_MISMATCH", (
        "11-1 DEFECT: the audit did not name the file identity of the final "
        "observation: " + str(reason_text))
    assert "REMOV" not in reason_text and "DELET" not in reason_text, (
        "11-1 DEFECT: the audit named a replaced root as a removal: "
        + str(reason_text))


@pytest.mark.parametrize("broken", [
    "no_identity_field", "an_open_error", "an_unavailable_probe", "an_exception",
    "a_wrong_arity", "another_wrong_arity", "a_wrong_volume", "a_wrong_index",
    "a_wrong_attribute", "an_empty_answer", "a_not_a_string"])
def test_11_1_a_probe_that_cannot_answer_the_identity_leaves_the_root_unknown(broken):
    """A native identity that the host did not really report is unknown.

    The access control facts survive the missing identity, but the proof of
    a generation needs the identity of the original root and the run keeps
    its whole reservation until a real identity exists.
    """
    profile, reason = _next_profile()
    assert profile is not None, (
        "11-1 DEFECT: no next cleanup profile entry point; the identity of a "
        "private NTFS root cannot be proven. (" + str(reason) + ")")
    answers = {
        "no_identity_field": _identity_answer(before=IDENTITY_ABSENT, after=IDENTITY_ABSENT),
        "an_open_error": _identity_answer(before="ERR_OPEN:32", after="ERR_OPEN:32"),
        "an_unavailable_probe": _identity_answer(before="ERR_PROBE_UNAVAILABLE",
                                                 after="ERR_PROBE_UNAVAILABLE"),
        "an_exception": _identity_answer(before="ERR_EXCEPTION", after="ERR_EXCEPTION"),
        "a_wrong_arity": _identity_answer(before="OK:1:2", after="OK:1:2"),
        "another_wrong_arity": _identity_answer(before="OK:1:2:3:4",
                                                after="OK:1:2:3:4"),
        "a_wrong_volume": _identity_answer(before=_identity_record(volume="not_a_number"),
                                            after=_identity_record(volume="not_a_number")),
        "a_wrong_index": _identity_answer(before=_identity_record(file_index="not_hex"),
                                          after=_identity_record(file_index="not_hex")),
        "a_wrong_attribute": _identity_answer(before=_identity_record(attributes="not_hex"),
                                               after=_identity_record(attributes="not_hex")),
        "an_empty_answer": _identity_answer(before="", after=""),
        "a_not_a_string": _identity_answer(before=5, after=5),
    }
    capture = _probe_facts(profile, answers[broken])
    assert capture is not None, (
        "11-1 DEFECT: the audit answered no facts at all of a private NTFS "
        "root whose access control facts were reported: " + str(capture))
    assert capture["stable_identity"] is None, (
        "11-1 DEFECT: the audit accepted an identity that the host never "
        "reported: " + str(capture))
    assert capture["stable_identity_status"] == "unavailable", capture
    row = {"root_identity": capture, "prior_identity": capture}
    assert profile.root_facts_proven(row) is False, (
        "11-1 DEFECT: the audit accepted a private NTFS root without the "
        "identity of the original root: " + str(row))
    assert profile.root_evidence_reason(row) == "NTFS_STABLE_IDENTITY_MISSING", (
        "11-1 DEFECT: the audit did not name the missing identity of the "
        "root: " + str(profile.root_evidence_reason(row)))


@pytest.mark.parametrize("broken", [
    "float_volume", "boolean_volume", "three_parts", "a_string", "a_text_part"])
def test_11_1_a_malformed_stable_identity_is_never_an_identity(broken):
    """A typed identity that is not two exact integers is unknown.

    A float, a boolean, a pair of another length, a string and a text part
    never compare equal to a real identity and none of them ever proves a
    generation.
    """
    profile, reason = _next_profile()
    assert profile is not None, (
        "11-1 DEFECT: no next cleanup profile entry point; the identity of a "
        "private NTFS root cannot be proven. (" + str(reason) + ")")
    identities = {"float_volume": [1.5, 2], "boolean_volume": [True, 2],
                  "three_parts": [1, 2, 3], "a_string": "1:2",
                  "a_text_part": [1, "2"]}
    facts = _probe_facts(profile, _identity_answer())
    assert facts is not None, (
        "11-1 DEFECT: the audit answered no facts of a private NTFS root: "
        + str(facts))
    broken_facts = dict(facts)
    broken_facts["stable_identity"] = identities[broken]
    row = {"root_identity": broken_facts, "prior_identity": facts}
    assert profile.root_facts_proven(row) is False, (
        "11-1 DEFECT: the audit accepted a malformed identity of the root: "
        + str(row))
    assert profile.root_evidence_reason(row) == "NTFS_STABLE_IDENTITY_MALFORMED", (
        "11-1 DEFECT: the audit did not name the malformed identity of the "
        "root: " + str(profile.root_evidence_reason(row)))


def test_11_1_the_access_control_still_refuses_a_root_with_a_matching_identity():
    """The identity of the handle never lowers the access control duty.

    A root whose access control carries another kind of rule is refused
    although the identity of the native handle is the very same one.
    """
    profile, reason = _next_profile()
    assert profile is not None, (
        "11-1 DEFECT: no next cleanup profile entry point; the identity of a "
        "private NTFS root cannot be proven. (" + str(reason) + ")")
    answer = _identity_answer(rules=[{"identity": "S-1-5-21", "type": "Allow"},
                                      {"identity": "S-1-1-0", "type": "Deny"}])
    capture = _probe_facts(profile, answer)
    assert capture["stable_identity"] == [305419896, 0x200000015], capture
    row = {"root_identity": capture, "prior_identity": capture}
    assert profile.root_facts_proven(row) is False, (
        "11-1 DEFECT: the audit accepted a private NTFS root whose access "
        "control carries a rule that is not an allow: " + str(row))
    assert profile.root_evidence_reason(row) == "NTFS_ACL_FACTS_INCOMPLETE", (
        "11-1 DEFECT: the audit did not name the incomplete access control "
        "of the root: " + str(profile.root_evidence_reason(row)))


def test_11_1_a_reparse_point_is_an_alias_and_never_the_private_root():
    """A handle that holds a reparse point is an alias of another location.

    The native handle opens the reparse point itself and never its target.
    The root is refused and the gap is named as an alias and never as a
    removal.
    """
    profile, reason = _next_profile()
    assert profile is not None, (
        "11-1 DEFECT: no next cleanup profile entry point; the identity of a "
        "private NTFS root cannot be proven. (" + str(reason) + ")")
    record = _identity_record(attributes="1040")
    capture = _probe_facts(profile, _identity_answer(before=record, after=record))
    assert capture["stable_identity"] is None, capture
    assert capture["stable_identity_status"] == "reparse_refused", capture
    assert capture["reparse"] is True, capture
    assert capture["alias"] is True, capture
    row = {"root_identity": capture, "prior_identity": capture}
    assert profile.root_facts_proven(row) is False, (
        "11-1 DEFECT: the audit accepted an alias of another location as the "
        "private root: " + str(row))
    assert profile.root_evidence_reason(row) == "NTFS_REPARSE_POINT_REFUSED", (
        "11-1 DEFECT: the audit did not name the alias of the root: "
        + str(profile.root_evidence_reason(row)))


def test_11_1_a_root_that_changed_during_the_observation_is_refused():
    """The two native reads bracket the access control observation.

    A directory that was replaced between the two reads is not the root of
    the capture: the facts of two different directories are never stitched
    into one root and the gap is named.
    """
    profile, reason = _next_profile()
    assert profile is not None, (
        "11-1 DEFECT: no next cleanup profile entry point; the identity of a "
        "private NTFS root cannot be proven. (" + str(reason) + ")")
    capture = _probe_facts(profile, _identity_answer(
        before=_identity_record(file_index="0000000200000015"),
        after=_identity_record(file_index="0000000200000099")))
    assert capture["stable_identity"] is None, capture
    assert capture["stable_identity_status"] == "replaced_during_observation", capture
    row = {"root_identity": capture, "prior_identity": capture}
    assert profile.root_facts_proven(row) is False, (
        "11-1 DEFECT: the audit accepted a root that changed during its own "
        "observation: " + str(row))
    assert profile.root_evidence_reason(row) == "NTFS_ROOT_REPLACED_DURING_OBSERVATION", (
        "11-1 DEFECT: the audit did not name the root that changed during "
        "its observation: " + str(profile.root_evidence_reason(row)))


# --------------------------------------------------------------------------
# The path boundary of the NTFS probe. The leaf of a private root is never
# handed to the converter of the host, because the conversion of a path
# that exists resolves a junction of that path and it would hand the
# target of the link to the Windows probe. The 11_2 nodes drive the
# production mapping with a simulated host and they never call the Windows
# side.
# --------------------------------------------------------------------------


def test_11_2_the_leaf_of_the_root_is_preserved_and_only_its_parent_is_converted():
    """The converter is asked for the parent and the leaf is kept.

    The conversion of a path that exists resolves a junction of that path
    and it would hand the target of the link to the Windows probe. The
    probe receives the Windows path of the very leaf of the root and the
    conversion of the host is asked for the parent of the root alone.
    """
    profile, reason = _next_profile()
    assert profile is not None, (
        "11-2 DEFECT: no next cleanup profile entry point; the path of the "
        "private NTFS root cannot be proven. (" + str(reason) + ")")
    calls = []
    facts = _probe_facts(profile, _identity_answer(), calls=calls)
    assert facts is not None, (
        "11-2 DEFECT: the audit answered no facts of a private NTFS root "
        "whose parent is a real directory of a known mount: " + str(facts))
    # The conversion of the host was asked for the parent of the root and
    # never for the leaf of the root.
    assert [kind for kind, _ in calls] == ["check_output", "run"], calls
    assert calls[0][1][2] == WSL_PARENT, calls[0]
    # The path that the Windows probe received carries the original leaf of
    # the root and never the target of a link.
    assert facts["probe_path"] == WINDOWS_ROOT, facts
    script = calls[1][1][-1]
    assert ("$p='" + WINDOWS_ROOT + "'") in script, script
    assert WINDOWS_TARGET not in script, script


@pytest.mark.parametrize("broken", [
    "the_converter_failed", "the_converter_is_empty", "the_converter_resolved_a_link",
    "the_mount_rule_is_unknown", "the_path_is_relative", "the_leaf_is_empty"])
def test_11_2_a_mapping_that_cannot_be_verified_leaves_the_root_unknown(broken):
    """A mapping that cannot be verified is unknown and never a proof.

    A conversion that failed, an empty conversion, a conversion that
    resolved a link, a path under no known mount, a relative path and a
    path without a leaf are all unknown mappings. The root is never
    proven by a path that the audit cannot vouch for.
    """
    profile, reason = _next_profile()
    assert profile is not None, (
        "11-2 DEFECT: no next cleanup profile entry point; the path of the "
        "private NTFS root cannot be proven. (" + str(reason) + ")")
    cases = {
        "the_converter_failed": {"mapping_error": OSError("CONTROLLED_CONVERSION_FAILED")},
        "the_converter_is_empty": {"mapping": ""},
        "the_converter_resolved_a_link": {"mapping": WINDOWS_TARGET},
        "the_mount_rule_is_unknown": {"mounts": "none /mnt/wsl tmpfs rw,relatime 0 0"},
        "the_path_is_relative": {"root": "Windows/Temp/lvw-root"},
        "the_leaf_is_empty": {"root": "/"},
    }
    facts = _probe_facts(profile, _identity_answer(), **cases[broken])
    assert facts is None, (
        "11-2 DEFECT: the audit answered facts of a private NTFS root whose "
        "path cannot be verified: " + str(facts))
    row = {"root_identity": facts, "prior_identity": facts}
    assert profile.root_facts_proven(row) is False, (
        "11-2 DEFECT: the audit accepted a root whose path is unknown: "
        + str(row))


def test_11_2_a_parent_that_is_an_alias_is_never_the_parent_of_the_root(tmp_path):
    """A parent that is an alias is not the parent of the root.

    The conversion of an alias names the target of the alias and the leaf
    of the root would be looked up in another directory. The mapping is
    unknown and the conversion of the host is never even asked for.
    """
    profile, reason = _next_profile()
    assert profile is not None, (
        "11-2 DEFECT: no next cleanup profile entry point; the path of the "
        "private NTFS root cannot be proven. (" + str(reason) + ")")
    alias = tmp_path / "alias"
    alias.symlink_to(tmp_path)
    calls = []
    facts = _probe_facts(profile, _identity_answer(), calls=calls,
                         root=str(alias / "lvw-root"))
    assert facts is None, (
        "11-2 DEFECT: the audit answered facts of a private NTFS root whose "
        "parent is an alias: " + str(facts))
    assert [kind for kind, _ in calls] == [], calls


def test_11_2_a_junction_is_never_accepted_as_the_root_of_its_target():
    """The facts of a junction are never the proof of the target of it.

    The real Windows verification observes the junction and its target
    separately and it uses the facts of the target as the capture of the
    root. The proof of the root has to refuse them: the leaf of the
    capture is the junction and the target is another directory. The
    normal match of a root with itself is preserved.
    """
    profile, reason = _next_profile()
    assert profile is not None, (
        "11-2 DEFECT: no next cleanup profile entry point; the path of the "
        "private NTFS root cannot be proven. (" + str(reason) + ")")
    # The Windows side of the junction: the native handle holds the reparse
    # point itself and the leaf of the root keeps its own name.
    junction = _probe_facts(profile, _identity_answer(
        before=_identity_record(attributes="1040"),
        after=_identity_record(attributes="1040")))
    assert junction is not None, (
        "11-2 DEFECT: the audit answered no facts of the junction of the "
        "round: " + str(junction))
    assert junction["probe_path"] == WINDOWS_ROOT, junction
    assert junction["stable_identity"] is None, junction
    assert junction["stable_identity_status"] == "reparse_refused", junction
    assert junction["alias"] is True, junction
    # The target of the junction: a real private directory with its own
    # stable identity.
    target = _probe_facts(profile, _identity_answer(
        before=_identity_record(file_index="0000000200000099"),
        after=_identity_record(file_index="0000000200000099")),
        root=WSL_TARGET)
    assert target is not None, (
        "11-2 DEFECT: the audit answered no facts of the target of the "
        "junction of the round: " + str(target))
    assert target["probe_path"] == WINDOWS_TARGET, target
    assert target["stable_identity"] == [305419896, 0x200000099], target
    # The proof of a root with the facts of the target as the capture of
    # the root. The gap is the alias and not a plain mismatch of two
    # directories that were never equal.
    row = {"root_identity": junction, "prior_identity": target}
    assert profile.root_facts_proven(row) is False, (
        "11-2 DEFECT: the audit accepted a junction as the root of the "
        "target of it: " + str(row))
    assert profile.root_evidence_reason(row) == "NTFS_REPARSE_POINT_REFUSED", (
        "11-2 DEFECT: the audit did not name the alias of the root: "
        + str(profile.root_evidence_reason(row)))
    # The normal match of a root with its own capture is preserved.
    same = {"root_identity": target, "prior_identity": target}
    assert profile.root_facts_proven(same) is True, (
        "11-2 DEFECT: the audit refused a private NTFS root whose capture and "
        "whose final observation carry the very same native identity: "
        + str(same))


# --------------------------------------------------------------------------
# The effective mount of a path. The most specific mount of the table that
# covers a path is the mount of that path, whatever its driver is, and only
# then is the rule of that mount judged. The 11_3 nodes drive the real
# parser of the profile with a local text fixture of the mount table of the
# host: they never mock the rule that the parser answers.
# --------------------------------------------------------------------------


def test_11_3_the_most_specific_mount_of_the_path_is_the_one_that_is_judged():
    """A parent that is covered by an unsupported mount is unknown.

    The effective mount of a path is the most specific mount of the table
    that covers it, whatever its driver is. The drive underneath it never
    stands in for a mount of another driver over the parent of the root.
    """
    profile, reason = _next_profile()
    assert profile is not None, (
        "11-3 DEFECT: no next cleanup profile entry point; the path of the "
        "private NTFS root cannot be proven. (" + str(reason) + ")")
    facts = _probe_facts(profile, _identity_answer(),
                         mounts=OBSERVED_MOUNTS + "\n" + UNSUPPORTED_PARENT_MOUNT)
    assert facts is None, (
        "11-3 DEFECT: the audit answered facts of a private NTFS root whose "
        "parent is covered by a mount of an unsupported driver: " + str(facts))


def test_11_3_a_leaf_that_is_covered_by_another_mount_is_never_the_leaf_of_its_parent():
    """A leaf that is covered by another mount is unknown.

    The leaf of the root is not the child of its parent in the Windows
    tree when another mount covers it, and the lexical translation of the
    parent is not the Windows path of the leaf.
    """
    profile, reason = _next_profile()
    assert profile is not None, (
        "11-3 DEFECT: no next cleanup profile entry point; the path of the "
        "private NTFS root cannot be proven. (" + str(reason) + ")")
    facts = _probe_facts(profile, _identity_answer(),
                         mounts=OBSERVED_MOUNTS + "\n" + UNSUPPORTED_LEAF_MOUNT)
    assert facts is None, (
        "11-3 DEFECT: the audit answered facts of a private NTFS root whose "
        "leaf is covered by a mount of an unsupported driver: " + str(facts))


def test_11_3_an_observed_drive_of_this_machine_still_maps_the_parent_and_the_leaf():
    """The ordinary case of this machine is unchanged.

    The drive of the Windows file system that was observed on this machine
    still translates the parent and the leaf of the root exactly as before.
    """
    profile, reason = _next_profile()
    assert profile is not None, (
        "11-3 DEFECT: no next cleanup profile entry point; the path of the "
        "private NTFS root cannot be proven. (" + str(reason) + ")")
    facts = _probe_facts(profile, _identity_answer(), mounts=OBSERVED_MOUNTS)
    assert facts is not None, (
        "11-3 DEFECT: the audit answered no facts of a private NTFS root "
        "under the observed drive of this machine: " + str(facts))
    assert facts["probe_path"] == WINDOWS_ROOT, facts
    assert facts["stable_identity"] == [305419896, 0x200000015], facts
    row = {"root_identity": facts, "prior_identity": facts}
    assert profile.root_facts_proven(row) is True, (
        "11-3 DEFECT: the audit refused a private NTFS root under the "
        "observed drive of this machine: " + str(row))


def test_11_3_two_mounts_of_the_same_point_with_two_rules_are_ambiguous():
    """The same mount point with two rules is ambiguous and unknown.

    The rule of such a point cannot be reconciled with itself and the
    mapping of the root is unknown.
    """
    profile, reason = _next_profile()
    assert profile is not None, (
        "11-3 DEFECT: no next cleanup profile entry point; the path of the "
        "private NTFS root cannot be proven. (" + str(reason) + ")")
    facts = _probe_facts(profile, _identity_answer(),
                         mounts=OBSERVED_MOUNTS + "\n" + AMBIGUOUS_MOUNTS)
    assert facts is None, (
        "11-3 DEFECT: the audit answered facts of a private NTFS root whose "
        "parent is covered by two mounts of the same point: " + str(facts))


def test_11_3_a_device_that_is_named_like_a_drive_is_never_a_windows_prefix():
    """The name of the device never stands in for the driver.

    A mount whose device is named like a drive but whose driver is not the
    known Windows one holds a path that the audit cannot translate.
    """
    profile, reason = _next_profile()
    assert profile is not None, (
        "11-3 DEFECT: no next cleanup profile entry point; the path of the "
        "private NTFS root cannot be proven. (" + str(reason) + ")")
    facts = _probe_facts(profile, _identity_answer(),
                         mounts=OBSERVED_MOUNTS.replace("aname=drvfs", "aname=other"))
    assert facts is None, (
        "11-3 DEFECT: the audit answered facts of a private NTFS root under "
        "a mount whose driver is not the known Windows one: " + str(facts))


# --------------------------------------------------------------------------
# The complete rule of one mount line. The type of the file system, the one
# explicit aname configuration and the one non empty path of the known
# local drive are read at once, and a line that the rule does not know never
# reaches the Windows collector. The 11_4 nodes drive the real parser of the
# profile with the local text fixtures of those lines.
# --------------------------------------------------------------------------


@pytest.mark.parametrize("line", [
    "a_lookalike_driver", "another_file_system", "no_aname_configuration",
    "two_aname_configurations", "an_aname_that_is_not_the_first_token",
    "a_missing_path", "two_paths", "an_empty_path", "a_network_path",
    "a_relative_path"])
def test_11_4_a_line_that_is_not_the_known_driver_never_reaches_the_collector(line):
    """A line that the rule of this machine does not know is refused.

    The whole rule of a line is read at once: the type of the file system,
    the one explicit aname configuration whose first token is exactly
    aname=drvfs and the one non empty path of the known local drive. Every
    other line is unknown, the collector is never called for it and the
    root is never proven by it.
    """
    profile, reason = _next_profile()
    assert profile is not None, (
        "11-4 DEFECT: no next cleanup profile entry point; the path of the "
        "private NTFS root cannot be proven. (" + str(reason) + ")")
    fields = UNSUPPORTED_DRIVE_LINES[line].split()
    assert profile._ntfs_mount_rule(fields[2], fields[3]) is None, (
        "11-4 DEFECT: the audit accepted a mount line whose rule is not the "
        "known one: " + UNSUPPORTED_DRIVE_LINES[line])
    calls = []
    facts = _probe_facts(profile, _identity_answer(), calls=calls,
                         mounts=OBSERVED_MOUNTS + "\n" + UNSUPPORTED_DRIVE_LINES[line])
    assert facts is None, (
        "11-4 DEFECT: the audit answered facts of a private NTFS root under "
        "a mount line whose rule is not the known one: " + str(facts))
    # The rule of the mount is read before the host is asked for anything,
    # so the collector was never reached.
    assert [kind for kind, _ in calls] == [], calls


def test_11_4_the_observed_line_of_this_machine_still_reaches_the_collector():
    """The observed line of this machine is the rule that is supported.

    The collector is called for it and the Windows path of the leaf is the
    one of the C drive, exactly as it was before this correction.
    """
    profile, reason = _next_profile()
    assert profile is not None, (
        "11-4 DEFECT: no next cleanup profile entry point; the path of the "
        "private NTFS root cannot be proven. (" + str(reason) + ")")
    fields = OBSERVED_MOUNTS.splitlines()[1].split()
    assert profile._ntfs_mount_rule(fields[2], fields[3]) == "C:\\", (
        "11-4 DEFECT: the audit refused the observed line of this machine: "
        + OBSERVED_MOUNTS.splitlines()[1])
    calls = []
    facts = _probe_facts(profile, _identity_answer(), calls=calls,
                         mounts=OBSERVED_MOUNTS)
    assert facts is not None, (
        "11-4 DEFECT: the audit answered no facts of a private NTFS root "
        "under the observed drive of this machine: " + str(facts))
    assert facts["probe_path"] == WINDOWS_ROOT, facts
    assert [kind for kind, _ in calls] == ["check_output", "run"], calls


def test_10_4_the_production_run_keeps_the_late_healthy_sample_in_the_prepared_evidence(
        tmp_path, monkeypatch):
    """A late healthy sample that the real monitor dispatched is a fact.

    The sample is dispatched by the real monitor of the run, it is still in
    flight when the stop arrives and it enters the prepared series, the peak
    and the count of the run after the drain.
    """
    result = _drive_production_run(tmp_path, monkeypatch, fault="late_high")
    receipt = json.loads((result["out"] / "receipt.json").read_text())
    assert result["exit_code"] == 0, (
        "10-4 DEFECT: the production run did not settle although every "
        "observation of the run was a healthy one: "
        + str(receipt.get("errors")))
    assert receipt.get("model_actions") == 2, (
        "10-4 DEFECT: the production run did not reach its two real debits: "
        + str(receipt.get("model_actions")))
    prepared = json.loads((result["out"] / "receipt.prepared.json").read_text())
    peak = ((prepared.get("peaks") or {}).get("monitor") or {}).get("gpu_used_mib")
    assert peak == 20000, (
        "10-4 DEFECT: the prepared evidence did not carry the peak of the "
        "late healthy sample that the real monitor dispatched: " + str(prepared))
    samples = ((prepared.get("monitor_series") or {}).get("samples") or [])
    assert any(item.get("gpu_used_mib") == 20000 for item in samples), samples
    assert (prepared.get("peaks") or {}).get("monitor", {}).get("samples", 0) >= 1, (
        "10-4 DEFECT: the prepared evidence carries no count of the "
        "observations of the run")


@pytest.mark.parametrize("fault", ["drain_unknown", "archive_write", "lease_residue",
                                   "pending_residue", "root_missing"])
def test_10_4_the_production_run_retains_the_reservation_for_its_own_final_fact(
        tmp_path, monkeypatch, fault):
    """Every final fact of the run is proven by the run itself.

    The negative of every case reaches its own predicate and the other
    necessary conditions of the run stay healthy: the body of the run never
    fails with an unrelated error before the fact under test is observed.
    """
    result = _drive_production_run(tmp_path, monkeypatch, fault=fault)
    authority = result["authority"]
    receipt = json.loads((result["out"] / "receipt.json").read_text())
    assert result["exit_code"] == 1, (
        "10-4 DEFECT: the production run reported a pass although its final "
        "fact was missing. (" + fault + ")")
    assert receipt.get("known_terminal") is False, receipt.get("known_terminal")
    assert receipt.get("status") == "FAIL_OR_BLOCKED", receipt.get("status")
    assert "settle" not in authority.actions, authority.actions
    assert "retain" in authority.actions, authority.actions
    # The body of the run never failed. The fact under test is the reason of
    # the terminal: an error of the run itself would reach the terminal
    # before the fact under test could ever be observed.
    assert receipt.get("error_type") is None, (
        "10-4 DEFECT: the body of the run failed with an unrelated error "
        "before the final fact under test could be observed: ("
        + fault + " -> " + str(receipt.get("error_type")) + ")")
    # The healthy precondition of every case of this group: the body of the
    # run reached its two real debits of the isolated authority.
    assert receipt.get("model_actions") == 2, (
        "10-4 DEFECT: the body of the run did not reach its two real debits "
        "before the final fact under test could be observed: ("
        + fault + " -> " + str(receipt.get("model_actions")) + ")")
    blocking = json.dumps(receipt.get("blocking") or [], ensure_ascii=False)
    errors = json.dumps(receipt.get("errors") or [], ensure_ascii=False)
    if fault == "drain_unknown":
        drain = receipt.get("drain") or {}
        assert drain.get("state") == "UNKNOWN", (
            "10-4 DEFECT: the drain of the monitor was known although the "
            "observation of the run never completed: " + str(drain))
        assert drain.get("pending") == 1, drain
    elif fault == "archive_write":
        # The injection point of the failing archive write really triggered:
        # the error of the archive is the error of the write and not the
        # absence of the provider ledger, and the ledger of the run exists
        # because the body of the run reached its two real debits.
        assert any(item.get("step") == "provider.ledger_archive"
                   and item.get("error") == "OSError"
                   for item in (receipt.get("errors") or [])), (
            "10-4 DEFECT: the run did not name the failed write of the "
            "archived provider ledger: " + errors)
        provider_ledger = Path(result["child"]["data_root"]) / "provider.jsonl"
        assert provider_ledger.is_file(), (
            "10-4 DEFECT: the provider ledger of the run does not exist, so "
            "the archive never failed on its write: " + str(provider_ledger))
    elif fault in ("lease_residue", "pending_residue"):
        assert "RUNTIME_OR_PROVIDER_RESIDUE" in blocking, (
            "10-4 DEFECT: the run did not name the residue of the runtime or "
            "of the provider: " + blocking)
    elif fault == "root_missing":
        assert "GENERATION_ROOT_EVIDENCE_MISSING" in blocking, (
            "10-4 DEFECT: the run did not name the generation root whose "
            "privacy facts are missing: " + blocking)
        assert "EVIDENCE_INCOMPLETE" in errors, (
            "10-4 DEFECT: the run settled an incomplete evidence: " + errors)


def test_10_4_a_claim_that_cannot_be_closed_keeps_the_reservation_and_leaks_nothing(
        tmp_path, monkeypatch):
    """The claim closes its own descriptor even when the close fails.

    The original error of the failed close is kept, the descriptor of the
    claim is really closed, the run never sends a body and the whole
    reservation is kept.
    """
    import os as real_os
    before = len(real_os.listdir("/proc/self/fd"))
    result = _drive_production_run(tmp_path, monkeypatch, fault="claim_close")
    authority = result["authority"]
    receipt = json.loads((result["out"] / "receipt.json").read_text())
    assert result["exit_code"] == 1, (
        "10-4 DEFECT: the production run reported a pass although its claim "
        "could not be closed")
    assert "settle" not in authority.actions, authority.actions
    assert "retain" in authority.actions, authority.actions
    failures = receipt.get("cleanup_errors") or []
    assert any(item.get("step") == "claim.close" for item in failures), failures
    # The owner recovered the descriptor: the recovery itself never failed.
    assert not any(item.get("step") == "claim.close_recovery" for item in failures), (
        "10-4 DEFECT: the descriptor of the claim was not closed after the "
        "failed close: " + str(failures))
    assert receipt.get("model_actions") in (None, 0), (
        "10-4 DEFECT: the run sent a body although its claim was never "
        "closed: " + str(receipt.get("model_actions")))
    # The terminal receipt of the run was written and it persisted the
    # original failure of the claim close and the retained reservation. A
    # receipt that could not be written never leaves the obligation of the
    # claim satisfied.
    output = result["driver"].terminal_output
    assert "TERMINAL_RECEIPT_WRITE_FAILED" not in output, (
        "10-4 DEFECT: the terminal receipt of the run could not be written: "
        + output)
    assert receipt.get("status") == "FAIL_OR_BLOCKED", (
        "10-4 DEFECT: the receipt on disk is not the terminal receipt of the "
        "claim that could not be closed: " + str(receipt.get("status")))
    after = len(real_os.listdir("/proc/self/fd"))
    assert after <= before + 1, (
        "10-4 DEFECT: the claim that could not be closed leaked a file "
        "descriptor: " + str(before) + " -> " + str(after))
    # The proof that the descriptor of the claim is closed is a proof about
    # that very descriptor. A count of the open descriptors is not a proof.
    identity = result["driver"].claim_identity
    assert identity is not None, (
        "10-4 DEFECT: the claim of the run never opened a descriptor that "
        "could be closed")
    # The order of the facts of the claim is the order of the events of the
    # descriptor: the injected failure, the fallback of the owner that
    # closes the descriptor with the real system call and the immediate
    # observation of that descriptor at the boundary of that call.
    events = result["driver"].claim_close_events
    steps = [item.get("step") for item in events]
    assert steps == ["close_failed", "fallback_close", "immediate_observation"], (
        "10-4 DEFECT: the facts of the claim that could not be closed are "
        "not in the order of the events of the descriptor: " + str(events))
    observation = events[-1]
    assert observation.get("fd") == identity["fd"], (
        "10-4 DEFECT: the immediate observation of the claim observed "
        "another descriptor: " + str(observation))
    assert observation.get("claimed_identity") == [identity["device"],
                                                  identity["inode"]], (
        "10-4 DEFECT: the immediate observation of the claim carried "
        "another identity: " + str(observation))
    # The descriptor was closed by the fallback itself, at the boundary of
    # the real system call and not at the end of the round.
    assert observation.get("closed") is True, (
        "10-4 DEFECT: the descriptor of the claim was still open right "
        "after the fallback of the owner closed it: " + str(observation))
    assert observation.get("errno") == 9, (
        "10-4 DEFECT: the descriptor of the claim was not closed by the "
        "fallback of the owner: " + str(observation))
    try:
        info = real_os.fstat(identity["fd"])
    except OSError as error:
        assert error.errno == 9, (
            "10-4 DEFECT: the descriptor of the claim is not closed: "
            + repr(error))
    else:
        # The number of the descriptor may have been reused by another file.
        # The claim is closed when the descriptor of that number is another
        # object than the claim.
        assert (info.st_dev, info.st_ino) != (identity["device"],
                                              identity["inode"]), (
            "10-4 DEFECT: the descriptor of the claim is still open")


def _seal_ledger_without_defaults(tmp_path, name="ledger-without-defaults.sqlite"):
    """A ledger whose children table carries no default for the four columns.

    The unchanged authority INSERT omits calls, checkpoint, active and
    elapsed and it relies on the defaults of the existing table. A table
    without them is not the ledger of the authority.
    """
    import sqlite3
    path = tmp_path / name
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE children (run TEXT PRIMARY KEY, stage TEXT, "
                   "cap INTEGER, seconds INTEGER, full INTEGER, cpu INTEGER, starts TEXT, "
                   "issued REAL, expires REAL, calls INTEGER, checkpoint INTEGER, "
                   "active INTEGER, elapsed INTEGER, child_path TEXT, child_hash TEXT, "
                   "bindings_path TEXT, bindings_hash TEXT)")
    return path


def _seal_ledger_with_wrong_columns(tmp_path, name="ledger-wrong-columns.sqlite"):
    """A ledger whose children table has a different structure."""
    import sqlite3
    path = tmp_path / name
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE children (run TEXT PRIMARY KEY, calls INTEGER)")
    return path


def _rebuild_ledger_with_wrong_structure(ledger):
    """Rebuild the structure of the ledger in the very same file.

    The row that was reserved already is kept. The children table has
    another structure and the profile has to refuse it before it reads a
    child row.
    """
    import sqlite3
    with sqlite3.connect(ledger) as db:
        db.row_factory = sqlite3.Row
        row = db.execute("SELECT run, calls FROM children").fetchone()
        db.execute("DROP TABLE children")
        db.execute("CREATE TABLE children (run TEXT PRIMARY KEY, calls INTEGER)")
        if row is not None:
            db.execute("INSERT INTO children (run, calls) VALUES (?, ?)",
                       (row["run"], row["calls"]))
    return ledger


def _ledger_identity_of(path):
    """The identity of one ledger file as the root ACK binds it."""
    value = Path(path).lstat()
    return {"path": str(path), "device": value.st_dev, "inode": value.st_ino}


def _sealer_ledger(tmp_path, trigger):
    """The ledger that the sealer and the profile of this case work with.

    The path of the cumulative ledger is the one boundary that a fixture may
    substitute: the authority, its digest, its reservation and its
    settlement are the real ones and they act on the ledger of the test.
    """
    ledger = _seal_ledger(tmp_path)
    if trigger == "ledger_default":
        return _seal_ledger_without_defaults(tmp_path)
    if trigger == "ledger_structure":
        return _seal_ledger_with_wrong_columns(tmp_path)
    if trigger == "ledger_alias":
        alias = tmp_path / "ledger-alias-of-the-seal.sqlite"
        alias.symlink_to(ledger)
        return alias
    return ledger


def _rebuild_ledger_without_defaults(ledger):
    """Rebuild the schema of the ledger in the very same file.

    The columns of the authority are the very same ones and the four
    defaults that the unchanged authority INSERT relies on are gone: a row
    that the authority inserts would carry no state at all. The row that was
    reserved already is kept with its own values and the identity of the
    file does not change.
    """
    import sqlite3
    names = ("run", "stage", "cap", "seconds", "full", "cpu", "starts", "issued",
             "expires", "calls", "checkpoint", "active", "elapsed", "child_path",
             "child_hash", "bindings_path", "bindings_hash")
    with sqlite3.connect(ledger) as db:
        db.row_factory = sqlite3.Row
        row = db.execute("SELECT * FROM children").fetchone()
        values = dict(row) if row is not None else None
        db.execute("DROP TABLE children")
        db.execute("CREATE TABLE children (run TEXT PRIMARY KEY, stage TEXT, "
                   "cap INTEGER, seconds INTEGER, full INTEGER, cpu INTEGER, starts TEXT, "
                   "issued REAL, expires REAL, calls INTEGER, checkpoint INTEGER, "
                   "active INTEGER, elapsed INTEGER, child_path TEXT, child_hash TEXT, "
                   "bindings_path TEXT, bindings_hash TEXT)")
        if values is not None:
            db.execute("INSERT INTO children (" + ",".join(names) + ") VALUES ("
                       + ",".join("?" for _ in names) + ")",
                       tuple(values[name] for name in names))
    return ledger


@pytest.mark.parametrize("trigger", ["ack_missing", "ack_false", "tool_absent",
                                      "tool_foreign", "tool_unselected", "ledger_default",
                                      "ledger_structure", "ledger_alias", "entry_alias",
                                      "walk_permission", "ancestor_alias",
                                      "tool_unselected_git", "tool_unselected_nvidia-smi",
                                      "tool_unselected_wslpath"])
def test_10_3_the_sealer_main_refuses_before_any_side_effect(tmp_path, monkeypatch, trigger):
    """The real sealer main refuses before any side effect exists.

    The refusals come from the real owner: the root ACK of the real sealer,
    the real rule of the tool selection, the real verification of the
    cumulative ledger, the real entry of the package and the real membership
    scan. Only the read only external lookups, the scan of the working tree
    and the path of the cumulative ledger are substituted.
    """
    import shutil as real_shutil

    if trigger == "entry_alias":
        # The entry of the sealer is an alias of the canonical package. The
        # alias of the package root is hidden by the resolved root and it
        # must be refused before anything exists.
        alias_root = tmp_path / "alias-of-the-package"
        alias_root.symlink_to(PACK, target_is_directory=True)
        sealer, reason = _module_from_path(
            "lvw_next_sealer_review10_alias",
            alias_root / "reports/resource-cleanup/next-profile/seal_next01.py")
    elif trigger == "ancestor_alias":
        # An ancestor of the package is an alias. The canonical root hides
        # it and the raw root must refuse it.
        linked_parent = tmp_path / "linked-parent"
        linked_parent.symlink_to(PACK.parent, target_is_directory=True)
        sealer, reason = _module_from_path(
            "lvw_next_sealer_review10_ancestor",
            linked_parent / PACK.name
            / "reports/resource-cleanup/next-profile/seal_next01.py")
    else:
        sealer, reason = _next_sealer()
    assert sealer is not None, (
        "10-3 DEFECT: no next profile sealer entry point; the admission of "
        "the sealer main cannot be proven. (" + str(reason) + ")")
    # The output of the sealer is a substituted boundary: the refusals are
    # observed in an isolated directory and never in the package.
    monkeypatch.setattr(sealer, "BASE", tmp_path / "seal-output")

    ledger = _sealer_ledger(tmp_path, trigger)
    # The path of the cumulative ledger is the substituted boundary. The
    # authority, its digest, its reservation and its settlement are the real
    # ones and they act on the isolated ledger of this test.
    authority = _fixture_authority(ledger)
    monkeypatch.setattr(sealer, "verified_authority", lambda: authority)

    ack = _seal_ack(tmp_path, ledger=ledger)
    ack["run_id"] = "review10-seal"
    ack["candidate_sha"] = _git(PACK, "rev-parse", "HEAD").decode().strip()
    ack["source_hashes"] = {}
    ack["budget"] = {"model_calls": 2, "provider_calls": 2}
    ack["port"] = 18999
    ack["model_tag"] = CONTROLLED_MODEL
    ack["model_digest"] = CONTROLLED_DIGEST
    ack["git_dir"] = sealer.actual_git_dir(PACK, ack["tool_bindings"]["git"]["path"])

    if trigger == "ack_missing":
        ack.pop("root_ack")
    elif trigger == "ack_false":
        ack["root_ack"] = False
    elif trigger == "tool_absent":
        absent = tmp_path / "absent-tool"
        ack["tool_bindings"]["git"] = {"path": str(absent), "sha256": "0" * 64}
    elif trigger == "tool_foreign":
        foreign = tmp_path / "foreign-git"
        foreign.write_bytes(b"not the git of this host")
        ack["tool_bindings"]["git"] = {"path": str(foreign),
                                        "sha256": _digest(foreign)}
    elif trigger == "tool_unselected":
        # The host selects no nvidia-smi of its own. The bound file exists
        # and it is not the tool of the run.
        real_which = real_shutil.which

        def fake_which(program, *args, **kwargs):
            if program in {"nvidia-smi", "wslpath", "git"}:
                return None
            return real_which(program, *args, **kwargs)

        monkeypatch.setattr(real_shutil, "which", fake_which)
    elif trigger.startswith("tool_unselected_"):
        # Exactly one tool of the host is not selected and the other six
        # stay healthy, so the refusal names that one tool.
        missing = trigger[len("tool_unselected_"):]
        real_which = real_shutil.which

        def fake_which(program, *args, **kwargs):
            if program == missing:
                return None
            return real_which(program, *args, **kwargs)

        monkeypatch.setattr(real_shutil, "which", fake_which)
    elif trigger == "walk_permission":
        # The selected working tree cannot be enumerated. The scan of the
        # membership fails closed.
        real_scandir = os.scandir

        def guarded(path, *args, **kwargs):
            if str(path).endswith(os.path.join("lvw", "backend", "app")):
                raise PermissionError(13, "Permission denied", str(path))
            return real_scandir(path, *args, **kwargs)

        monkeypatch.setattr(os, "scandir", guarded)

    ack_path = tmp_path / "root-ack.json"
    ack_path.write_text(json.dumps(ack))
    refused, message = _refused(sealer.main, str(ack_path))
    assert refused, (
        "10-3 DEFECT: the sealer main accepted a run that must be refused "
        "before any side effect. (" + trigger + ")")
    if trigger.startswith("tool_unselected_"):
        # The refusal names the exact tool that the host does not select.
        expected_reason = ("ROOT_ACK_TOOL_SELECTION_MISSING:"
                           + trigger[len("tool_unselected_"):])
    else:
        expected_reason = {
            "ack_missing": "ROOT_ACK_MISSING",
            "ack_false": "ROOT_ACK_MISSING",
            "tool_absent": "ROOT_ACK_TOOL_ABSENT",
            "tool_foreign": "ROOT_ACK_TOOL_SELECTION_MISMATCH",
            "tool_unselected": "ROOT_ACK_TOOL_SELECTION_MISSING",
            "ledger_default": "ROOT_ACK_LEDGER_DEFAULT",
            "ledger_structure": "ROOT_ACK_LEDGER",
            "ledger_alias": "ROOT_ACK_LEDGER_ALIAS",
            "entry_alias": "ROOT_ACK_SOURCE_ROOT_ALIAS",
            "ancestor_alias": "ROOT_ACK_SOURCE_ROOT_ALIAS",
            "walk_permission": "SELECTED_ROOT_UNREADABLE"}[trigger]
    assert expected_reason in message, (
        "10-3 DEFECT: the sealer main refused for another reason than the "
        "one under test: (" + trigger + " -> " + str(message) + ")")
    out = tmp_path / "seal-output" / "runs" / "review10-seal"
    assert not out.exists(), (
        "10-3 DEFECT: the refused sealer main created its output directory: "
        + str(out))
    assert not (out / "run.claim").exists(), (
        "10-3 DEFECT: the refused sealer main created a claim")
    import sqlite3
    if trigger == "ledger_structure":
        # The ledger of this case carries the children table of another
        # structure and it has no active column at all. The proof that no
        # budget was reserved reads the structure that really exists.
        with sqlite3.connect(ledger) as db:
            reserved = db.execute("SELECT COUNT(*) FROM children").fetchone()[0]
        assert reserved == 0, (
            "10-3 DEFECT: the refused sealer main reserved a budget: "
            + str(reserved))
    else:
        with sqlite3.connect(ledger) as db:
            rows = list(db.execute("SELECT run, calls, active FROM children"))
        assert rows == [], (
            "10-3 DEFECT: the refused sealer main reserved a budget: "
            + str(rows))


@pytest.mark.parametrize("trigger", ["tool_unselected", "ledger_alias", "ledger_default",
                                      "entry_alias", "tool_unselected_git",
                                      "tool_unselected_nvidia-smi",
                                      "tool_unselected_wslpath", "ancestor_alias",
                                      "child_missing", "child_malformed",
                                      "child_tampered", "tool_wrong",
                                      "ledger_structure", "walk_unreadable"])
def test_10_3_the_profile_run_refuses_before_the_claim(tmp_path, monkeypatch, trigger):
    """The real profile run refuses before the claim of the run exists.

    The child of the run is sealed with a healthy isolated ledger, a healthy
    reservation and healthy tool bindings. Only then does the fixture
    boundary carry the fault, so the refusal is the refusal of the profile
    and never the refusal of the sealer: the verifier of the ledger, the
    reservation and the decision of the claim stay the real ones.

    The whole reservation of the run is kept, no claim exists and the
    cumulative ledger of the parent programme is never written.
    """
    import shutil as real_shutil
    from tools import local_program_authority as real_authority
    real_ledger = Path(real_authority.LEDGER)
    before = ((real_ledger.stat().st_size, real_ledger.stat().st_mtime_ns)
              if real_ledger.exists() else None)

    if trigger == "entry_alias":
        alias_root = tmp_path / "alias-of-the-package"
        alias_root.symlink_to(PACK, target_is_directory=True)
        profile, reason = _module_from_path(
            "lvw_next_profile_review10_alias",
            alias_root / "reports/resource-cleanup/next-profile/live_harness_next.py")
    elif trigger == "ancestor_alias":
        linked_parent = tmp_path / "linked-parent"
        linked_parent.symlink_to(PACK.parent, target_is_directory=True)
        profile, reason = _module_from_path(
            "lvw_next_profile_review10_ancestor",
            linked_parent / PACK.name
            / "reports/resource-cleanup/next-profile/live_harness_next.py")
    else:
        profile, reason = _next_profile()
    assert profile is not None, (
        "10-3 DEFECT: no next cleanup profile entry point; the admission of "
        "the profile run cannot be proven. (" + str(reason) + ")")
    sealer, sealer_reason = _next_sealer()
    assert sealer is not None, (
        "10-3 DEFECT: no next profile sealer entry point; the run cannot be "
        "sealed. (" + str(sealer_reason) + ")")

    # The healthy isolated ledger of the run and the healthy sealed child.
    ledger = _seal_ledger(tmp_path)
    identity = Path(ledger).lstat()
    ledger_identity = {"path": str(ledger), "device": identity.st_dev,
                       "inode": identity.st_ino}
    authority = _fixture_authority(ledger)
    tools = _run_tool_bindings()
    git_path = tools["git"]["path"]
    git_dir = sealer.actual_git_dir(PACK, git_path)
    candidate_sha = _git(PACK, "rev-parse", "HEAD").decode().strip()
    out = tmp_path / "run"
    budget = {"model_calls": 2, "provider_calls": 2, "api_starts": 1,
              "ollama_starts": 2, "headless_browser_starts": 1,
              "full_checkpoints": 0}
    sealer.seal_candidate(PACK, candidate_sha, out=out, authority=authority,
                          budget=budget, run_id="review10-profile",
                          tool_bindings=tools, git=git_path,
                          ledger=ledger_identity, git_dir=git_dir, source_root=PACK,
                          extra_child={"port": 18999,
                                       "result_kind": "synthetic_cpu_fixture",
                                       "chromium_executable": tools["chromium"]["path"],
                                       "model_tag": CONTROLLED_MODEL,
                                       "model_digest": CONTROLLED_DIGEST})
    child_path = out / "authorization.json"
    child = json.loads(child_path.read_text())
    import sqlite3
    with sqlite3.connect(ledger) as db:
        reserved = db.execute("SELECT calls, active FROM children WHERE run=?",
                              ("review10-profile",)).fetchone()
    assert reserved is not None and reserved[0] == 0 and reserved[1] == 1, (
        "10-3 DEFECT: the healthy sealed child of the run does not carry its "
        "reservation: " + str(reserved))

    # The fault is carried by the fixture boundary alone. The child, the
    # reservation and the tool bindings of the run stay healthy.
    if trigger == "tool_unselected":
        real_which = real_shutil.which

        def fake_which(program, *args, **kwargs):
            if program in {"nvidia-smi", "wslpath", "git"}:
                return None
            return real_which(program, *args, **kwargs)

        monkeypatch.setattr(real_shutil, "which", fake_which)
    elif trigger.startswith("tool_unselected_"):
        # Exactly one tool of the host is not selected and the other six stay
        # healthy, so the refusal names that one tool.
        missing = trigger[len("tool_unselected_"):]
        real_which = real_shutil.which

        def fake_which(program, *args, **kwargs):
            if program == missing:
                return None
            return real_which(program, *args, **kwargs)

        monkeypatch.setattr(real_shutil, "which", fake_which)
    elif trigger == "ledger_default":
        _rebuild_ledger_without_defaults(ledger)
    elif trigger == "ledger_structure":
        _rebuild_ledger_with_wrong_structure(ledger)
    elif trigger == "ledger_alias":
        moved = tmp_path / "fixture-ledger-of-the-run.sqlite"
        Path(ledger).rename(moved)
        Path(ledger).symlink_to(moved)

    if trigger == "child_missing":
        Path(child_path).unlink()
    elif trigger == "child_malformed":
        child_path.write_text("{ this is not a child document")
    elif trigger == "child_tampered":
        # The bytes of the sealed child are altered after the seal, so the
        # real seal check of the profile has to refuse it.
        child["port"] = int(child["port"]) + 1
        child_path.write_text(json.dumps(child, indent=2) + "\n")
    elif trigger == "tool_wrong":
        # The child and its bindings stay healthy. The external lookup of the
        # host selects another program for the git of the run, so the shared
        # selector refuses the selection. The seal is not touched.
        foreign = tmp_path / "foreign-git"
        foreign.write_bytes(b"not the git of this host")
        real_which = real_shutil.which

        def fake_which(program, *args, **kwargs):
            if program == "git":
                return str(foreign)
            return real_which(program, *args, **kwargs)

        monkeypatch.setattr(real_shutil, "which", fake_which)
    elif trigger == "walk_unreadable":
        real_scandir = os.scandir

        def guarded(path, *args, **kwargs):
            if str(path).endswith(os.path.join("lvw", "backend", "app")):
                raise PermissionError(13, "Permission denied", str(path))
            return real_scandir(path, *args, **kwargs)

        monkeypatch.setattr(os, "scandir", guarded)

    # The reads of the child row are counted: the path of the ledger is
    # proven before the first child row is read.
    child_row_reads = {"count": 0}
    real_ledger_row = profile.ledger_row

    def counting_ledger_row(child):
        child_row_reads["count"] += 1
        return real_ledger_row(child)

    monkeypatch.setattr(profile, "ledger_row", counting_ledger_row)

    monkeypatch.setenv("LVW_DATA_ROOT", child["data_root"])
    monkeypatch.setenv("TMPDIR", child["private_root"])
    monkeypatch.setenv("LVW_AUTHORIZATION_CHILD", str(child_path))
    monkeypatch.setattr(profile, "authority", authority)
    refusal = {"type": None, "message": ""}
    try:
        asyncio.run(profile.run(child_path))
    except BaseException as error:  # noqa: BLE001 - the refusal is the fact
        refusal["type"] = type(error).__name__
        refusal["message"] = str(error)
    refused = refusal["type"] is not None
    message = refusal["type"] + ":" + refusal["message"]
    assert refused, (
        "10-3 DEFECT: the profile run accepted a child that must be refused "
        "before the claim of the run exists. (" + trigger + ")")
    if trigger.startswith("tool_unselected_"):
        # The refusal names the exact tool that the host does not select.
        expected_reason = ("ROOT_ACK_TOOL_SELECTION_MISSING:"
                           + trigger[len("tool_unselected_"):])
    else:
        expected_reason = {
            "tool_unselected": "ROOT_ACK_TOOL_SELECTION_MISSING",
            "ledger_alias": "ROOT_ACK_LEDGER_ALIAS",
            "ledger_default": "ROOT_ACK_LEDGER_DEFAULT",
            "ledger_structure": "ROOT_ACK_LEDGER",
            "entry_alias": "SOURCE_ROOT_ALIAS",
            "ancestor_alias": "SOURCE_ROOT_ALIAS",
            "child_missing": "FileNotFoundError",
            "child_malformed": "JSONDecodeError",
            "child_tampered": "CHILD_SEAL_MISMATCH",
            "tool_wrong": "ROOT_ACK_TOOL_SELECTION_MISMATCH",
            "walk_unreadable": "SELECTED_ROOT_UNREADABLE"}[trigger]
    assert expected_reason in message, (
        "10-3 DEFECT: the profile run refused for another reason than the one "
        "under test: (" + trigger + " -> " + str(message) + ")")
    if trigger in ("ledger_alias", "ledger_default", "ledger_structure"):
        # The path of the ledger is proven before the first child row is read,
        # so the refusal never follows an alias into a child row.
        assert child_row_reads["count"] == 0, (
            "10-3 DEFECT: the profile run read a child row before it proved "
            "the path of the ledger: (" + trigger + " -> "
            + str(child_row_reads["count"]) + ")")
    assert not (out / "run.claim").exists(), (
        "10-3 DEFECT: the refused profile run created its claim")
    with sqlite3.connect(ledger) as db:
        columns = [item[1] for item in db.execute("PRAGMA table_info(children)")]
        if "active" in columns:
            row = db.execute("SELECT calls, active FROM children WHERE run=?",
                              ("review10-profile",)).fetchone()
            assert row is not None and row[0] == 0 and row[1] == 1, (
                "10-3 DEFECT: the refused profile run did not keep the whole "
                "reservation of the run: " + str(row))
        else:
            # The structure of the ledger is the fault under test. The row of
            # the reservation is kept and it is read with the structure that
            # really exists.
            row = db.execute("SELECT run, calls FROM children WHERE run=?",
                             ("review10-profile",)).fetchone()
            assert row is not None and row[1] == 0, (
                "10-3 DEFECT: the refused profile run did not keep the "
                "reservation of the run: " + str(row))
    after = ((real_ledger.stat().st_size, real_ledger.stat().st_mtime_ns)
             if real_ledger.exists() else None)
    assert before == after, (
        "10-3 DEFICT: the refused profile run wrote the cumulative ledger of "
        "the parent programme")


@pytest.mark.parametrize("injection", ["identity_drift", "stop_intent", "reader_eof",
                                       "reader_cancel", "reader_error",
                                       "protocol_error", "occupied_lease",
                                       "managed_generation_replacement"])
def test_10_5_the_public_analysis_never_publishes_a_lease_while_the_runtime_events(
        tmp_path, monkeypatch, png_bytes, injection):
    """The public analysis never publishes a lease while the runtime events.

    The real application, the real runtime with its protocol conformant
    wrapper and the real provider are the ones under test. The event is a
    real event of the runtime and of the provider: the protocol of the
    generation contradicts the identity it bound, the stop of the generation
    begins before the original wrapper answers it, the retained reader
    reaches the end of the pipe, the retained reader is cancelled, the
    retained reader observes a frame that is not a protocol fact, or a lease
    of an earlier job is still published.

    No new lease is published, no lease is recorded, the model is never sent
    and a lease that was already published is never overwritten.
    """
    point = ("inventory" if injection in ("stop_intent",
                                          "managed_generation_replacement",
                                          "identity_drift", "protocol_error")
             else None)
    result = _public_analysis_race(tmp_path, monkeypatch, png_bytes,
                                   point=point, injection=injection)
    _assert_no_lease_published(result, injection)


@pytest.mark.parametrize("injection", ["stop_intent", "reader_eof", "reader_cancel",
                                       "reader_error", "identity_drift",
                                       "protocol_error", "occupied_lease",
                                       "managed_generation_replacement",
                                       "float_identity", "bool_identity"])
def test_10_6_the_public_analysis_never_publishes_a_lease_at_the_snapshot_wait_point(
        tmp_path, monkeypatch, png_bytes, injection):
    """The acquire waits at its snapshot and the event happens there.

    The event is triggered by the fixture at the wait point itself: the stop
    intent of the generation, the end of the retained pipe, the cancelled
    reader, the failed reader, the contradiction of the bound identity, the
    broken frame, the lease of an earlier job and the replacement of the
    managed generation.

    The wait point has really been entered and the target state has really
    happened before the acquire continues. No new lease is published, no
    lease is recorded, the model is never sent and a lease that was already
    published is never overwritten.
    """
    result = _public_analysis_race(tmp_path, monkeypatch, png_bytes,
                                   point="snapshot", injection=injection,
                                   mechanism="pipe")
    _assert_no_lease_published(result, injection)


@pytest.mark.parametrize("injection", ["float_identity", "bool_identity"])
def test_10_6_the_public_analysis_never_publishes_a_lease_for_a_typed_identity(
        tmp_path, monkeypatch, png_bytes, injection):
    """A typed identity is refused by the real retained reader.

    The identity of the original process is a typed fact: a float and a
    boolean are never an identity. The real reader of the retained pipe
    refuses the frame, the real protocol state records the error and the
    public analysis never publishes a lease.
    """
    result = _public_analysis_race(tmp_path, monkeypatch, png_bytes,
                                   point="inventory", injection=injection,
                                   mechanism="pipe")
    _assert_no_lease_published(result, injection)
    assert result["protocol_errors"], (
        "10-6 DEFECT: the real retained reader did not refuse the typed "
        "identity of the original process: " + str(result["protocol_errors"]))


def test_10_6_the_production_run_retains_the_reservation_when_the_root_was_replaced(
        tmp_path, monkeypatch):
    """A replaced private root is not the root of the generation.

    After the reconciliation of the generations the original private root is
    moved away and another private directory with the same owner and the same
    mode takes its place. The privacy of the current directory is proven and
    the identity of the original root is not, so the final evidence belongs
    to another directory and the run keeps its whole reservation.

    The body of the run is healthy: it reaches its two real debits and the
    only reason of the terminal is the missing identity of the root.
    """
    result = _drive_production_run(tmp_path, monkeypatch, fault="root_replaced")
    authority = result["authority"]
    receipt = json.loads((result["out"] / "receipt.json").read_text())
    assert result["exit_code"] == 1, (
        "10-6 DEFECT: the production run reported a pass although the private "
        "root of the generation was replaced")
    assert receipt.get("known_terminal") is False, receipt.get("known_terminal")
    assert receipt.get("status") == "FAIL_OR_BLOCKED", receipt.get("status")
    assert receipt.get("error_type") is None, (
        "10-6 DEFECT: the body of the run failed before the identity of the "
        "root could be judged: " + str(receipt.get("error_type")))
    assert receipt.get("model_actions") == 2, (
        "10-6 DEFECT: the body of the run did not reach its two real debits: "
        + str(receipt.get("model_actions")))
    assert "settle" not in authority.actions, authority.actions
    assert "retain" in authority.actions, authority.actions
    blocking = json.dumps(receipt.get("blocking") or [], ensure_ascii=False)
    assert "GENERATION_ROOT_EVIDENCE_MISSING" in blocking, (
        "10-6 DEFECT: the run did not name the generation root whose identity "
        "does not belong to the original root: " + blocking)


@pytest.mark.parametrize("injection", ["reader_eof", "reader_cancel", "reader_error",
                                       "occupied_lease"])
def test_10_6_the_public_analysis_never_publishes_a_lease_at_the_inventory_wait_point(
        tmp_path, monkeypatch, png_bytes, injection):
    """The acquire waits at its awaited inventory and the event happens there.

    The end of the retained pipe, the cancelled reader, the failed reader and
    the lease of an earlier job are triggered by the fixture at the wait point
    itself. The earlier refusals that happen before the acquire waits stay as
    they are; they are a different predicate and they are not replaced here.

    The wait point has really been entered and the target state has really
    happened before the acquire continues. No new lease is published, no
    lease is recorded, the model is never sent and a lease that was already
    published is never overwritten.
    """
    result = _public_analysis_race(tmp_path, monkeypatch, png_bytes,
                                   point="inventory", injection=injection,
                                   mechanism="pipe")
    _assert_no_lease_published(result, injection)
