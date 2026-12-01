"""
Core concurrent load-generation engine.

LoadForge is a small, custom load-testing engine built on Python's
``threading`` and ``urllib`` standard-library modules. It is NOT Locust
and does not use Locust's distributed/event-loop architecture -- it is
a simple thread-per-virtual-user model, which is sufficient for the
scale of a portfolio demo project and keeps the dependency list empty.
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Callable

from engine.requests_client import RequestResult, RequestSpec, execute_request

Scenario = Callable[[], list[RequestSpec]]


@dataclass
class LoadTestConfig:
    """Parameters controlling one run of the load engine."""

    vusers: int = 5
    spawn_rate: float = 5.0  # virtual users started per second
    duration_s: float = 5.0
    think_time_s: float = 0.0  # pause between iterations of a vuser's journey
    request_timeout_s: float = 5.0
    name: str = "unnamed"


class ThreadSafeResultStore:
    """Collects RequestResult objects from many worker threads safely."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._results: list[RequestResult] = []

    def add(self, result: RequestResult) -> None:
        with self._lock:
            self._results.append(result)

    def snapshot(self) -> list[RequestResult]:
        with self._lock:
            return list(self._results)

    def __len__(self) -> int:
        with self._lock:
            return len(self._results)


@dataclass
class LoadTestRunResult:
    config: LoadTestConfig
    results: list[RequestResult]
    started_at: float
    ended_at: float

    @property
    def wall_clock_s(self) -> float:
        return self.ended_at - self.started_at


class LoadEngine:
    """Runs a scenario against ``base_url`` with N concurrent virtual users."""

    def __init__(self, base_url: str, scenario: Scenario, config: LoadTestConfig):
        self.base_url = base_url
        self.scenario = scenario
        self.config = config
        self._store = ThreadSafeResultStore()
        self._stop_event = threading.Event()

    def _vuser_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                specs = self.scenario()
            except Exception:
                specs = []
            for spec in specs:
                if self._stop_event.is_set():
                    break
                result = execute_request(self.base_url, spec, timeout=self.config.request_timeout_s)
                self._store.add(result)
            if self.config.think_time_s > 0:
                # Sleep in small slices so we notice stop_event promptly.
                remaining = self.config.think_time_s
                while remaining > 0 and not self._stop_event.is_set():
                    nap = min(0.05, remaining)
                    time.sleep(nap)
                    remaining -= nap

    def run(self) -> LoadTestRunResult:
        self._stop_event.clear()
        threads: list[threading.Thread] = []
        started_at = time.time()

        # Ramp-up: spawn vusers at the configured spawn_rate (users/sec).
        delay_between_spawns = 0.0
        if self.config.spawn_rate > 0 and self.config.vusers > 1:
            delay_between_spawns = 1.0 / self.config.spawn_rate

        for i in range(self.config.vusers):
            t = threading.Thread(target=self._vuser_loop, daemon=True)
            threads.append(t)
            t.start()
            if delay_between_spawns > 0 and i < self.config.vusers - 1:
                time.sleep(delay_between_spawns)

        # Let the test run for the configured duration (measured from the
        # start of ramp-up, matching how spawn_rate/duration are typically
        # described in load-testing tools).
        elapsed_during_rampup = time.time() - started_at
        remaining_duration = max(0.0, self.config.duration_s - elapsed_during_rampup)
        time.sleep(remaining_duration)

        self._stop_event.set()
        for t in threads:
            t.join(timeout=self.config.request_timeout_s + 2)

        ended_at = time.time()
        return LoadTestRunResult(
            config=self.config,
            results=self._store.snapshot(),
            started_at=started_at,
            ended_at=ended_at,
        )
