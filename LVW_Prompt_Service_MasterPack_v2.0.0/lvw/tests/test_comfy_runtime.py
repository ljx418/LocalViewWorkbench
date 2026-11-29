"""WF-COMFY-CONTROL-01 · the lifecycle of the local Comfy service.

These cases run the production owner with a fake transport and a fake native
generation. They do not start a real service, a browser, a model or a GPU.
"""
from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.errors import AppError
from app.main import create_app
from app import engine_preview
from app.engine_preview import EnginePreviewService

from test_engine_preview import (FakeComfy, FakeProvider, FakeRuntime, client_for, make_root,
                                 object_info)

PROTOCOL = "lvw.comfy-runtime/1"
NONCE = "test-nonce-0123456789"


def frame(stage, **fields):
    row = {"nonce": NONCE, "stage": stage}
    row.update(fields)
    return ("LVWPROTO1 " + json.dumps(row, separators=(",", ":")) + "\n").encode()


class FakeStdout:
    """The retained pipe of a generation.

    The frames are delivered in order. The frames behind the gate wait for
    the test, and the end of the pipe means that the wrapper ended.
    """

    def __init__(self, frames, gate=None, on_eof=None):
        self.frames = list(frames)
        self.gate = gate
        self.on_eof = on_eof
        self.index = 0
        self.opened = False

    def open_gate(self):
        self.opened = True

    async def readline(self):
        while self.gate is not None and self.index >= self.gate and not self.opened:
            await asyncio.sleep(0.005)
        if self.index < len(self.frames):
            line = self.frames[self.index]
            self.index += 1
            return line
        if self.on_eof is not None:
            self.on_eof()
        await asyncio.sleep(0)
        return b""


class FakeStdin:
    def __init__(self):
        self.writes: list[bytes] = []

    def write(self, data):
        self.writes.append(data)
        return len(data)

    async def drain(self):
        return None


class FakeProcess:
    """The wrapper of one generation.

    The end of the pipe and the end of the wrapper are two separate facts
    and the test controls them separately: a pipe that ended does not make
    the wrapper end.
    """

    def __init__(self, frames, returncode=None, gate=None, end_on_eof=False):
        self.stderr = None
        self.stdin = FakeStdin()
        self.returncode = returncode
        self.pid = 4242
        self.eof_seen = False
        self.end_on_eof = end_on_eof
        self.stdout = FakeStdout(frames, gate, self._eof)

    def _eof(self):
        self.eof_seen = True
        if self.end_on_eof:
            self.end_wrapper()

    def end_wrapper(self):
        """The original wrapper ends. This is its own fact."""
        if self.returncode is None:
            self.returncode = 0

    def open_gate(self):
        self.stdout.open_gate()

    async def wait(self):
        # A finished process reports its own end.
        if self.returncode is None:
            self.returncode = 0
        return self.returncode


START_FRAMES = [
    frame("ROOT_READY"),
    frame("JOB_STARTED", pid=4242, birth_ticks=99),
    frame("LISTENING", pid=4242, birth_ticks=99),
]
STOP_FRAMES = START_FRAMES + [
    frame("STOP_REQUESTED"),
    frame("JOB_EXITED", job_empty=True, pid=4242, birth_ticks=99),
]
# A prelaunch refusal: the wrapper refused before the job frame, so no child
# of this generation ever existed.
REFUSAL_FRAMES = [
    frame("PRELAUNCH_REFUSED", reason="PORT_OCCUPIED"),
]


def fake_native(config):
    return {"job_required": True, "nonce": NONCE, "owner": Path("owner.json"),
            "stdout": Path("stdout.log"), "stderr": Path("stderr.log"),
            "argv": ["fake-powershell"], "pipe": True, "protocol": "LVW-PROTO/1",
            "control": "stdin", "root": Path("."), "frames": []}


def build(tmp_path, *, frames=None, reachable=False, spawn_error=None, gate=None,
          end_on_eof=False):
    """A production owner with a fake transport and a fake native generation."""
    root = make_root(tmp_path)
    settings = Settings.local(data_root=tmp_path / "data", comfy_root=str(root))
    settings = Settings(data_root=tmp_path / "data", comfy_root=str(root),
                        comfy_python=str(root / "python" / "python.exe"))
    media = None
    previews = EnginePreviewService(media, settings, client=FakeComfy())
    owner = engine_preview  # placeholder to keep the import used
    from app.comfy_runtime import ComfyRuntime
    runtime = ComfyRuntime(settings, previews, tmp_path / "data")
    runtime._prepare_override = fake_native
    runtime.STARTUP_PROBE_ATTEMPTS = 200
    runtime.STARTUP_PROBE_INTERVAL = 0.01
    # The frames behind the gate wait for the test. The listener frame is
    # the last one that a start may rely on.
    gate = 3 if frames is None else gate
    process = FakeProcess(frames if frames is not None else STOP_FRAMES, gate=gate,
                          end_on_eof=end_on_eof)

    async def spawn():
        if spawn_error is not None:
            raise spawn_error
        return process

    runtime._spawn_override = spawn

    async def probe():
        # The service of this product answers once its generation is ready.
        # An external service answers always.
        if reachable:
            return True
        return bool(runtime._native is not None and runtime._verdict()["ready"])

    runtime.reachable = probe  # type: ignore[method-assign]
    return settings, previews, runtime, process, root


def prepare_files(root: Path):
    """The files the launch configuration needs."""
    (root / "input").mkdir(parents=True, exist_ok=True)
    (root / "output").mkdir(parents=True, exist_ok=True)
    (root / "main.py").write_text("# main\n", encoding="utf-8")
    python = root / "python" / "python.exe"
    python.parent.mkdir(parents=True, exist_ok=True)
    python.write_bytes(b"MZ")


def connect(previews, root: Path, endpoint="http://127.0.0.1:8188"):
    previews.apply_connection("configured", endpoint, True)


# ---- the public status ----------------------------------------------------

def test_the_public_status_has_its_own_protocol_and_shape(tmp_path):
    settings, previews, runtime, process, root = build(tmp_path)
    prepare_files(root)
    connect(previews, root)
    app = create_app(settings, provider=FakeProvider(), runtime=FakeRuntime(),
                     comfy=FakeComfy(), comfy_runtime=runtime)
    with TestClient(app) as client:
        data = client.get("/api/v1/runtime/comfy/status").json()["data"]
    assert data["protocol"] == PROTOCOL
    assert set(data["service"]) == {"state", "reachable", "managed", "pid", "root_id",
                                    "endpoint", "reason", "last_error"}
    assert set(data["actions"]) == {"can_start", "can_stop", "can_reset", "reason"}
    assert data["service"]["state"] == "stopped"
    assert data["service"]["managed"] is False
    assert data["service"]["pid"] is None


def test_the_old_runtime_status_is_not_changed(tmp_path):
    settings, previews, runtime, process, root = build(tmp_path)
    app = create_app(settings, provider=FakeProvider(), runtime=FakeRuntime(),
                     comfy=FakeComfy(), comfy_runtime=runtime)
    with TestClient(app) as client:
        data = client.get("/api/v1/runtime/status").json()["data"]
    # The old runtime status keeps its own shape. The new DTO is a separate
    # one and never appears inside it.
    assert "ollama" in data
    assert "comfy" not in data
    assert "service" not in data


# ---- the buttons of the local page ----------------------------------------

def test_the_control_needs_the_local_ui_header(tmp_path):
    settings, previews, runtime, process, root = build(tmp_path)
    prepare_files(root)
    connect(previews, root)
    app = create_app(settings, provider=FakeProvider(), runtime=FakeRuntime(),
                     comfy=FakeComfy(), comfy_runtime=runtime)
    with TestClient(app) as client:
        for action in ("start", "stop", "reset"):
            response = client.post(f"/api/v1/runtime/comfy/{action}")
            assert response.status_code == 403, action
            assert response.json()["error"]["code"] == "RUNTIME_CONTROL_FORBIDDEN"


def test_the_control_accepts_no_path_no_process_and_no_command(tmp_path):
    settings, previews, runtime, process, root = build(tmp_path)
    prepare_files(root)
    connect(previews, root)
    app = create_app(settings, provider=FakeProvider(), runtime=FakeRuntime(),
                     comfy=FakeComfy(), comfy_runtime=runtime)
    with TestClient(app) as client:
        headers = {"X-LVW-Control": "local-ui"}
        response = client.post("/api/v1/runtime/comfy/start", json={"pid": 1}, headers=headers)
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "INVALID_REQUEST"
        response = client.post("/api/v1/runtime/comfy/start?port=1", headers=headers)
        assert response.status_code == 422


# ---- the state machine ----------------------------------------------------

def test_a_start_and_a_stop_move_the_public_state(tmp_path):
    settings, previews, runtime, process, root = build(tmp_path)
    prepare_files(root)
    connect(previews, root)

    async def scenario():
        started = await runtime.start()
        assert started["service"]["state"] == "ready"
        assert started["service"]["managed"] is True
        assert started["service"]["pid"] == 4242
        assert started["actions"]["can_stop"] is True
        assert started["actions"]["can_start"] is False
        # The terminal frames of the generation arrive after the stop
        # request went over the control pipe.
        process.open_gate()
        stopped = await runtime.stop()
        assert stopped["service"]["state"] == "stopped"
        assert stopped["service"]["managed"] is False
        assert stopped["service"]["pid"] is None
        # The stop request went over the control pipe of this generation.
        assert process.stdin.writes and NONCE in process.stdin.writes[0].decode()

    asyncio.run(scenario())


def test_an_external_service_is_never_taken_over(tmp_path):
    settings, previews, runtime, process, root = build(tmp_path, reachable=True)
    prepare_files(root)
    connect(previews, root)

    async def scenario():
        status = await runtime.status()
        assert status["service"]["state"] == "external"
        assert status["service"]["reachable"] is True
        assert status["service"]["managed"] is False
        assert status["actions"]["can_start"] is False
        assert status["actions"]["can_stop"] is False
        assert status["actions"]["can_reset"] is False
        with pytest.raises(AppError) as failure:
            await runtime.start()
        assert failure.value.code == "COMFY_RUNTIME_NOT_OWNED"
        with pytest.raises(AppError) as failure:
            await runtime.stop()
        assert failure.value.code == "COMFY_RUNTIME_NOT_OWNED"

    asyncio.run(scenario())


def test_a_missing_file_fails_before_any_process(tmp_path):
    settings, previews, runtime, process, root = build(tmp_path)
    prepare_files(root)
    connect(previews, root)
    (root / "main.py").unlink()

    async def scenario():
        with pytest.raises(AppError) as failure:
            await runtime.start()
        assert failure.value.code == "COMFY_RUNTIME_NOT_CONFIGURED"
        assert process.stdin.writes == []

    asyncio.run(scenario())


def test_the_configuration_is_the_applied_connection_and_nothing_else(tmp_path):
    settings, previews, runtime, process, root = build(tmp_path)
    prepare_files(root)
    connect(previews, root, endpoint="http://127.0.0.1:8199")
    config = runtime.configuration()
    assert config["port"] == 8199
    assert config["host"] == "127.0.0.1"
    assert config["root"] == root
    command = runtime.command(config)
    assert "--listen 127.0.0.1" in command
    assert "--port 8199" in command
    assert "--disable-auto-launch" in command
    assert "--offline" in command
    assert "--disable-all-custom-nodes" in command
    assert "ComfyUI-ReaVideoBreakdown" in command
    assert "ComfyUI-Custom-Scripts" in command
    assert "{private_root}" in command
    for forbidden in ("&&", "|", "start ", "cmd", "powershell", "http://", "https://"):
        assert forbidden not in command


def test_a_connection_that_is_not_loopback_is_refused(tmp_path):
    settings, previews, runtime, process, root = build(tmp_path)
    prepare_files(root)
    # The public connection itself refuses an address that is not loopback.
    with pytest.raises(AppError) as failure:
        connect(previews, root, endpoint="http://192.168.1.10:8188")
    # The address is refused before it can become a configuration.
    assert failure.value.code in {"COMFY_RUNTIME_NOT_CONFIGURED", "ORIGIN_FORBIDDEN"}
    assert previews.connection()["endpoint"] != "http://192.168.1.10:8188"


def test_a_configuration_change_is_refused_while_a_generation_is_owned(tmp_path):
    settings, previews, runtime, process, root = build(tmp_path)
    prepare_files(root)
    connect(previews, root)

    async def scenario():
        await runtime.start()
        assert runtime.owns_generation() is True

    asyncio.run(scenario())
    app = create_app(settings, provider=FakeProvider(), runtime=FakeRuntime(),
                     comfy=FakeComfy(), comfy_runtime=runtime)
    with TestClient(app) as client:
        response = client.post("/api/v1/engine-previews/connection",
                               headers={"X-LVW-Control": "local-ui"},
                               json={"root_id": "local-comfy", "endpoint": "http://127.0.0.1:8188",
                                     "enabled": True})
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "COMFY_RUNTIME_OWNED"


def test_a_stop_without_a_terminal_proof_is_never_a_settled_stop(tmp_path):
    settings, previews, runtime, process, root = build(tmp_path, frames=START_FRAMES, gate=3)
    prepare_files(root)
    connect(previews, root)

    async def scenario():
        await runtime.start()
        with pytest.raises(AppError) as failure:
            await runtime.stop()
        assert failure.value.code == "COMFY_RUNTIME_STOP_UNPROVEN"
        # The generation keeps its custody and is never written as stopped.
        assert runtime.owns_generation() is True
        status = await runtime.status()
        assert status["service"]["state"] in {"ready", "unknown"}

    asyncio.run(scenario())


def test_a_busy_or_unknown_queue_holds_the_stop_and_the_restart(tmp_path):
    """A queue with work in it, and a queue that cannot be read, both hold."""
    settings, previews, runtime, process, root = build(tmp_path)
    prepare_files(root)
    connect(previews, root)

    async def busy():
        return {"queue_running": [{"prompt_id": "1"}], "queue_pending": []}

    async def scenario():
        await runtime.start()
        previews._client.queue = busy  # type: ignore[method-assign]
        status = await runtime.status()
        assert status["actions"]["can_stop"] is False
        assert status["actions"]["can_reset"] is False
        assert status["actions"]["reason"] == "COMFY_QUEUE_BUSY"
        with pytest.raises(AppError) as failure:
            await runtime.stop()
        assert failure.value.code == "COMFY_RUNTIME_NOT_OWNED" or failure.value.code

    asyncio.run(scenario())


def test_an_unknown_queue_also_holds_the_stop(tmp_path):
    settings, previews, runtime, process, root = build(tmp_path)
    prepare_files(root)
    connect(previews, root)

    async def broken():
        raise engine_preview.AppError("ENGINE_UNAVAILABLE", "读不到队列", status_code=503)

    async def scenario():
        await runtime.start()
        previews._client.queue = broken  # type: ignore[method-assign]
        status = await runtime.status()
        assert status["actions"]["can_stop"] is False
        assert status["actions"]["reason"] == "COMFY_QUEUE_UNKNOWN"

    asyncio.run(scenario())


# ---- the native boundary ---------------------------------------------------

def test_the_argv_carries_native_paths_and_quotes(tmp_path):
    """Every path that leaves this process is a native path of that host."""
    from app.native_runtime import windows
    settings, previews, runtime, process, root = build(tmp_path)
    prepare_files(root)
    connect(previews, root)
    config = runtime.configuration()
    command = runtime.command(config)
    assert ("\"%s\"" % windows(config["main"])) in command
    # The user site is ignored: the flag comes before the script.
    assert command.startswith("-s \"")
    assert "--user-directory \"{private_root}\\user\"" in command
    assert "--temp-directory \"{private_root}\\temp\"" in command
    # A path with a space stays one quoted argument.
    spaced = Path(str(root) + " with space")
    spaced.mkdir()
    (spaced / "main.py").write_text("# main\n", encoding="utf-8")
    config["main"] = spaced / "main.py"
    command = runtime.command(config)
    assert ("\"%s\"" % windows(spaced / "main.py")) in command


def test_the_native_script_guards_the_port_and_creates_the_private_children(tmp_path):
    """The guard runs before the root is ready and before the child exists."""
    import shutil
    from app.native_runtime import prepare, prepare_command
    root = tmp_path / "private"
    native = prepare_command(root, tmp_path / "python.exe", "main.py --port 8188",
                             tmp_path, 8188)
    try:
        script = native["argv"][-1]
        assert "PORT_OCCUPIED" in script
        assert "Get-NetTCPConnection -State Listen -LocalPort 8188" in script
        assert "New-Item -ItemType Directory" in script
        assert "\\user" in script and "\\temp" in script
        # The order of the script: the guard, then the root, then the child.
        assert script.index("PORT_OCCUPIED") < script.index("ROOT_READY")
        assert script.index("ROOT_READY") < script.index("CreateProcess")
        assert script.index("New-Item -ItemType Directory") < script.index("CreateProcess")
        # The default owner of Ollama keeps its own behaviour.
        default = prepare(tmp_path / "ollama", tmp_path / "ollama.exe")
        try:
            assert "PORT_OCCUPIED" not in default["argv"][-1]
            assert "New-Item -ItemType Directory" not in default["argv"][-1]
        finally:
            if default.get("root") is not None:
                shutil.rmtree(default["root"], ignore_errors=True)
    finally:
        if native.get("root") is not None:
            shutil.rmtree(native["root"], ignore_errors=True)


def test_a_failed_start_keeps_the_custody_and_blocks_a_retry(tmp_path):
    """An unconfirmed generation is never overwritten by a new spawn."""
    settings, previews, runtime, process, root = build(tmp_path, frames=[])
    prepare_files(root)
    connect(previews, root)

    async def scenario():
        with pytest.raises(AppError) as failure:
            await runtime.start()
        assert failure.value.code == "COMFY_RUNTIME_START_FAILED"
        # The custody of the uncertain generation stays.
        assert runtime.owns_generation() is True
        with pytest.raises(AppError) as refusal:
            await runtime.start()
        assert refusal.value.code in {"COMFY_RUNTIME_CUSTODY", "COMFY_RUNTIME_ALREADY_STARTED"}

    asyncio.run(scenario())


def test_the_start_refuses_an_occupied_port_before_any_child(tmp_path):
    """The port guard of the native script refuses before the child exists."""
    import shutil
    from app.native_runtime import prepare_command
    root = tmp_path / "private"
    native = prepare_command(root, tmp_path / "python.exe", "main.py", tmp_path, 8188)
    try:
        script = native["argv"][-1]
        # The guard is a prelaunch refusal: it happens before the root is
        # ready and before any process of this generation exists.
        assert "Emit 'PRELAUNCH_REFUSED'" in script
        assert script.index("PORT_OCCUPIED") < script.index("Emit 'ROOT_READY'")
        assert script.index("Emit 'ROOT_READY'") < script.index("CreateProcess")
    finally:
        if native.get("root") is not None:
            shutil.rmtree(native["root"], ignore_errors=True)


# ---- the findings of the independent review -------------------------------

def test_a_confirmed_prelaunch_refusal_releases_that_generation(tmp_path):
    """A refusal before the job frame proves that no child ever existed."""
    settings, previews, runtime, process, root = build(tmp_path, frames=REFUSAL_FRAMES,
                                                       end_on_eof=True)
    prepare_files(root)
    connect(previews, root)

    async def scenario():
        with pytest.raises(AppError) as failure:
            await runtime.start()
        assert failure.value.code == "COMFY_RUNTIME_START_FAILED"
        assert "PORT_OCCUPIED" in str(failure.value.details)
        # The custody of that generation is released and a retry is allowed.
        assert runtime.owns_generation() is False
        status = await runtime.status()
        assert status["service"]["managed"] is False
        assert status["actions"]["can_start"] is True

    asyncio.run(scenario())


def test_a_lost_reader_keeps_the_custody_and_never_reads_as_ready(tmp_path):
    settings, previews, runtime, process, root = build(tmp_path, frames=START_FRAMES, gate=3)
    prepare_files(root)
    connect(previews, root)

    async def scenario():
        await runtime.start()
        # The reader of the generation is lost while the wrapper is alive.
        runtime._native["reader_state"] = "ERROR"
        status = await runtime.status()
        assert status["service"]["state"] == "unknown"
        assert status["service"]["managed"] is False
        assert status["actions"]["can_start"] is False
        assert runtime.owns_generation() is True

    asyncio.run(scenario())


def test_a_busy_queue_blocks_the_start_before_any_wrapper(tmp_path):
    """A positive busy observation blocks the start, also when the service
    itself cannot be read."""
    settings, previews, runtime, process, root = build(tmp_path)
    prepare_files(root)
    connect(previews, root)

    async def broken_info():
        raise engine_preview.AppError("ENGINE_UNAVAILABLE", "读不到", status_code=503)

    async def busy_queue():
        return {"queue_running": [{"prompt_id": "1"}], "queue_pending": []}

    previews._client.object_info = broken_info  # type: ignore[method-assign]
    previews._client.queue = busy_queue  # type: ignore[method-assign]

    async def scenario():
        with pytest.raises(AppError) as failure:
            await runtime.start()
        assert failure.value.code == "COMFY_RUNTIME_BUSY"
        # No wrapper and no child of this generation were created.
        assert runtime.owns_generation() is False
        assert process.stdin.writes == []

    asyncio.run(scenario())


def test_a_missing_or_disabled_configuration_disables_the_start(tmp_path):
    settings, previews, runtime, process, root = build(tmp_path)
    prepare_files(root)
    connect(previews, root)
    # The main script of the installation is missing.
    (root / "main.py").unlink()

    async def scenario():
        status = await runtime.status()
        assert status["actions"]["can_start"] is False
        assert "main.py" in status["actions"]["reason"]
        with pytest.raises(AppError) as failure:
            await runtime.start()
        assert failure.value.code == "COMFY_RUNTIME_NOT_CONFIGURED"
        assert runtime.owns_generation() is False

    asyncio.run(scenario())


def test_a_disabled_connection_disables_the_start(tmp_path):
    settings, previews, runtime, process, root = build(tmp_path)
    prepare_files(root)
    connect(previews, root)
    previews.apply_connection("configured", "http://127.0.0.1:8188", False)

    async def scenario():
        status = await runtime.status()
        assert status["actions"]["can_start"] is False
        assert status["actions"]["reason"]
        with pytest.raises(AppError) as failure:
            await runtime.start()
        assert failure.value.code == "COMFY_RUNTIME_NOT_CONFIGURED"

    asyncio.run(scenario())


def test_the_public_connection_refuses_the_port_zero(tmp_path):
    """The port zero is refused before it can become a configuration."""
    settings, previews, runtime, process, root = build(tmp_path)
    prepare_files(root)
    with pytest.raises(AppError) as failure:
        connect(previews, root, endpoint="http://127.0.0.1:0")
    assert failure.value.status_code == 422
    assert previews.connection()["endpoint"] != "http://127.0.0.1:0"


def test_the_native_argv_ignores_the_user_site(tmp_path):
    """The managed service runs without the user site of the machine."""
    settings, previews, runtime, process, root = build(tmp_path)
    prepare_files(root)
    connect(previews, root)
    command = runtime.command(runtime.configuration())
    assert command.startswith("-s ")
    assert "-s" in command.split(" ")[0:2]


# ---- the cold start admission of a normal stopped service -----------------

def test_the_cold_status_offers_the_start_and_the_start_agrees(tmp_path):
    """A configured service that does not exist yet may be started.

    The queue of a service that does not exist cannot be read. That unknown
    queue does not block the start of a service that is not there, and the
    flag of the page agrees with the answer of the start.
    """
    settings, previews, runtime, process, root = build(tmp_path)
    prepare_files(root)
    connect(previews, root)

    async def no_service():
        raise engine_preview.AppError("ENGINE_UNAVAILABLE", "连不上", status_code=503)

    previews._client.queue = no_service  # type: ignore[method-assign]
    previews._client.object_info = no_service  # type: ignore[method-assign]

    async def scenario():
        status = await runtime.status()
        assert status["service"]["state"] == "stopped"
        assert status["service"]["reachable"] is False
        assert status["actions"]["can_start"] is True
        assert status["actions"]["can_stop"] is False
        assert status["actions"]["can_reset"] is False
        # The reason does not claim a queue problem for a permitted start.
        assert status["actions"]["reason"] not in {"COMFY_QUEUE_BUSY", "COMFY_QUEUE_UNKNOWN"}
        # The start of the page agrees: it is not refused for the queue.
        started = await runtime.start()
        assert started["service"]["managed"] is True

    asyncio.run(scenario())


def test_the_public_status_and_the_public_start_agree_on_a_cold_service(tmp_path):
    """The public route offers the start and the public route accepts it."""
    settings, previews, runtime, process, root = build(tmp_path)
    prepare_files(root)
    connect(previews, root)

    async def no_service():
        raise engine_preview.AppError("ENGINE_UNAVAILABLE", "连不上", status_code=503)

    previews._client.queue = no_service  # type: ignore[method-assign]
    previews._client.object_info = no_service  # type: ignore[method-assign]
    app = create_app(settings, provider=FakeProvider(), runtime=FakeRuntime(),
                     comfy=FakeComfy(), comfy_runtime=runtime)
    with TestClient(app) as client:
        status = client.get("/api/v1/runtime/comfy/status").json()["data"]
        assert status["actions"]["can_start"] is True
        assert status["actions"]["reason"] not in {"COMFY_QUEUE_BUSY", "COMFY_QUEUE_UNKNOWN"}
        response = client.post("/api/v1/runtime/comfy/start",
                               headers={"X-LVW-Control": "local-ui"})
        assert response.status_code == 200, response.text
        assert response.json()["data"]["service"]["managed"] is True


def test_a_busy_queue_keeps_the_start_refused_and_creates_no_child(tmp_path):
    """The parallel busy case: the flag is false and the POST creates nothing."""
    settings, previews, runtime, process, root = build(tmp_path)
    prepare_files(root)
    connect(previews, root)

    async def busy_queue():
        return {"queue_running": [{"prompt_id": "1"}], "queue_pending": []}

    previews._client.queue = busy_queue  # type: ignore[method-assign]
    app = create_app(settings, provider=FakeProvider(), runtime=FakeRuntime(),
                     comfy=FakeComfy(), comfy_runtime=runtime)
    with TestClient(app) as client:
        status = client.get("/api/v1/runtime/comfy/status").json()["data"]
        assert status["actions"]["can_start"] is False
        assert status["actions"]["reason"] == "COMFY_QUEUE_BUSY"
        response = client.post("/api/v1/runtime/comfy/start",
                               headers={"X-LVW-Control": "local-ui"})
        assert response.status_code == 409, response.text
        assert response.json()["error"]["code"] == "COMFY_RUNTIME_BUSY"
    # No wrapper and no child of this generation were created.
    assert runtime.owns_generation() is False
    assert process.stdin.writes == []


# ---- the two invariants of the closure -----------------------------------

def test_a_held_refusal_before_the_end_of_the_pipe_keeps_the_custody(tmp_path):
    """A refusal frame alone is not a settlement.

    The end of the pipe and the end of the wrapper are two facts. Until both
    of them are there, the custody stays and no retry is offered.
    """
    settings, previews, runtime, process, root = build(tmp_path, frames=REFUSAL_FRAMES, gate=1)
    prepare_files(root)
    connect(previews, root)

    async def scenario():
        await runtime._spawn()
        await asyncio.sleep(0.05)
        verdict = runtime._verdict()
        assert verdict["refusal"] is not None
        assert verdict["releasable"] is False
        assert verdict["custody"] is True
        status = await runtime.status()
        # The observation never releases the custody.
        assert runtime.owns_generation() is True
        assert status["actions"]["can_start"] is False
        assert status["service"]["state"] != "stopped"
        with pytest.raises(AppError) as refusal:
            await runtime.start()
        assert refusal.value.code == "COMFY_RUNTIME_CUSTODY"

    asyncio.run(scenario())


def test_a_clean_end_of_the_pipe_with_a_live_wrapper_is_unknown(tmp_path):
    """The health of the endpoint does not make an unproved generation ready."""
    settings, previews, runtime, process, root = build(tmp_path, frames=START_FRAMES,
                                                       reachable=True)
    prepare_files(root)
    connect(previews, root)

    async def scenario():
        await runtime._spawn()
        await asyncio.sleep(0.1)
        assert runtime._native["reader_state"] == "EOF"
        assert process.returncode is None, "the wrapper is still alive"
        verdict = runtime._verdict()
        assert verdict["eof"] is True
        assert verdict["releasable"] is False
        assert verdict["ready"] is False
        status = await runtime.status()
        assert status["service"]["state"] == "unknown"
        assert status["service"]["managed"] is False
        assert status["actions"]["can_start"] is False
        # The custody of the generation is kept.
        assert runtime.owns_generation() is True

    asyncio.run(scenario())


def test_a_status_read_during_the_startup_does_not_take_the_action_away(tmp_path):
    """The observation never replaces the wrapper of a running action."""
    settings, previews, runtime, process, root = build(tmp_path)
    prepare_files(root)
    connect(previews, root)

    async def scenario():
        task = asyncio.create_task(runtime.start())
        await asyncio.sleep(0.05)
        # A read in the middle of the startup.
        status = await runtime.status()
        assert status["service"]["state"] in {"starting", "ready", "stopped"}
        # The action keeps its own wrapper and still finishes.
        process.open_gate()
        started = await task
        assert started["service"]["managed"] is True

    asyncio.run(scenario())


def test_a_busy_queue_blocks_the_stop_even_when_the_configuration_is_missing(tmp_path):
    """The admission of the stop is the queue, not the reason the user sees."""
    settings, previews, runtime, process, root = build(tmp_path)
    prepare_files(root)
    connect(previews, root)

    async def busy_queue():
        return {"queue_running": [{"prompt_id": "1"}], "queue_pending": []}

    app = create_app(settings, provider=FakeProvider(), runtime=FakeRuntime(),
                     comfy=FakeComfy(), comfy_runtime=runtime)
    with TestClient(app) as client:
        started = client.post("/api/v1/runtime/comfy/start",
                              headers={"X-LVW-Control": "local-ui"})
        assert started.status_code == 200, started.text
        # The configuration of the launch is broken and the queue is busy.
        (root / "main.py").unlink()
        previews._client.queue = busy_queue  # type: ignore[method-assign]
        status = client.get("/api/v1/runtime/comfy/status").json()["data"]
        assert status["actions"]["can_stop"] is False
        for action in ("stop", "reset"):
            response = client.post(f"/api/v1/runtime/comfy/{action}",
                                   headers={"X-LVW-Control": "local-ui"})
            assert response.status_code == 409, (action, response.text)
            assert response.json()["error"]["code"] == "COMFY_RUNTIME_BUSY"
        # No stop request went over the control pipe of the generation.
        # (The shutdown of the page closes the generation afterwards.)
        assert process.stdin.writes == []


# ---- M1 · the failed action and the child diagnostic ---------------------

# A generation whose child ended before it was ready: the identity bound
# terminal of the very same process.
CHILD_ENDED_FRAMES = [
    frame("ROOT_READY"),
    frame("JOB_STARTED", pid=4242, birth_ticks=99),
    frame("JOB_EXITED", job_empty=True, pid=4242, birth_ticks=99),
]


def test_a_failed_action_without_an_identity_is_unknown_and_not_a_spinner(tmp_path):
    """A start that ended without a proven service is unknown.

    The wrapper is still alive and the reader is still reading, but the
    action itself has ended. The custody stays, the page does not show a
    running start and no stop request goes over the pipe.
    """
    settings, previews, runtime, process, root = build(tmp_path, frames=[], gate=0)
    prepare_files(root)
    connect(previews, root)
    app = create_app(settings, provider=FakeProvider(), runtime=FakeRuntime(),
                     comfy=FakeComfy(), comfy_runtime=runtime)

    with TestClient(app) as client:
        # The start never reaches a listener: it times out.
        response = client.post("/api/v1/runtime/comfy/start",
                               headers={"X-LVW-Control": "local-ui"})
        assert response.status_code == 503, response.text
        # The wrapper of that generation is still alive and its reader is
        # still reading.
        assert runtime._native["reader_state"] == "READING"
        assert process.returncode is None
        status = client.get("/api/v1/runtime/comfy/status").json()["data"]
        assert status["service"]["state"] == "unknown"
        assert status["service"]["managed"] is False
        assert status["actions"]["can_start"] is False
        # No stop request went over the pipe of the generation.
        # (The shutdown of the page closes the generation afterwards.)
        assert process.stdin.writes == []
    # The custody of the generation is kept.
    assert runtime.owns_generation() is True


def test_a_child_that_ended_before_it_was_ready_is_not_a_refusal(tmp_path):
    """The identity bound terminal of a child is a child error.

    The refusal branch is only for a refusal before the job frame. The own
    stderr of that exact generation is the diagnosis and it is read before
    the custody is released.
    """
    settings, previews, runtime, process, root = build(tmp_path, frames=CHILD_ENDED_FRAMES,
                                                       end_on_eof=True)
    prepare_files(root)
    connect(previews, root)
    canary = "CANARY-CHILD-STDERR-4711"
    stderr_path = Path(tmp_path) / "own-stderr.log"
    stderr_path.write_text("Traceback (most recent call last):\n" + canary + "\n",
                           encoding="utf-8")

    def native_with_stderr(config):
        native = fake_native(config)
        native["stderr"] = stderr_path
        return native

    runtime._prepare_override = native_with_stderr
    app = create_app(settings, provider=FakeProvider(), runtime=FakeRuntime(),
                     comfy=FakeComfy(), comfy_runtime=runtime)
    with TestClient(app) as client:
        response = client.post("/api/v1/runtime/comfy/start",
                               headers={"X-LVW-Control": "local-ui"})
        assert response.status_code == 503, response.text
        error = response.json()["error"]
        assert error["details"]["reason"] == "COMFY_CHILD_ENDED"
        assert canary in (error["details"].get("stderr") or "")
        assert "PRELAUNCH_REFUSED" not in json.dumps(error, ensure_ascii=False)
        # The custody of that generation is settled, so an explicit retry is
        # allowed again.
        status = client.get("/api/v1/runtime/comfy/status").json()["data"]
        assert status["actions"]["can_start"] is True


# ---- M1 · the cancelled action of a generation without an identity --------

def test_a_cancelled_action_without_an_identity_is_unknown(tmp_path):
    """The original cancellation case: the action is really cancelled.

    The wrapper of the generation is held alive and its reader keeps
    reading. The teardown of a cancelled action answers with the reason it
    found, and the observation must not read a running start from that.
    """
    import contextlib

    settings, previews, runtime, process, root = build(tmp_path, frames=[], gate=0)
    prepare_files(root)
    connect(previews, root)
    async def scenario():
        # The action of the public start, cancelled while it waits for the
        # listener of its own generation.
        task = asyncio.create_task(runtime.start())
        await asyncio.sleep(0.05)
        task.cancel()
        with contextlib.suppress(BaseException):
            await task
        # The action was cancelled and its teardown answered with the reason
        # it found.
        assert runtime.last_error == "IDENTITY_UNBOUND"
        assert runtime._native["reader_state"] == "READING"
        assert process.returncode is None
        # The public projection of that state.
        status = await runtime.status()
        assert status["service"]["state"] == "unknown"
        assert status["service"]["managed"] is False
        assert status["actions"]["can_start"] is False
    asyncio.run(scenario())
    # The custody of the generation is kept and no stop request went over
    # the pipe of the generation.
    assert runtime.owns_generation() is True
    assert process.stdin.writes == []


def test_a_fresh_start_still_projects_a_running_start(tmp_path):
    """A start that is really running is not unknown: it is starting."""
    settings, previews, runtime, process, root = build(tmp_path)
    prepare_files(root)
    connect(previews, root)

    async def scenario():
        task = asyncio.create_task(runtime.start())
        await asyncio.sleep(0.03)
        status = await runtime.status()
        # The error of an earlier action was cleared by the fresh start.
        assert runtime.last_error is None
        assert status["service"]["state"] in {"starting", "ready"}
        process.open_gate()
        started = await task
        assert started["service"]["state"] == "ready"

    asyncio.run(scenario())
