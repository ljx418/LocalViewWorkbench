"""The narrow ComfyUI lifecycle owner.

This product may start the local ComfyUI of the registered root and it may
stop the process tree it created itself. Everything else stays outside: an
external service is never taken over, never killed by name and never judged
by a port or an HTTP 200.

The ownership proof is the existing native primitive: a private Windows job
owns every descendant of the started process, the birth time of the original
process is bound to the frames of the retained control pipe, and the terminal
proof of the stop is the empty job of that same generation.
"""
from __future__ import annotations

import asyncio
import os
from pathlib import Path
from urllib.parse import urlsplit

from .errors import AppError
from .engine_preview import resolve_host_path

PROTOCOL_VERSION = "lvw.comfy-runtime/1"
# The custom nodes this project's fixed graph needs. Every other custom node
# of the machine stays off. This management mode only serves the reverse
# engineering graph of this product; it does not change the service of any
# other user.
WHITELIST = ("ComfyUI-ReaVideoBreakdown", "ComfyUI-Custom-Scripts")
LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost"}
STARTUP_PROBE_ATTEMPTS = 120
STARTUP_PROBE_INTERVAL = 0.5
STOP_TIMEOUT_SECONDS = 15
DRAIN_SECONDS = 5

STATE_STOPPED = "stopped"
STATE_STARTING = "starting"
STATE_READY = "ready"
STATE_STOPPING = "stopping"
STATE_EXTERNAL = "external"
STATE_FAILED = "failed"
STATE_UNKNOWN = "unknown"


class ComfyRuntime:
    """The lifecycle of the ComfyUI service that this product may own."""

    PROTOCOL_VERSION = PROTOCOL_VERSION
    # The bounds of the startup observation. They are internal; the public
    # DTO does not change.
    STARTUP_PROBE_ATTEMPTS = STARTUP_PROBE_ATTEMPTS
    STARTUP_PROBE_INTERVAL = STARTUP_PROBE_INTERVAL

    def __init__(self, settings, previews, data_root: Path, spawn=None):
        self.settings = settings
        self.previews = previews
        self.data_root = data_root
        self.process: asyncio.subprocess.Process | None = None
        self._native = None
        self._lock = asyncio.Lock()
        self._spawn_override = spawn
        self._prepare_override = None
        self.last_error: str | None = None
        self._stopping = False

    # ---- configuration --------------------------------------------------
    def configuration(self) -> dict:
        """The launch configuration of the applied connection.

        Only the registered root of the applied connection and the python of
        that installation are used. A request never chooses a path, a
        command or a port.
        """
        connection = self.previews.connection()
        if not connection.get("enabled"):
            raise AppError("COMFY_RUNTIME_NOT_CONFIGURED", "本机 Comfy 连接未启用",
                           status_code=503)
        root_id = connection.get("root_id")
        location = self.previews.location(root_id) if root_id else None
        if location is None:
            raise AppError("COMFY_RUNTIME_NOT_CONFIGURED", "本机 Comfy 根目录未登记",
                           status_code=503)
        root = resolve_host_path(location["root"])
        endpoint = connection.get("endpoint") or ""
        parts = urlsplit(endpoint if "//" in endpoint else "http://" + endpoint)
        host = (parts.hostname or "").lower()
        if host not in LOOPBACK_HOSTS:
            raise AppError("COMFY_RUNTIME_NOT_CONFIGURED",
                           "只允许管理本机回环地址上的 Comfy 服务", status_code=503)
        if parts.port is None:
            raise AppError("COMFY_RUNTIME_NOT_CONFIGURED", "连接地址没有端口，无法启动本机 Comfy",
                           status_code=503)
        try:
            port = int(parts.port)
        except (TypeError, ValueError):
            raise AppError("COMFY_RUNTIME_NOT_CONFIGURED", "连接地址没有有效端口",
                           status_code=503) from None
        if not 1 <= port <= 65535:
            raise AppError("COMFY_RUNTIME_NOT_CONFIGURED", "连接端口超出范围",
                           status_code=503)
        python = resolve_host_path(self.settings.comfy_python)
        main = root / "main.py"
        if not python.is_file() or python.is_symlink():
            raise AppError("COMFY_RUNTIME_NOT_CONFIGURED", "配套的 Python 不存在，无法启动 Comfy",
                           status_code=503, details={"python": str(python)})
        if not main.is_file() or main.is_symlink():
            raise AppError("COMFY_RUNTIME_NOT_CONFIGURED", "本机 Comfy 的 main.py 不存在，无法启动",
                           status_code=503, details={"main": str(main)})
        if not (root / "input").is_dir():
            raise AppError("COMFY_RUNTIME_NOT_CONFIGURED", "本机 Comfy 缺少 input 目录，无法启动",
                           status_code=503, details={"root": str(root)})
        return {"root_id": root_id, "endpoint": endpoint, "host": host, "port": port,
                "root": root, "python": python, "main": main}

    def command(self, config: dict) -> str:
        """The fixed argv of this product's Comfy.

        The loopback address and the port are the ones of the applied
        connection. The user and the temp directory are private to the
        generation. The input and the output directory stay the ones of the
        root, so the per run token directories of the preview keep working.
        """
        from .native_runtime import windows
        listen = "127.0.0.1" if config["host"] == "localhost" else config["host"]
        whitelist = " ".join(WHITELIST)
        # Every path that leaves this process is a native path of the host
        # that runs the service. The private root is mapped by the native
        # entry itself; the main script is mapped here.
        main = windows(config["main"])
        # The user site of this machine shadows the packages of the very same
        # installation (a pydantic of another version). The managed service
        # ignores the user site, so it uses the packages of its own python.
        # The flag comes before the script, exactly like the diagnostic that
        # proved it.
        return ("-s \"{main}\" --listen {listen} --port {port} --disable-auto-launch --offline "
                "--disable-all-custom-nodes --whitelist-custom-nodes {whitelist} "
                "--user-directory \"{{private_root}}\\user\" "
                "--temp-directory \"{{private_root}}\\temp\"").format(
            main=main, listen=listen, port=config["port"], whitelist=whitelist)

    # ---- facts ----------------------------------------------------------
    def _owned(self) -> bool:
        return self._native is not None and self.process is not None \
            and self.process.returncode is None

    def _view(self) -> dict:
        from .native_runtime import native_view
        return native_view(self._native) if self._native else {}

    def _diagnostic(self) -> str | None:
        """The own stderr of the generation, bounded and plain.

        The text is the diagnosis of the user for a failed start. It is
        never a ready signal and it is kept short: no markup, no file, no
        unbounded output.
        """
        native = self._native
        if not native:
            return None
        tail = native.get("stderr_tail")
        if not tail:
            path = native.get("stderr")
            try:
                if path is not None and Path(path).is_file():
                    data = Path(path).read_bytes()
                    tail = data[-2048:].decode("utf-8", "replace")
            except OSError:
                tail = None
        if not tail:
            return None
        text = "".join(ch for ch in str(tail) if ch == "\n" or ch == "\t" or ord(ch) >= 32)
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        return "\n".join(lines[-6:])[-600:] or None

    def _verdict(self) -> dict:
        """One pure verdict of the generation of this product.

        The verdict reads the frames of the retained pipe, the state of its
        reader and the identity that the job frame bound. It writes nothing
        and it clears nothing.
        """
        native = self._native
        empty = {"generation": False, "custody": False, "managed": False, "ready": False,
                 "releasable": False, "refusal": None, "terminal": False,
                 "reason": None, "identity": None}
        if native is None:
            return empty
        from .native_runtime import ProtocolState
        state = native.get("pipe_state")
        if not isinstance(state, ProtocolState):
            return {**empty, "generation": True, "custody": True,
                    "reason": "PROTOCOL_ABSENT"}
        reader = native.get("reader_state")
        eof = reader == "EOF" and native.get("reader_consumed") is True
        reader_lost = reader in {"EOF", "ERROR", "CANCELLED", "ABSENT"} and not eof
        identity = state.identity()
        refusal = state.records.get("PRELAUNCH_REFUSED") if state.refused() else None
        terminal = state.terminal()
        wrapper_gone = self.process is None or self.process.returncode is not None
        # A prelaunch refusal before the job frame proves that no child of
        # this generation ever existed. It releases this generation only.
        prelaunch = refusal is not None and "JOB_STARTED" not in state.records
        releasable = (prelaunch and eof and wrapper_gone) or (terminal is not None and eof)
        managed = bool(identity) and not wrapper_gone and not reader_lost and state.ok()
        ready = bool(managed and terminal is None and "LISTENING" in state.records)
        reason = None
        if refusal is not None:
            reason = str(refusal.get("reason") or "PRELAUNCH_REFUSED")
        elif reader_lost:
            reason = "READER_LOST"
        elif not state.ok():
            reason = "PROTOCOL_ERROR"
        elif identity is None:
            reason = "IDENTITY_UNBOUND"
        return {"generation": True, "custody": not releasable, "managed": managed,
                "ready": ready, "releasable": releasable, "refusal": refusal,
                "terminal": terminal is not None, "reason": reason, "identity": identity,
                "prelaunch": prelaunch, "eof": eof, "wrapper_gone": wrapper_gone}

    def _release(self) -> None:
        """The custody of a settled generation is given back."""
        self._native = None
        self.process = None

    async def reachable(self) -> bool:
        """Whether the configured endpoint answers right now."""
        try:
            return bool(await self.previews.reachable())
        except AppError:
            return False

    @staticmethod
    def _start_admission(queue: bool | None, reachable: bool) -> tuple[bool, str | None]:
        """The one criterion of the start admission.

        A positive busy observation blocks the start, also when the rest of
        the service cannot be read. An unknown queue blocks the start only
        when an existing service is reachable: a service that does not exist
        at all may be started, and the native prelaunch proves that the port
        is free before any child of this generation exists.

        The stop and the restart are stricter: they need an explicitly idle
        queue and a proven own generation.
        """
        if queue is True:
            return False, "COMFY_QUEUE_BUSY"
        if queue is None and reachable:
            return False, "COMFY_QUEUE_UNKNOWN"
        return True, None

    def _configuration_problem(self) -> str | None:
        """Why the service of this product cannot be started right now."""
        try:
            self.configuration()
        except AppError as error:
            return error.message or error.code
        return None

    async def status(self) -> dict:
        verdict = self._verdict()
        if verdict["releasable"]:
            # A settled generation gives its custody back and nothing of it
            # is shown as running.
            self._release()
            verdict = self._verdict()
        owned = verdict["managed"]
        reachable = await self.reachable()
        connection = self.previews.connection()
        reason = verdict["reason"]
        if self._stopping:
            state = STATE_STOPPING
        elif verdict["ready"] and reachable:
            state = STATE_READY
        elif owned:
            state = STATE_STARTING
        elif verdict["generation"]:
            # A generation whose terminal is unknown is unknown. It is never
            # a settled stop and never a cached ready.
            state = STATE_UNKNOWN
        elif reachable:
            state = STATE_EXTERNAL
            reason = "EXTERNAL_SERVICE"
        elif self.last_error:
            state = STATE_FAILED
            reason = reason or self.last_error
        else:
            state = STATE_STOPPED
        busy = self.previews.busy()
        try:
            queue = await self.previews.queue_busy()
        except Exception:
            queue = None
        queue_holds = queue is not False
        problem = self._configuration_problem()
        # The start uses the very criterion of the start itself, so the flag
        # of the page and the answer of the start never disagree.
        start_allowed, start_reason = self._start_admission(queue, reachable)
        if problem:
            reason = problem
        elif state == STATE_EXTERNAL:
            reason = "EXTERNAL_SERVICE"
        elif busy:
            reason = "PREVIEW_BUSY"
        elif not start_allowed:
            reason = start_reason
        elif owned and queue_holds:
            # The stop and the restart of an own generation need an
            # explicitly idle queue.
            reason = "COMFY_QUEUE_BUSY" if queue else "COMFY_QUEUE_UNKNOWN"
        actions = {
            "can_start": (not owned and not verdict["generation"] and not reachable
                          and not busy and start_allowed and not problem
                          and not self._stopping),
            "can_stop": owned and not busy and not queue_holds,
            "can_reset": owned and not busy and not queue_holds,
        }
        if state == STATE_EXTERNAL:
            actions["can_start"] = False
            actions["can_stop"] = False
            actions["can_reset"] = False
        return {
            "protocol": self.PROTOCOL_VERSION,
            "service": {
                "state": state,
                "reachable": reachable,
                "managed": owned,
                "pid": (verdict["identity"] or {}).get("pid") if owned else None,
                "root_id": connection.get("root_id"),
                "endpoint": connection.get("endpoint"),
                "reason": reason,
                "last_error": self.last_error,
            },
            "actions": {
                "can_start": actions["can_start"],
                "can_stop": actions["can_stop"],
                "can_reset": actions["can_reset"],
                "reason": reason,
            },
        }

    def owns_generation(self) -> bool:
        """Whether this product still owns a generation of the service.

        A configuration change is refused while this is true: the ownership of
        the running process must never be lost by editing a connection.
        """
        return self._native is not None

    async def _spawn(self) -> asyncio.subprocess.Process:
        config = self.configuration()
        from .native_runtime import ProtocolState, prepare_command
        try:
            if self._prepare_override is not None:
                native = self._prepare_override(config)
            else:
                native = prepare_command(self.data_root / "runtime", config["python"],
                                         self.command(config), config["root"], config["port"])
        except (OSError, ValueError) as error:
            raise AppError("COMFY_RUNTIME_START_FAILED", "Comfy 私有启动根不可用",
                           status_code=503, details={"reason": type(error).__name__}) from error
        self._native = native
        native["pipe_state"] = ProtocolState(native["nonce"])
        native["reader_state"] = "STARTING"
        native["reader_consumed"] = False
        native["stop_requested"] = False
        env = os.environ.copy()
        if self._spawn_override is not None:
            process = await self._spawn_override()
        else:
            process = await asyncio.create_subprocess_exec(
                *native["argv"], stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE, env=env)
        native["protocol_task"] = asyncio.create_task(self._read_protocol(process, native))
        native["stderr_task"] = asyncio.create_task(self._read_stderr(process, native))
        return process

    async def _read_protocol(self, process, native) -> None:
        from .native_runtime import ProtocolState
        state = native.get("pipe_state")
        stdout = getattr(process, "stdout", None)
        if not isinstance(state, ProtocolState) or stdout is None:
            native["reader_state"] = "ABSENT"
            return
        native["reader_state"] = "READING"
        try:
            while True:
                line = await stdout.readline()
                if not line:
                    native["reader_state"] = "EOF"
                    native["reader_consumed"] = True
                    return
                state.feed_line(line)
        except asyncio.CancelledError:
            native["reader_state"] = "CANCELLED"
            raise
        except BaseException as error:
            native["reader_state"] = "ERROR"
            state.errors.append("PROTOCOL_READER_" + type(error).__name__)

    async def _read_stderr(self, process, native) -> None:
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

    async def _send_stop(self, native, process) -> None:
        """One bounded line on the original control pipe of this generation."""
        stdin = getattr(process, "stdin", None)
        if stdin is None:
            raise AppError("COMFY_RUNTIME_STOP_UNPROVEN", "本轮 Windows 原进程控制通道缺失",
                           status_code=503)
        native["stop_requested"] = True
        try:
            stdin.write((native["nonce"] + "\n").encode("utf-8"))
            await stdin.drain()
        except (OSError, RuntimeError) as error:
            raise AppError("COMFY_RUNTIME_STOP_UNPROVEN", "停止请求没有送达原进程控制通道",
                           status_code=503) from error

    async def _settle(self) -> bool:
        """Give the custody back when the terminal of this generation is proven.

        Only a proven refusal before the job frame and a proven Job-empty
        terminal release the custody. Everything else keeps it.
        """
        from .native_runtime import ProtocolState
        native = self._native
        state = native.get("pipe_state") if native else None
        if not isinstance(state, ProtocolState):
            return False
        reader = native.get("protocol_task")
        if reader is not None:
            try:
                await asyncio.wait_for(asyncio.shield(reader), timeout=DRAIN_SECONDS)
            except (asyncio.TimeoutError, asyncio.CancelledError):
                pass
        verdict = self._verdict()
        if verdict["releasable"]:
            self._release()
            return True
        return False

    async def _stop_owned(self) -> None:
        """Stop this generation and prove that its process tree is gone."""
        from .native_runtime import ProtocolState
        process = self.process
        native = self._native
        state = native.get("pipe_state") if native else None
        if not isinstance(state, ProtocolState):
            raise AppError("COMFY_RUNTIME_STOP_UNPROVEN", "本轮 Windows 原进程控制通道缺失",
                           status_code=503)
        verdict = self._verdict()
        if verdict["prelaunch"]:
            # No child of this generation ever existed. There is no pipe to
            # write a stop request into.
            await self._settle()
            if self._native is None:
                return
        await self._send_stop(native, process)
        try:
            if process is not None:
                await asyncio.wait_for(process.wait(), timeout=STOP_TIMEOUT_SECONDS)
        except asyncio.TimeoutError as error:
            raise AppError("COMFY_RUNTIME_STOP_UNPROVEN", "本轮 Windows Comfy 进程退出未确认",
                           status_code=503) from error
        # The retained pipe is read to its end before the terminal is judged.
        reader = native.get("protocol_task")
        if reader is not None:
            try:
                await asyncio.wait_for(asyncio.shield(reader), timeout=DRAIN_SECONDS)
            except (asyncio.TimeoutError, asyncio.CancelledError):
                pass
        if not state.ok():
            raise AppError("COMFY_RUNTIME_STOP_UNPROVEN", "本轮 Windows 原进程协议异常",
                           status_code=503)
        if native.get("reader_state") != "EOF" or native.get("reader_consumed") is not True:
            # The control pipe was not read to its end. The custody of this
            # generation stays and nothing is settled on it.
            raise AppError("COMFY_RUNTIME_STOP_UNPROVEN", "本轮原进程控制管道没有读到结尾",
                           status_code=503)
        if state.terminal() is None:
            raise AppError("COMFY_RUNTIME_STOP_UNPROVEN", "本轮 Windows 原进程终态证明缺失",
                           status_code=503)
        self._release()

    async def _teardown_after_failure(self) -> str | None:
        """The bounded cleanup of a failed start.

        The owned channel is used when the generation owns a child. A proven
        prelaunch refusal releases that generation. Anything else keeps the
        custody and the reason of it.
        """
        verdict = self._verdict()
        if not verdict["generation"]:
            return None
        if verdict["prelaunch"]:
            await self._settle()
            return verdict["reason"] or "PRELAUNCH_REFUSED"
        if verdict["managed"]:
            try:
                await self._stop_owned()
                return None
            except AppError:
                return "CUSTODY_UNPROVEN"
        return verdict["reason"] or "GENERATION_UNKNOWN"

    async def start(self) -> dict:
        async with self._lock:
            verdict = self._verdict()
            if verdict["releasable"]:
                self._release()
                verdict = self._verdict()
            if verdict["generation"]:
                # The custody of this product is never overwritten. A
                # generation whose terminal is unknown keeps it, and a new
                # spawn is refused until that terminal is reconciled.
                if verdict["managed"]:
                    raise AppError("COMFY_RUNTIME_ALREADY_STARTED", "Comfy 已由本工作台启动",
                                   status_code=409)
                raise AppError("COMFY_RUNTIME_CUSTODY",
                               "上一次 Comfy 生成的终态未确认，本轮不重复启动",
                               status_code=409, details={"reason": verdict["reason"]})
            current = await self.status()
            if current["service"]["reachable"]:
                raise AppError("COMFY_RUNTIME_NOT_OWNED",
                               "端口上已有外部 Comfy 服务，本工作台不接管", status_code=409,
                               details={"reason": current["service"]["reason"]})
            # The queue of the service is read before anything is created. A
            # positive busy observation blocks the start, also when the rest
            # of the service cannot be read.
            queue = await self.previews.queue_busy()
            start_allowed, start_reason = self._start_admission(
                queue, current["service"]["reachable"])
            if not start_allowed:
                raise AppError("COMFY_RUNTIME_BUSY",
                               "Comfy 队列有任务" if queue else
                               "无法确认 Comfy 队列状态，本轮不启动服务",
                               status_code=409, details={"reason": start_reason})
            self.configuration()
            self.last_error = None
            self.process = await self._spawn()
            try:
                for _ in range(self.STARTUP_PROBE_ATTEMPTS):
                    verdict = self._verdict()
                    if verdict.get("prelaunch"):
                        # The generation refused before its child existed.
                        self._release()
                        reason = verdict["reason"] or "PRELAUNCH_REFUSED"
                        self.last_error = reason
                        raise AppError("COMFY_RUNTIME_START_FAILED",
                                       "本机 Comfy 在启动前被拒绝：" + reason,
                                       status_code=503, details={"reason": reason})
                    if self.process.returncode is not None:
                        # The exit code of the wrapper is not the exit code of
                        # the Comfy child. The own stderr of this generation is
                        # the diagnosis.
                        diagnostic = self._diagnostic()
                        self.last_error = "COMFY_WRAPPER_ENDED"
                        reason = await self._teardown_after_failure()
                        raise AppError("COMFY_RUNTIME_START_FAILED",
                                       "Comfy 启动期间原生包装进程结束（包装进程退出码不是 Comfy "
                                       "子进程的退出码）",
                                       status_code=503,
                                       details={"reason": reason or "GENERATION_UNKNOWN",
                                                "stderr": diagnostic})
                    verdict = self._verdict()
                    if verdict["ready"] and await self.reachable():
                        return await self.status()
                    if verdict["terminal"]:
                        # The child of this generation ended before it was
                        # ready. Its own stderr is the diagnosis.
                        self.last_error = "COMFY_CHILD_ENDED"
                        diagnostic = self._diagnostic()
                        reason = await self._teardown_after_failure()
                        raise AppError("COMFY_RUNTIME_START_FAILED",
                                       "Comfy 子进程在就绪之前结束",
                                       status_code=503,
                                       details={"reason": reason or "GENERATION_UNKNOWN",
                                                "stderr": diagnostic})
                    await asyncio.sleep(self.STARTUP_PROBE_INTERVAL)
            except asyncio.CancelledError:
                reason = await self._teardown_after_failure()
                self.last_error = reason or "START_CANCELLED"
                raise
            self.last_error = "COMFY_START_TIMEOUT"
            reason = await self._teardown_after_failure()
            raise AppError("COMFY_RUNTIME_START_FAILED", "Comfy 启动超时", status_code=503,
                           details={"reason": reason or "CUSTODY_UNPROVEN",
                                    "stderr": self._diagnostic()})

    async def stop(self) -> dict:
        async with self._lock:
            current = await self.status()
            if not current["service"]["managed"] and not self._native:
                if current["service"]["reachable"]:
                    raise AppError("COMFY_RUNTIME_NOT_OWNED",
                                   "该 Comfy 服务不是本工作台启动的，不受本工作台控制",
                                   status_code=409)
                return await self.status()
            if current["actions"]["reason"] in {"COMFY_QUEUE_BUSY", "COMFY_QUEUE_UNKNOWN"}:
                raise AppError("COMFY_RUNTIME_BUSY",
                               "Comfy 队列有任务或状态未知，本轮不停止该服务", status_code=409)
            self._stopping = True
            try:
                await self._stop_owned()
            finally:
                self._stopping = False
            self.last_error = None
            return await self.status()

    async def reset(self) -> dict:
        async with self._lock:
            current = await self.status()
            if not current["service"]["managed"]:
                raise AppError("COMFY_RUNTIME_NOT_OWNED", "只有本工作台管理的 Comfy 才能重启",
                               status_code=409)
            if current["actions"]["reason"] in {"COMFY_QUEUE_BUSY", "COMFY_QUEUE_UNKNOWN"}:
                raise AppError("COMFY_RUNTIME_BUSY",
                               "Comfy 队列有任务或状态未知，本轮不重启该服务", status_code=409)
            self._stopping = True
            try:
                await self._stop_owned()
            finally:
                self._stopping = False
        return await self.start()

    async def close(self) -> None:
        """Only the generation of this product is closed. An external service stays."""
        async with self._lock:
            if self._native is not None and self.process is not None:
                try:
                    await self._stop_owned()
                except AppError:
                    # An unproven terminal keeps the custody. It is never
                    # written as a settled stop.
                    pass
