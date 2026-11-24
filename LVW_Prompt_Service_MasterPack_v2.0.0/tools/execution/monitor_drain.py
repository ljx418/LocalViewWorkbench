"""Continuous resource monitoring with an explicit stop/drain terminal.

The probe stays the production ``app.resources.snapshot``. This module owns
only the dispatch, stop and drain accounting:

* a stop request prevents new observations, it never cancels an observation
  that was already dispatched and then calls the result a drain;
* the single in-flight observation is carried by a retained task, and the
  drain wait uses a shield so a deadline cannot discard it;
* a drain timeout keeps the task identity and the unfinished fact. It never
  invents a completion and never drops the observation before settlement;
* a late error, a GPU reading at or above the hard limit and an available RAM
  reading below the hard limit all append a blocking record.

States: NEW -> RUNNING -> STOP_REQUESTED -> DRAINED or UNKNOWN.
"""
from __future__ import annotations

import asyncio
import time

NEW = "NEW"
RUNNING = "RUNNING"
STOP_REQUESTED = "STOP_REQUESTED"
DRAINED = "DRAINED"
UNKNOWN = "UNKNOWN"

GPU_LIMIT_MIB = 23552
RAM_LIMIT_MIB = 2048
BASELINE_SLACK_MIB = 1024


def terminal_sample_ok(sample, baseline) -> bool:
    """The final independent sample rule. Unchanged by this correction."""
    if not isinstance(sample, dict) or not isinstance(baseline, dict):
        return False
    used = sample.get("gpu_used_mib")
    ram = sample.get("available_ram_mib")
    base = baseline.get("gpu_used_mib")
    if type(used) is not int or type(ram) is not int or type(base) is not int:
        return False
    return bool(used < GPU_LIMIT_MIB and ram >= RAM_LIMIT_MIB and used <= base + BASELINE_SLACK_MIB)


class ResourceMonitor:
    """Dispatch, stop and drain one continuous resource observation series."""

    def __init__(self, snapshot, *, interval: float = 1.0,
                 gpu_limit_mib: int = GPU_LIMIT_MIB, ram_limit_mib: int = RAM_LIMIT_MIB,
                 drain_deadline: float = 30.0, clock=time.monotonic, on_blocking=None):
        self._snapshot = snapshot
        self._interval = interval
        self._gpu_limit = gpu_limit_mib
        self._ram_limit = ram_limit_mib
        self._drain_deadline = drain_deadline
        self._clock = clock
        self._on_blocking = on_blocking
        self.state = NEW
        self.observations: list[dict] = []
        self.errors: list[dict] = []
        self.blocking: list[dict] = []
        self.dispatched = 0
        self.completed = 0
        self.settled = 0
        self.drain_timed_out = False
        self._task = None
        self._inflight = None
        self._stop = asyncio.Event()
        self._wake = asyncio.Event()
        self._drain = None

    def set_on_blocking(self, callback) -> None:
        """The run flow that must stop when an observation violates.

        The monitor owns the observation series only. It notifies the caller
        and never cancels the run flow itself, and it never cancels the
        observation that was already dispatched.
        """
        self._on_blocking = callback

    def _block(self, index, record) -> None:
        """Record a blocking fact and notify the run flow."""
        self.blocking.append(record)
        callback = self._on_blocking
        if callback is None:
            return
        try:
            callback(record)
        except Exception as error:  # noqa: BLE001 - a failed notification blocks
            self.errors.append({"observation": index,
                                "error": "BLOCKING_NOTIFY_" + type(error).__name__})

    async def start(self) -> "ResourceMonitor":
        if self._task is None:
            self.state = RUNNING
            self._task = asyncio.create_task(self._loop())
        return self

    async def _observe(self):
        sample = await self._snapshot()
        if not isinstance(sample, dict):
            raise ValueError("RESOURCE_SAMPLE_MALFORMED")
        return sample

    def _within_limits(self, sample) -> bool:
        used = sample.get("gpu_used_mib")
        ram = sample.get("available_ram_mib")
        if type(used) is not int or type(ram) is not int:
            return False
        return not (used >= self._gpu_limit or ram < self._ram_limit)

    async def _loop(self):
        while True:
            # The stop flag is checked before every new observation.
            if self._stop.is_set():
                return
            index = self.dispatched + 1
            task = asyncio.create_task(self._observe())
            self._inflight = task
            self.dispatched = index
            try:
                # The shield keeps an already dispatched observation alive even
                # when the surrounding monitor task is cancelled.
                sample = await asyncio.shield(task)
            except asyncio.CancelledError:
                raise
            except BaseException as error:
                self.settled += 1
                self.errors.append({"observation": index, "error": type(error).__name__})
                self._block(index, {"observation": index, "reason": "RESOURCE_OBSERVATION_FAILED",
                                    "error": type(error).__name__})
            else:
                self.settled += 1
                self.completed += 1
                self.observations.append({"observation": index, "at_monotonic": self._clock(), **sample})
                if not self._within_limits(sample):
                    self._block(index, {"observation": index, "reason": "RESOURCE_THRESHOLD_VIOLATION",
                                        "gpu_used_mib": sample.get("gpu_used_mib"),
                                        "available_ram_mib": sample.get("available_ram_mib")})
            self._inflight = None
            try:
                await asyncio.wait_for(self._wake.wait(), timeout=self._interval)
            except asyncio.TimeoutError:
                pass
            self._wake.clear()
            if self._stop.is_set():
                return

    async def stop(self) -> dict:
        """Stop dispatching and drain the observations already issued."""
        if self._drain is not None:
            return self._drain
        self._stop.set()
        self._wake.set()
        self.state = STOP_REQUESTED
        task = self._task
        if task is None:
            self.state = DRAINED
            self._drain = self._result("DRAINED", None)
            return self._drain
        remaining = max(0.0, self._drain_deadline)
        try:
            await asyncio.wait_for(asyncio.shield(task), timeout=remaining)
        except asyncio.TimeoutError:
            # The observation keeps running. Its identity and its unfinished
            # fact stay visible; nothing is settled on its behalf.
            self.drain_timed_out = True
            self.state = UNKNOWN
            self._drain = self._result(UNKNOWN, "DRAIN_TIMEOUT")
        except asyncio.CancelledError:
            raise
        except BaseException as error:
            self.state = UNKNOWN
            self._drain = self._result(UNKNOWN, "DRAIN_" + type(error).__name__)
        else:
            pending = self.dispatched - self.settled
            self.state = DRAINED if pending == 0 else UNKNOWN
            self._drain = self._result(self.state, None if pending == 0 else "OBSERVATION_UNSETTLED")
        return self._drain

    def _result(self, state, reason) -> dict:
        return {"state": state, "reason": reason, "dispatched": self.dispatched,
                "completed": self.completed, "settled": self.settled,
                "pending": self.dispatched - self.settled,
                "observation_still_running": self._inflight is not None
                and not self._inflight.done(),
                "errors": list(self.errors), "blocking": list(self.blocking)}

    def report(self) -> dict:
        """The archived observation series and its terminal accounting."""
        return {"state": self.state, "dispatched": self.dispatched, "completed": self.completed,
                "settled": self.settled, "drain_timed_out": self.drain_timed_out,
                "observation_still_running": self._inflight is not None
                and not self._inflight.done(),
                "observations": list(self.observations), "errors": list(self.errors),
                "blocking": list(self.blocking)}
