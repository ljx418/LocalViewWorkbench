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
        try:
            port = int(parts.port or 8188)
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
        return ("\"{main}\" --listen {listen} --port {port} --disable-auto-launch --offline "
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

    def _listener_owned(self) -> bool:
        from .native_runtime import ProtocolState
        native = self._native
        if not native:
            return False
        state = native.get("pipe_state")
        if isinstance(state, ProtocolState):
            return state.ok() and "LISTENING" in state.records
        return False

    async def reachable(self) -> bool:
        """Whether the configured endpoint answers right now."""
        try:
            return bool(await self.previews.reachable())
        except AppError:
            return False

    async def status(self) -> dict:
        view = self._view()
        owned = self._owned()
        managed = bool(self._native)
        reachable = await self.reachable()
        connection = self.previews.connection()
        reason = None
        if self._stopping:
            state = STATE_STOPPING
        elif owned and self._listener_owned():
            state = STATE_READY
        elif owned:
            state = STATE_STARTING
        elif managed:
            # A generation of this product that is not proven ready is never
            # an external service and never a settled stop.
            state = STATE_UNKNOWN if view.get("state") != "exited" else STATE_STOPPED
            reason = view.get("state") or "GENERATION_UNKNOWN"
        elif reachable:
            state = STATE_EXTERNAL
            reason = "EXTERNAL_SERVICE"
        elif self.last_error:
            state = STATE_FAILED
            reason = self.last_error
        else:
            state = STATE_STOPPED
        busy = self.previews.busy()
        # The queue of the local service is part of the admission: a queue with
        # work in it, and a queue that cannot be read, both hold the stop and
        # the restart of the service.
        try:
            queue = await self.previews.queue_busy()
        except Exception:
            queue = None
        queue_holds = queue is not False
        actions = {
            "can_start": (not owned and not managed and not reachable and not busy
                          and not self._stopping),
            "can_stop": owned and not busy and not queue_holds,
            "can_reset": owned and not busy and not queue_holds,
        }
        if state == STATE_EXTERNAL:
            actions["can_start"] = False
            actions["can_stop"] = False
            actions["can_reset"] = False
            reason = "EXTERNAL_SERVICE"
        elif busy:
            reason = "PREVIEW_BUSY"
        elif queue_holds:
            reason = "COMFY_QUEUE_BUSY" if queue else "COMFY_QUEUE_UNKNOWN"
        elif not owned and managed:
            reason = reason or "GENERATION_UNKNOWN"
        return {
            "protocol": self.PROTOCOL_VERSION,
            "service": {
                "state": state,
                "reachable": reachable,
                "managed": managed and owned,
                "pid": view.get("pid") if owned else None,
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

    # ---- lifecycle ------------------------------------------------------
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

    async def _stop_owned(self) -> None:
        """Stop this generation and prove that its process tree is gone."""
        from .native_runtime import ProtocolState
        process = self.process
        native = self._native
        state = native.get("pipe_state") if native else None
        if not isinstance(state, ProtocolState):
            raise AppError("COMFY_RUNTIME_STOP_UNPROVEN", "本轮 Windows 原进程控制通道缺失",
                           status_code=503)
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
        self._native = None
        self.process = None

    async def start(self) -> dict:
        async with self._lock:
            current = await self.status()
            if self._native is not None:
                # The custody of this product is never overwritten. A
                # generation whose terminal is unknown keeps it, and a new
                # spawn is refused until that terminal is reconciled.
                if current["service"]["managed"]:
                    raise AppError("COMFY_RUNTIME_ALREADY_STARTED", "Comfy 已由本工作台启动",
                                   status_code=409)
                raise AppError("COMFY_RUNTIME_CUSTODY",
                               "上一次 Comfy 生成的终态未确认，本轮不重复启动",
                               status_code=409, details={"state": current["service"]["state"]})
            if current["service"]["reachable"]:
                raise AppError("COMFY_RUNTIME_NOT_OWNED",
                               "端口上已有外部 Comfy 服务，本工作台不接管", status_code=409,
                               details={"reason": current["service"]["reason"]})
            self.configuration()
            self.last_error = None
            self.process = await self._spawn()
            for _ in range(self.STARTUP_PROBE_ATTEMPTS):
                if self.process.returncode is not None:
                    self.last_error = "COMFY_EXITED_%s" % self.process.returncode
                    raise AppError("COMFY_RUNTIME_START_FAILED", "Comfy 在启动期间退出",
                                   status_code=503, details={"reason": self.last_error})
                if self._listener_owned():
                    return await self.status()
                await asyncio.sleep(self.STARTUP_PROBE_INTERVAL)
            self.last_error = "COMFY_START_TIMEOUT"
            raise AppError("COMFY_RUNTIME_START_FAILED", "Comfy 启动超时", status_code=503,
                           details={"reason": self.last_error})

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
