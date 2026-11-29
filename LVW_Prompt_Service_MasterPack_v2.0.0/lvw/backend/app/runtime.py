from __future__ import annotations

import asyncio
import os
from pathlib import Path
from typing import Awaitable, Callable

from .errors import AppError

# The explicit terminal of the retained protocol reader. An unknown drain
# never clears a generation and never settles anything.
PROTOCOL_DRAIN_DRAINED = "DRAINED"
PROTOCOL_DRAIN_UNKNOWN = "UNKNOWN"


class OllamaRuntime:
    PROTOCOL_VERSION = "lvw.runtime/1"
    # Internal bounds. The public HTTP DTO and the Job contract do not change.
    STARTUP_PROBE_ATTEMPTS = 60
    STARTUP_PROBE_INTERVAL = 0.5
    STOP_TIMEOUT_SECONDS = 10
    PROTOCOL_DRAIN_SECONDS = 5

    def __init__(self, provider, executable: Path | None, data_root: Path,
                 spawn: Callable[[], Awaitable[asyncio.subprocess.Process]] | None = None):
        self.provider = provider
        self.executable = executable
        self.data_root = data_root
        self.process: asyncio.subprocess.Process | None = None
        self.last_error: str | None = None
        self._lock = asyncio.Lock()
        self._spawn_override = spawn
        self._log = None
        self._native = None
        self._cleanup_pending = None
        self._cleanup_completed = None
        self._native_history = []
        self._active_job_getter = lambda: None

    def _validate_executable(self) -> Path:
        executable = self.executable
        if executable is None or not executable.is_absolute() or executable.name.lower() != "ollama.exe":
            raise AppError("RUNTIME_NOT_CONFIGURED", "Ollama executable is not configured",
                           status_code=503)
        if not executable.is_file() or executable.is_symlink():
            raise AppError("RUNTIME_NOT_CONFIGURED", "Configured Ollama executable is unavailable",
                           status_code=503)
        return executable

    def _owned(self) -> bool:
        return self.process is not None and self.process.returncode is None

    def current_generation(self) -> dict | None:
        """The identity of the managed generation.

        The frozen admission state table decides this as well. A generation
        that is not admitted has no identity: it is never bound to a lease
        and it never frees the lease of another generation.
        """
        from .native_runtime import native_view
        verdict = self.native_admission()
        if not verdict.get("admitted", True):
            return None
        value = native_view(self._native)
        if not self._owned() or not value:
            return None
        identity = {key: value.get(key) for key in ("nonce", "pid", "birth_ticks")}
        if not all(identity.values()):
            return None
        return identity

    def native_admission(self) -> dict:
        """One internal criterion for the managed native generation.

        The public runtime status, the public analysis admission and the
        generation identity read this very criterion, so the protocol of the
        retained pipe is parsed once and never twice.

        The frozen state table of one generation of this project:

        * no generation of this project keeps the existing external provider
          scope of the product;
        * a generation whose root was not proven, whose job identity was not
          bound to the frames yet, whose listener was never proven on the
          retained pipe, or whose stop has begun is never admitted. The
          readiness of another service on the same port is never the
          readiness of this generation;
        * only a generation with the valid ROOT_READY, JOB_STARTED and
          LISTENING frames of one nonce and one process identity, a live
          original wrapper and no protocol error is admitted;
        * an original wrapper that is gone is never admitted on the pipe
          claim alone. The original owner reconciles the terminal, the disk
          identity, the drained reader and the Job-empty proof and clears the
          generation. Until then the generation keeps its custody;
        * a generation whose terminal is already claimed on the pipe is never
          admitted, not even while the original wrapper is still alive and
          not even when the disk record agrees with the claim;
        * a generation whose retained reader could not be drained is never
          admitted either: its control channel is unproven;
        * a known safe terminal and a reconciled prelaunch refusal are never
          blocked forever.

        The public HTTP DTO and the Job contract do not change: this is an
        internal verdict only.
        """
        from .native_runtime import ProtocolState
        native = self._native
        if self._cleanup_pending is not None:
            # A generation whose cleanup is pending is never admitted and it
            # never carries a new analysis. The custody stays with the owner
            # of the cleanup.
            return {"managed": bool(native), "admitted": False, "usable": False,
                    "failed": True, "reason": "NATIVE_CLEANUP_PENDING"}
        if not native:
            # No generation of this project. The external Ollama scope of the
            # existing product behaviour is unchanged.
            return {"managed": False, "admitted": True, "usable": True,
                    "failed": False, "reason": None}
        state = native.get("pipe_state")
        if not isinstance(state, ProtocolState):
            # A generation without the retained pipe has no trustworthy
            # control channel at all.
            return {"managed": True, "admitted": False, "usable": False,
                    "failed": True, "reason": "NATIVE_CONTROL_CHANNEL_ABSENT"}
        if state.errors:
            # A protocol error makes every fact of this generation unusable.
            return {"managed": True, "admitted": False, "usable": False,
                    "failed": True, "reason": "NATIVE_PROTOCOL_" + state.errors[0]}
        reader_state = native.get("reader_state")
        if reader_state in ("ERROR", "CANCELLED", "ABSENT"):
            # The retained reader lost the observation of this generation. The
            # control channel is unproven until the original owner reconciles
            # it, so nothing of this generation is usable.
            return {"managed": True, "admitted": False, "usable": False,
                    "failed": True, "reason": "NATIVE_READER_" + reader_state}
        if reader_state == "EOF" and self._owned():
            # The retained pipe ended while the original wrapper is still
            # alive. The observation of this generation is lost, so the
            # generation keeps its custody until the original owner
            # reconciles it.
            return {"managed": True, "admitted": False, "usable": False,
                    "failed": True, "reason": "NATIVE_READER_EOF"}
        if native.get("drain") == PROTOCOL_DRAIN_UNKNOWN:
            # The retained reader could not be drained. The control channel of
            # this generation is unproven, so the generation is never admitted
            # and it keeps its custody until the original owner reconciles it.
            return {"managed": True, "admitted": False, "usable": False,
                    "failed": True, "reason": "NATIVE_DRAIN_UNKNOWN"}
        if state.refused():
            # The wrapper proved the failure before any job or original
            # process existed. The generation is reconciled once the original
            # wrapper exited; until then it stays in custody.
            return {"managed": True, "admitted": False, "usable": False,
                    "failed": False, "reason": "PRELAUNCH_REFUSED"}
        if not state.ready():
            # The root was not proven ready on the retained pipe yet. The
            # generation is still starting; it is not an external service.
            return {"managed": True, "admitted": False, "usable": False,
                    "failed": False, "reason": "NATIVE_ROOT_NOT_READY"}
        if state.identity() is None:
            # The root is proven but the identity of the original process is
            # not bound to the frames yet. The generation is still starting.
            return {"managed": True, "admitted": False, "usable": False,
                    "failed": False, "reason": "NATIVE_JOB_IDENTITY_MISSING"}
        if native.get("stop_requested"):
            # The stop of this generation has begun. The intent is registered
            # on this generation before the first await of the stop, so the
            # admission is closed while the answer of the original wrapper is
            # still on its way.
            return {"managed": True, "admitted": False, "usable": False,
                    "failed": False, "reason": "NATIVE_STOP_REQUESTED"}
        if "STOP_REQUESTED" in state.records:
            # The stop of this generation has begun. It never carries a new
            # analysis and it is never public ready.
            return {"managed": True, "admitted": False, "usable": False,
                    "failed": False, "reason": "NATIVE_STOP_REQUESTED"}
        if "JOB_EXITED" in state.records:
            # The pipe claims the terminal of this generation. The claim
            # alone is never the proof, not even while the original wrapper
            # is still alive and not even when the disk record agrees: the
            # original owner has to reconcile the disk identity, the drained
            # reader and the Job-empty proof and to clear the generation.
            # Until then the generation keeps its custody.
            return {"managed": True, "admitted": False, "usable": False,
                    "failed": True, "reason": "NATIVE_TERMINAL_CLAIMED"}
        if not self._owned():
            # The original wrapper is gone. A pipe frame alone never proves
            # the terminal: the original owner has to reconcile the disk
            # identity, the drained reader and the Job-empty proof. Until
            # then the generation keeps its custody and is never admitted.
            return {"managed": True, "admitted": False, "usable": False,
                    "failed": True, "reason": "NATIVE_TERMINAL_UNKNOWN"}
        if "LISTENING" not in state.records:
            # The original process is alive but its listener was never proven
            # on the retained pipe. The generation is still starting.
            return {"managed": True, "admitted": False, "usable": False,
                    "failed": False, "reason": "NATIVE_LISTENER_NOT_PROVEN"}
        return {"managed": True, "admitted": True, "usable": True,
                "failed": False, "reason": None}

    def _control_blocked(self) -> bool:
        return self._cleanup_pending is not None or getattr(self.provider, "_lease", None) is not None

    async def status(self) -> dict:
        readiness = await self.provider.readiness()
        owned = self._owned()
        from .native_runtime import native_view
        native = native_view(self._native)
        # The one internal criterion of the managed generation. The public
        # analysis admission reads the very same verdict.
        verdict = self.native_admission()
        managed = bool(self._native)
        unresolved = managed and native.get("state") != "exited" and not owned
        # A managed generation is ready only when the state table admits it.
        # The readiness of another service on the same port is never the
        # readiness of this generation.
        native_ready = (not managed) or (bool(verdict.get("admitted"))
                                         and native.get("listener_owned") is True)
        lease = getattr(self.provider, "_lease", None)
        retained = lease is not None and (not isinstance(lease, tuple) or not lease or lease[0] != self._active_job_getter())
        pending = self._cleanup_pending is not None or retained
        failed = bool(verdict.get("failed"))
        usable = bool(verdict.get("usable", True))
        denied = managed and not verdict.get("admitted", True)
        # The specific cause of a closed admission. The compatible field
        # keeps its old value, so an old reader still sees the same summary,
        # but the concrete reason is no longer lost behind one sentence.
        if readiness["ready"]:
            model_registered = True
        elif readiness["reason"] == "MODEL_NOT_INSTALLED":
            # The service answered and named the model as absent. That is the
            # only reason that proves that the model is not registered.
            model_registered = False
        else:
            # An unreachable service, an ambiguous identity and a failed
            # registry read cannot answer the question. An unknown fact is
            # never a false one.
            model_registered = None
        admission_reason = None
        if self._cleanup_pending is not None:
            admission_reason = "NATIVE_CLEANUP_PENDING"
        elif retained:
            admission_reason = "LEASE_RETAINED"
        elif denied:
            admission_reason = verdict.get("reason") or "GENERATION_UNADMITTED"
        elif failed:
            admission_reason = verdict.get("reason") or "GENERATION_UNPROVED"
        elif unresolved:
            admission_reason = "GENERATION_TERMINAL_UNKNOWN"
        if unresolved or pending or failed:
            state = "error"
        elif readiness["ready"]:
            state = "ready" if owned and native_ready else "starting" if owned else "external"
        elif owned:
            state = "starting"
        elif readiness["reason"] != "OLLAMA_UNAVAILABLE":
            state = "external"
        elif self.last_error:
            state = "error"
        else:
            state = "stopped"
        return {
            "protocol": self.PROTOCOL_VERSION,
            "lvw": {"state": "ready"},
            "ollama": {
                "state": state,
                "reachable": readiness["reason"] != "OLLAMA_UNAVAILABLE",
                "model": readiness["model"],
                # The model is registered on the service. That is a different
                # fact from the admission of this product. An unreachable
                # service cannot answer the question, so the fact is unknown
                # there and never a false one.
                "model_registered": model_registered,
                "model_ready": readiness["ready"] and not pending and usable,
                "model_loaded": readiness.get("loaded", False),
                "admission_reason": admission_reason,
                "managed": owned,
                "pid": native.get("pid", self.process.pid) if owned else None,
                "reason": "RESOURCE_RELEASE_PENDING" if pending or failed or denied else readiness["reason"],
                "last_error": "RESOURCE_RELEASE_PENDING" if unresolved or pending else (verdict.get("reason") if failed else self.last_error),
            },
            "actions": {
                "can_start": readiness["reason"] == "OLLAMA_UNAVAILABLE" and not owned and not unresolved and not self._control_blocked() and not failed,
                "can_reset": owned and not self._control_blocked(),
                # A generation of this product whose original wrapper is gone
                # can still be reconciled by the original owner through the
                # stop of this runtime. That is a check of **this** generation:
                # it is not a new analysis and it does not release the
                # custody before the proof is complete.
                "can_stop": (owned or (managed and not owned)) and not self._control_blocked(),
            },
        }

    async def _spawn(self) -> asyncio.subprocess.Process:
        if self._spawn_override:
            return await self._spawn_override()
        executable = self._validate_executable()
        log_root = self.data_root / "runtime"  # hint only; native controls use an owner-private generation root.
        env = os.environ.copy()
        env.update({"OLLAMA_HOST": "http://127.0.0.1:11434", "OLLAMA_NO_CLOUD": "true",
                    "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"})
        # A Win32 executable does not inherit arbitrary Linux env values.
        # /w forwards these process-local values from WSL to Windows; no registry/config writes.
        forwarded = {"OLLAMA_HOST", "OLLAMA_NO_CLOUD", "NO_PROXY"}
        entries = [value for value in env.get("WSLENV", "").split(":")
                   if value and value.split("/", 1)[0].upper() not in forwarded]
        env["WSLENV"] = ":".join(entries + [name + "/w" for name in sorted(forwarded)])
        from .native_runtime import ProtocolState, prepare
        try:
            self._native = prepare(log_root, executable)
        except (OSError, ValueError) as error:
            # An unusable private root is a start failure, never a bare
            # FileNotFoundError that hides the real cause.
            raise AppError("RUNTIME_START_FAILED", "Ollama private generation root unavailable",
                           status_code=503, details={"reason": type(error).__name__}) from error
        self._native_history.append(self._native)
        self._native["pipe_state"] = ProtocolState(self._native["nonce"])
        # The reader and the stop intent of this generation are explicit
        # facts. They are never inferred from a missing value.
        self._native["reader_state"] = "STARTING"
        self._native["reader_consumed"] = False
        self._native["stop_requested"] = False
        process = await asyncio.create_subprocess_exec(*self._native["argv"],
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE, env=env)
        native = self._native
        native["protocol_task"] = asyncio.create_task(self._read_protocol(process, native))
        native["stderr_task"] = asyncio.create_task(self._read_stderr(process, native))
        return process

    async def _read_protocol(self, process, native) -> None:
        """The separate protocol reader owns the retained stdout pipe."""
        from .native_runtime import ProtocolState
        state = native.get("pipe_state")
        stdout = getattr(process, "stdout", None)
        if not isinstance(state, ProtocolState) or stdout is None:
            # There is no reader at all. The observation of this generation is
            # unproven and its custody stays with the original owner.
            native["reader_state"] = "ABSENT"
            return
        native["reader_state"] = "READING"
        try:
            while True:
                line = await stdout.readline()
                if not line:
                    # The end of the retained pipe is a normal terminal
                    # observation of the reader, never a protocol error.
                    native["reader_state"] = "EOF"
                    native["reader_consumed"] = True
                    return
                state.feed_line(line)
        except asyncio.CancelledError:
            # A cancelled reader is an explicit fact. It is never silently
            # read as a finished observation.
            native["reader_state"] = "CANCELLED"
            raise
        except BaseException as error:
            native["reader_state"] = "ERROR"
            state.errors.append("PROTOCOL_READER_" + type(error).__name__)

    async def _read_stderr(self, process, native) -> None:
        """Wrapper diagnostics stay in memory. Nothing is written to a root."""
        stderr = getattr(process, "stderr", None)
        if stderr is None:
            return
        tail = bytearray()
        try:
            while True:
                chunk = await stderr.read(4096)
                if not chunk:
                    break
                tail.extend(chunk)
                if len(tail) > 4096:
                    del tail[:-4096]
        except asyncio.CancelledError:
            raise
        except BaseException:
            pass
        finally:
            native["stderr_tail"] = bytes(tail).decode("utf-8", "replace")

    def _listener_owned(self) -> bool:
        from .native_runtime import ProtocolState, native_view
        native = self._native
        if not native:
            return True
        state = native.get("pipe_state")
        if isinstance(state, ProtocolState):
            # A protocol error makes no listener fact usable.
            return state.ok() and "LISTENING" in state.records
        return native_view(native).get("listener_owned") is True

    def _generation_failure(self) -> str:
        """Why the original wrapper is gone, without inventing a terminal."""
        from .native_runtime import ProtocolState
        native = self._native
        state = native.get("pipe_state") if native else None
        if isinstance(state, ProtocolState):
            if state.errors:
                return "NATIVE_PROTOCOL_" + state.errors[0]
            if state.refused():
                return "PRELAUNCH_REFUSED"
            if "JOB_STARTED" in state.records:
                return "NATIVE_JOB_STARTED_TERMINAL_UNKNOWN"
            if state.ready():
                return "NATIVE_ROOT_READY_TERMINAL_UNKNOWN"
            return "NATIVE_TERMINAL_UNKNOWN"
        return "NATIVE_TERMINAL_UNKNOWN"

    async def _send_stop(self, native, process) -> str:
        """Deliver the bounded stop nonce on the original wrapper pipe only."""
        from .native_runtime import ProtocolState
        state = native.get("pipe_state")
        if not isinstance(state, ProtocolState):
            return "LEGACY_NO_PIPE"
        # The stop intent of THIS generation is registered synchronously, before
        # the first await and before the pipe write. The admission of this
        # generation is closed while the answer of the original wrapper is
        # still on its way; it is never waited for.
        native["stop_requested"] = True
        stdin = getattr(process, "stdin", None)
        if stdin is None:
            state.notes.append("STOP_CHANNEL_ABSENT")
            return "NO_CHANNEL"
        nonce = native.get("nonce")
        if not isinstance(nonce, str) or not nonce:
            state.notes.append("STOP_NONCE_ABSENT")
            return "NO_NONCE"
        try:
            stdin.write((nonce + "\n").encode("ascii"))
            # The write and its flush are bounded. A pipe that never accepts
            # the nonce is a broken control channel, never a success.
            await asyncio.wait_for(stdin.drain(), timeout=self.STOP_TIMEOUT_SECONDS)
        except (BrokenPipeError, ConnectionResetError):
            # A broken pipe is judged together with the held process exit and
            # the protocol state. It is never an unconditional success.
            state.notes.append("STOP_PIPE_BROKEN")
            return "BROKEN"
        except asyncio.TimeoutError:
            state.notes.append("STOP_PIPE_TIMEOUT")
            return "BROKEN"
        except (OSError, UnicodeError) as error:
            state.notes.append("STOP_PIPE_" + type(error).__name__)
            return "BROKEN"
        return "SENT"

    @staticmethod
    def _caller_is_cancelled() -> bool:
        """Is the cancellation of the current task requested?

        The cancellation of the retained reader and the cancellation of the
        caller are two different facts. Only the caller owns its own
        cancellation, and only the caller may swallow it.
        """
        current = asyncio.current_task()
        if current is None:
            return False
        cancelling = getattr(current, "cancelling", None)
        if cancelling is None:
            return False
        try:
            return cancelling() > 0
        except Exception:  # noqa: BLE001 - an unreadable counter is no cancel
            return False

    async def _drain_protocol(self, native) -> str:
        """Drain the retained protocol reader. The terminal is explicit.

        DRAINED means the reader reached the end of the retained pipe.
        UNKNOWN means it could not be drained; the generation then stays in
        custody and is never settled on an unknown terminal. A missing reader
        record is never a drained reader.

        A cancelled reader is an unknown reader terminal and it keeps the
        custody. A cancelled caller is never swallowed: the cancellation
        propagates unchanged, and the unknown drain is recorded before it
        does.
        """
        if not native:
            return PROTOCOL_DRAIN_UNKNOWN
        task = native.get("protocol_task")
        if task is not None:
            try:
                await asyncio.wait_for(asyncio.shield(task), timeout=self.PROTOCOL_DRAIN_SECONDS)
            except asyncio.CancelledError:
                # The terminal of the retained pipe is unknown. The fact is
                # recorded before anything else, so neither a cancelled
                # caller nor a cancelled reader can lose it.
                native["drain"] = PROTOCOL_DRAIN_UNKNOWN
                if self._caller_is_cancelled():
                    # The current task was cancelled. The cancellation is
                    # never swallowed and never read as a drained reader.
                    raise
                if task.cancelled():
                    # The retained reader itself was cancelled. Its terminal
                    # is unknown and the custody stays with the owner.
                    return PROTOCOL_DRAIN_UNKNOWN
                raise
            except Exception:
                # The terminal of the retained pipe is unknown. The fact stays
                # on the generation, so the admission of this generation stays
                # closed until the original owner reconciles it.
                native["drain"] = PROTOCOL_DRAIN_UNKNOWN
                return PROTOCOL_DRAIN_UNKNOWN
        if native.get("reader_consumed") is not True:
            # The retained pipe was never read to its end. Without that record
            # the reader is unproven and the custody stays with the owner.
            native["drain"] = PROTOCOL_DRAIN_UNKNOWN
            return PROTOCOL_DRAIN_UNKNOWN
        native["drain"] = PROTOCOL_DRAIN_DRAINED
        return PROTOCOL_DRAIN_DRAINED

    def _reconciled_refusal(self, native, process) -> bool:
        """A refusal proven before the job and an exited original wrapper.

        Only this state may be reported as reconciled. Every other failure,
        every protocol error and every unknown terminal keeps the generation
        in custody.
        """
        from .native_runtime import ProtocolState
        state = native.get("pipe_state") if native else None
        if not isinstance(state, ProtocolState):
            return False
        if state.errors or not state.refused():
            return False
        return process is not None and process.returncode is not None

    async def _stop_native(self, process) -> None:
        """Stop through the original pipe, then prove the original terminal."""
        from .native_runtime import ProtocolState, native_view
        native = self._native
        state = native.get("pipe_state") if native else None
        if not isinstance(state, ProtocolState):
            # A generation without the retained pipe has no admissible control
            # channel. No control file is written into any root in that case.
            raise AppError("RESOURCE_RELEASE_PENDING", "本轮Windows原进程控制通道缺失", status_code=503)
        # The stop intent of this generation is registered before the pipe is
        # written and before the first await of the stop.
        native["stop_requested"] = True
        if self._owned():
            # The original wrapper is still alive: the stop request travels on
            # its own control pipe and the original owner waits for its exit.
            await self._send_stop(native, process)
            try:
                if process is not None:
                    await asyncio.wait_for(process.wait(), timeout=self.STOP_TIMEOUT_SECONDS)
            except asyncio.TimeoutError as error:
                raise AppError("RESOURCE_RELEASE_PENDING", "本轮Windows模型进程退出未确认", status_code=503) from error
        else:
            # The original wrapper is already gone. **Nothing** is written
            # into a dead pipe. The owner only waits for the process it
            # already owns, and the terminal is judged by the frames that are
            # there, the drained reader and the disk record of the very same
            # identity.
            try:
                if process is not None:
                    await asyncio.wait_for(process.wait(), timeout=self.STOP_TIMEOUT_SECONDS)
            except asyncio.TimeoutError as error:
                raise AppError("RESOURCE_RELEASE_PENDING", "本轮Windows模型进程退出未确认", status_code=503) from error
        drain = await self._drain_protocol(native)
        if drain != PROTOCOL_DRAIN_DRAINED:
            # The retained pipe was not read to its end. The generation keeps
            # its custody and nothing is settled on it.
            raise AppError("RESOURCE_RELEASE_PENDING", "本轮Windows原进程协议未排空", status_code=503)
        if state.errors:
            raise AppError("RESOURCE_RELEASE_PENDING", "本轮Windows原进程协议异常", status_code=503)
        if self._reconciled_refusal(native, process):
            # The wrapper proved the failure before any job or original
            # process existed and has exited. Nothing is pending.
            self._native = None
            return
        if state.terminal() is None:
            raise AppError("RESOURCE_RELEASE_PENDING", "本轮Windows原进程终态证明缺失", status_code=503)
        view = native_view(native)
        if view.get("state") != "exited":
            raise AppError("RESOURCE_RELEASE_PENDING", "本轮Windows原进程终态证明缺失", status_code=503)
        self._native = None

    async def _close_control_channel(self, process) -> None:
        """Close the retained write end of a finished original process.

        The write end of the original pipe belongs to the event loop that
        created it. It is closed inside that loop, so its transport never
        outlives the loop that owns it. No control write happens on any root
        and no fact of the generation is removed by this.
        """
        stdin = getattr(process, "stdin", None)
        if stdin is None:
            return
        close = getattr(stdin, "close", None)
        if close is None:
            return
        try:
            close()
        except (OSError, RuntimeError):
            return

    async def _stop_owned(self) -> None:
        process = self.process
        try:
            if self._native:
                await self._stop_native(process)
            elif process is not None and process.returncode is None:
                process.terminate()
            if process is None:
                return
            try:
                await asyncio.wait_for(process.wait(), timeout=self.STOP_TIMEOUT_SECONDS)
            except asyncio.TimeoutError:
                process.kill()
                await process.wait()
            self.process = None
            if self._log:
                self._log.close()
                self._log = None
        finally:
            if process is not None and process.returncode is not None:
                # The original process is gone. Its retained write end is
                # closed here, inside the live event loop that owns it.
                await self._close_control_channel(process)

    async def start(self) -> dict:
        async with self._lock:
            if self._control_blocked():
                raise AppError("RESOURCE_RELEASE_PENDING", "请先完成资源清理终态核对", status_code=409)
            current = await self.status()
            if self._native and not self._owned():
                await self._stop_owned()
            if current["ollama"]["model_ready"]:
                return current
            if self._owned():
                raise AppError("RUNTIME_STARTING", "Ollama is already starting", status_code=409,
                               retryable=True)
            if current["ollama"]["reachable"]:
                raise AppError("RUNTIME_NOT_OWNED", "An external Ollama already owns the port",
                               status_code=409, details={"reason": current["ollama"]["reason"]})
            self._validate_executable()
            self.last_error = None
            self.process = await self._spawn()
            for _ in range(self.STARTUP_PROBE_ATTEMPTS):
                if self.process.returncode is not None:
                    # The protocol reader must reach the end of the retained
                    # pipe before the exit can be classified.
                    drain = await self._drain_protocol(self._native)
                    reason = self._generation_failure()
                    self.last_error = f"OLLAMA_EXITED_{self.process.returncode}"
                    if drain == PROTOCOL_DRAIN_DRAINED and reason == "PRELAUNCH_REFUSED":
                        # The wrapper proved it failed before any job or original
                        # process existed and has exited. The same reconciliation
                        # runs in close and in the timeout cleanup.
                        await self._stop_owned()
                        raise AppError("RUNTIME_START_FAILED", "Ollama generation root was refused",
                                       status_code=503, details={"reason": "PRELAUNCH_REFUSED"})
                    await self._stop_owned()
                    raise AppError("RUNTIME_START_FAILED", "Ollama exited during startup",
                                   status_code=503, details={"reason": reason})
                readiness = await self.provider.readiness()
                if readiness["ready"] and self._listener_owned():
                    return await self.status()
                await asyncio.sleep(self.STARTUP_PROBE_INTERVAL)
            self.last_error = "OLLAMA_START_TIMEOUT"
            await self._stop_owned()
            raise AppError("RUNTIME_START_FAILED", "Ollama startup timed out", status_code=503,
                           details={"reason": self.last_error})

    async def stop(self) -> dict:
        async with self._lock:
            if self._control_blocked():
                raise AppError("RESOURCE_RELEASE_PENDING", "请先完成资源清理终态核对", status_code=409)
            if not self._owned() and not self._native:
                readiness = await self.provider.readiness()
                if readiness["reason"] != "OLLAMA_UNAVAILABLE":
                    # The service of this port answers and it is not a
                    # generation of this product. The ownership is judged by
                    # the reachability of the service, never by the readiness
                    # of its model. No control request goes to it.
                    raise AppError("RUNTIME_NOT_OWNED", "Ollama was not started by LVW",
                                   status_code=409)
                return await self.status()
            await self._stop_owned()
            self.last_error = None
            for _ in range(20):
                readiness = await self.provider.readiness()
                if readiness["reason"] == "OLLAMA_UNAVAILABLE":
                    break
                await asyncio.sleep(0.25)
            return await self.status()

    async def reset(self) -> dict:
        async with self._lock:
            if self._control_blocked():
                raise AppError("RESOURCE_RELEASE_PENDING", "请先完成资源清理终态核对", status_code=409)
            if not self._owned():
                raise AppError("RUNTIME_NOT_OWNED", "Only an LVW-managed Ollama can be reset",
                               status_code=409)
            await self._stop_owned()
            self.last_error = None
        return await self.start()

    async def cleanup_resources(self) -> dict:
        from .resource_cleanup import cleanup
        return await cleanup(self)

    async def close(self) -> None:
        async with self._lock:
            await self._stop_owned()
