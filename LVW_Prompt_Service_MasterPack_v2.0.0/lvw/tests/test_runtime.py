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
    # The stop request travelled on the original wrapper pipe, bounded and
    # carrying only the nonce of this generation.
    assert process.stdin.written and all(item == b"n\n" for item in process.stdin.written)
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
