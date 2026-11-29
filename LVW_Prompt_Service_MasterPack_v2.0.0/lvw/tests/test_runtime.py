from __future__ import annotations

import asyncio

import pytest

from app.errors import AppError
from app.native_runtime import ProtocolState, encode_frame
from app.runtime import OllamaRuntime


class Provider:
    model = "gemma4:26b"

    def __init__(self, ready=False, reason="OLLAMA_UNAVAILABLE"):
        self.ready = ready
        self.reason = reason

    async def readiness(self):
        return {"ready": self.ready, "model": self.model,
                "reason": None if self.ready else self.reason, "loaded": False}


class Pipe:
    """The retained original stdin of the fake original wrapper."""

    def __init__(self):
        self.written = []

    def write(self, data):
        self.written.append(data)

    async def drain(self):
        return None


class Process:
    pid = 321

    def __init__(self, provider, native=None):
        self.provider = provider
        self.returncode = None
        self.native = native
        self.stdin = Pipe()
        # A real original wrapper proves its terminal exactly once on the
        # retained pipe. A repeated wait of a process that already exited
        # returns the same exit code and never emits a second frame.
        self.terminal_proved = False

    def terminate(self):
        self.returncode = 0
        self.provider.ready = False

    def kill(self):
        self.terminate()

    async def wait(self):
        if (self.native is not None and self.native.get("prove_terminal")
                and not self.terminal_proved):
            # The original wrapper proves its terminal on the retained pipe.
            # The frame carries the identity of the original process, exactly
            # like the real wrapper does, and it is emitted once.
            self.terminal_proved = True
            self.native["pipe_state"].feed_line(
                encode_frame("JOB_EXITED", self.native["nonce"], job_empty=True,
                             pid=123, birth_ticks=456))
        return self.returncode


def configured_runtime(tmp_path, provider):
    executable = tmp_path / "ollama.exe"
    executable.write_bytes(b"fixture")

    async def spawn():
        provider.ready = True
        return Process(provider)

    return OllamaRuntime(provider, executable, tmp_path, spawn=spawn)


def test_managed_runtime_start_status_and_stop(tmp_path):
    provider = Provider()
    runtime = configured_runtime(tmp_path, provider)
    started = asyncio.run(runtime.start())
    assert started["protocol"] == "lvw.runtime/1"
    assert started["ollama"]["state"] == "ready"
    assert started["ollama"]["managed"] is True
    assert started["actions"] == {"can_start": False, "can_reset": True, "can_stop": True}
    stopped = asyncio.run(runtime.stop())
    assert stopped["ollama"]["state"] == "stopped"
    assert stopped["ollama"]["managed"] is False


def test_external_runtime_cannot_be_reset_or_stopped(tmp_path):
    runtime = configured_runtime(tmp_path, Provider(ready=True))
    assert asyncio.run(runtime.status())["ollama"]["state"] == "external"
    with pytest.raises(AppError, match="not started by LVW") as stopped:
        asyncio.run(runtime.stop())
    assert stopped.value.code == "RUNTIME_NOT_OWNED"
    with pytest.raises(AppError, match="LVW-managed") as reset:
        asyncio.run(runtime.reset())
    assert reset.value.code == "RUNTIME_NOT_OWNED"


def test_reachable_external_runtime_with_missing_model_cannot_be_started(tmp_path):
    runtime = configured_runtime(tmp_path, Provider(reason="MODEL_NOT_INSTALLED"))
    status = asyncio.run(runtime.status())
    assert status["ollama"]["state"] == "external"
    assert status["actions"]["can_start"] is False
    with pytest.raises(AppError, match="external Ollama") as started:
        asyncio.run(runtime.start())
    assert started.value.code == "RUNTIME_NOT_OWNED"


def test_runtime_rejects_unconfigured_or_wrong_executable(tmp_path):
    for executable in (None, tmp_path / "other.exe", tmp_path / "ollama.exe"):
        runtime = OllamaRuntime(Provider(), executable, tmp_path)
        with pytest.raises(AppError) as raised:
            asyncio.run(runtime.start())
        assert raised.value.code == "RUNTIME_NOT_CONFIGURED"


def test_dead_wrapper_never_clears_unproven_native_process(tmp_path):
    import json
    provider = Provider()
    runtime = configured_runtime(tmp_path, provider)
    process = Process(provider)
    process.returncode = 1
    runtime.process = process
    owner = tmp_path / "owner.json"
    owner.write_text(json.dumps({"nonce":"n", "pid":123, "birth_ticks":456,
                                 "state":"starting", "listener_owned":False}))
    native = {"nonce":"n", "owner":owner}
    # The fake original wrapper consumed its retained pipe to the end. The
    # record of that consumption is explicit, so the drain of the production
    # runtime is proven and never guessed.
    native["reader_consumed"] = True
    state = ProtocolState("n")
    state.feed_line(encode_frame("ROOT_READY", "n"))
    state.feed_line(encode_frame("JOB_STARTED", "n", pid=123, birth_ticks=456))
    native["pipe_state"] = state
    process.native = native
    runtime._native = native
    assert asyncio.run(runtime.status())["actions"]["can_start"] is False
    for action in (runtime.close, runtime.start, runtime.stop):
        with pytest.raises(AppError) as raised:
            asyncio.run(action())
        assert raised.value.code == "RESOURCE_RELEASE_PENDING"
        assert runtime.process is process and runtime._native is not None
    # The original wrapper is already gone, so no control request is written
    # into its dead pipe. The terminal stays unproven and the custody of the
    # generation stays with its owner.
    assert process.stdin.written == []
    native["prove_terminal"] = True
    owner.write_text(json.dumps({"nonce":"n", "pid":123, "birth_ticks":456,
                                 "state":"exited", "listener_owned":False}))
    asyncio.run(runtime.close())
    assert runtime.process is None and runtime._native is None


def test_a_closed_admission_keeps_the_model_and_the_concrete_reason(tmp_path):
    """The service answers and the model is registered.

    What is closed is the admission of this product. The compatible reason
    keeps its old value and the concrete cause is carried beside it.
    """
    provider = Provider(ready=True)
    runtime = configured_runtime(tmp_path, provider)
    # A lease of a job that is not the active one: its release was not
    # confirmed.
    provider._lease = ("job-old", {"gpu_used_mib": 0})
    status = asyncio.run(runtime.status())
    assert status["ollama"]["reachable"] is True
    assert status["ollama"]["model_registered"] is True
    assert status["ollama"]["model_ready"] is False
    assert status["ollama"]["reason"] == "RESOURCE_RELEASE_PENDING"
    assert status["ollama"]["admission_reason"] == "LEASE_RETAINED"


def test_a_pending_cleanup_keeps_its_own_concrete_reason(tmp_path):
    provider = Provider(ready=True)
    runtime = configured_runtime(tmp_path, provider)
    runtime._cleanup_pending = object()
    status = asyncio.run(runtime.status())
    assert status["ollama"]["model_registered"] is True
    assert status["ollama"]["reason"] == "RESOURCE_RELEASE_PENDING"
    assert status["ollama"]["admission_reason"] == "NATIVE_CLEANUP_PENDING"


def test_a_ready_service_has_no_admission_reason(tmp_path):
    provider = Provider(ready=True)
    runtime = configured_runtime(tmp_path, provider)
    status = asyncio.run(runtime.status())
    assert status["ollama"]["admission_reason"] is None
    assert status["ollama"]["model_registered"] is True


def test_an_unreachable_service_leaves_the_model_fact_unknown(tmp_path):
    """An unreachable service cannot answer whether the model is registered."""
    provider = Provider(reason="OLLAMA_UNAVAILABLE")
    runtime = configured_runtime(tmp_path, provider)
    status = asyncio.run(runtime.status())
    assert status["ollama"]["reachable"] is False
    assert status["ollama"]["model_registered"] is None
    assert status["ollama"]["admission_reason"] is None


def _retained_generation(tmp_path, runtime, provider, *, terminal: bool):
    """A generation of this product whose original wrapper is already gone."""
    import json
    owner = tmp_path / "owner.json"
    owner.write_text(json.dumps({"nonce": "n", "pid": 123, "birth_ticks": 456,
                                 "state": "exited" if terminal else "starting",
                                 "listener_owned": False}))
    native = {"nonce": "n", "owner": owner, "reader_state": "EOF", "reader_consumed": True}
    state = ProtocolState("n")
    state.feed_line(encode_frame("ROOT_READY", "n"))
    state.feed_line(encode_frame("JOB_STARTED", "n", pid=123, birth_ticks=456))
    if terminal:
        state.feed_line(encode_frame("JOB_EXITED", "n", job_empty=True, pid=123, birth_ticks=456))
    native["pipe_state"] = state
    runtime._native = native
    process = Process(provider)
    process.native = native
    process.returncode = 1
    runtime.process = process
    return native, process


def test_a_retained_generation_with_a_proven_terminal_can_be_reconciled(tmp_path):
    """The public stop is the controlled entry to the reconciliation.

    The original wrapper is gone and the terminal of this generation is
    proven: the same identity, the drained reader, the job-empty proof and
    the exit of the original wrapper. The owner settles that generation and
    the admission of a new analysis recovers.
    """
    provider = Provider(reason="OLLAMA_UNAVAILABLE")
    runtime = configured_runtime(tmp_path, provider)
    native, process = _retained_generation(tmp_path, runtime, provider, terminal=True)
    # The observation never clears the state of the generation.
    status = asyncio.run(runtime.status())
    assert runtime._native is native
    assert status["actions"]["can_stop"] is True
    assert status["ollama"]["state"] == "error"
    assert status["ollama"]["admission_reason"] == "NATIVE_TERMINAL_CLAIMED"
    # The controlled entry settles the generation.
    stopped = asyncio.run(runtime.stop())
    assert runtime._native is None
    assert stopped["ollama"]["managed"] is False
    # The admission of a new analysis recovers.
    assert runtime.native_admission()["admitted"] is True
    # Nothing was written into the dead pipe of the original wrapper.
    assert process.stdin.written == []


def test_a_retained_generation_without_a_proven_terminal_keeps_its_custody(tmp_path):
    """The same entry fails clearly and nothing is released."""
    provider = Provider(reason="OLLAMA_UNAVAILABLE")
    runtime = configured_runtime(tmp_path, provider)
    native, process = _retained_generation(tmp_path, runtime, provider, terminal=False)
    status = asyncio.run(runtime.status())
    assert status["actions"]["can_stop"] is True
    with pytest.raises(AppError) as raised:
        asyncio.run(runtime.stop())
    assert raised.value.code == "RESOURCE_RELEASE_PENDING"
    # The generation and the custody of it stay.
    assert runtime._native is native
    assert runtime.native_admission()["admitted"] is False
    assert process.stdin.written == []


def test_an_external_service_is_never_stopped_by_this_entry(tmp_path):
    """Without a generation of this product there is nothing to reconcile."""
    provider = Provider(ready=True)
    runtime = configured_runtime(tmp_path, provider)
    status = asyncio.run(runtime.status())
    assert status["actions"]["can_stop"] is False
    with pytest.raises(AppError) as raised:
        asyncio.run(runtime.stop())
    assert raised.value.code == "RUNTIME_NOT_OWNED"


def test_the_public_stop_entry_reconciles_a_retained_generation(tmp_path):
    """The public control entry is the one that settles the generation."""
    from fastapi.testclient import TestClient

    from app.config import Settings
    from app.main import create_app

    from test_engine_preview import FakeProvider, FakeRuntime

    provider = Provider(reason="OLLAMA_UNAVAILABLE")
    runtime = configured_runtime(tmp_path, provider)
    native, process = _retained_generation(tmp_path, runtime, provider, terminal=True)
    app = create_app(Settings(data_root=tmp_path / "data"), provider=FakeProvider(),
                     runtime=runtime)
    with TestClient(app) as client:
        status = client.get("/api/v1/runtime/status").json()["data"]
        assert status["ollama"]["admission_reason"] == "NATIVE_TERMINAL_CLAIMED"
        assert status["actions"]["can_stop"] is True
        # The observation cleared nothing.
        assert runtime._native is native
        response = client.post("/api/v1/runtime/ollama/stop",
                               headers={"X-LVW-Control": "local-ui"})
        assert response.status_code == 200, response.text
    # The original owner settled that generation and the admission recovers.
    assert runtime._native is None
    assert runtime.native_admission()["admitted"] is True
    assert process.stdin.written == []


def test_an_external_service_that_answers_is_never_stopped_by_this_owner(tmp_path):
    """The ownership is judged by the reachability, not by the model."""
    provider = Provider(reason="MODEL_NOT_INSTALLED")
    runtime = configured_runtime(tmp_path, provider)
    status = asyncio.run(runtime.status())
    assert status["ollama"]["reachable"] is True
    assert status["ollama"]["model_registered"] is False
    with pytest.raises(AppError) as raised:
        asyncio.run(runtime.stop())
    assert raised.value.code == "RUNTIME_NOT_OWNED"
    # Nothing was controlled on that service.
    assert runtime._native is None


def test_an_ambiguous_identity_leaves_the_model_fact_unknown(tmp_path):
    provider = Provider(reason="MODEL_IDENTITY_AMBIGUOUS")
    runtime = configured_runtime(tmp_path, provider)
    status = asyncio.run(runtime.status())
    assert status["ollama"]["reachable"] is True
    assert status["ollama"]["model_registered"] is None
    assert status["ollama"]["reason"] == "MODEL_IDENTITY_AMBIGUOUS"


def test_a_failed_registry_read_leaves_the_model_fact_unknown(tmp_path):
    provider = Provider(reason="OLLAMA_INVALID_RESPONSE")
    runtime = configured_runtime(tmp_path, provider)
    status = asyncio.run(runtime.status())
    assert status["ollama"]["model_registered"] is None
    assert status["ollama"]["reason"] == "OLLAMA_INVALID_RESPONSE"
