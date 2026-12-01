from __future__ import annotations

import threading
import time

from config.scenarios import read_only_journey
from engine.load_engine import LoadEngine, LoadTestConfig, ThreadSafeResultStore
from engine.requests_client import RequestResult


def test_thread_safe_store_no_lost_updates_under_concurrency():
    store = ThreadSafeResultStore()

    def add_many():
        for i in range(200):
            store.add(RequestResult(label="x", status_code=200, latency_ms=1.0, success=True, timestamp=time.time()))

    threads = [threading.Thread(target=add_many) for _ in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert len(store) == 2000  # 10 threads * 200 adds, nothing lost to a race


def test_load_engine_runs_and_collects_results(api_server):
    config = LoadTestConfig(vusers=3, spawn_rate=3, duration_s=1.0, think_time_s=0.0, name="unit_test")
    engine = LoadEngine(base_url=api_server.base_url, scenario=read_only_journey, config=config)
    result = engine.run()

    assert len(result.results) > 0
    assert all(r.label in {"health_check", "list_items"} for r in result.results)


def test_load_engine_respects_vuser_count_does_not_explode(api_server):
    # With 1 vuser and a short duration, request count should be modest
    # (bounds-check that we are not silently spawning extra threads).
    config = LoadTestConfig(vusers=1, spawn_rate=1, duration_s=0.5, think_time_s=0.05, name="bounded")
    engine = LoadEngine(base_url=api_server.base_url, scenario=read_only_journey, config=config)
    result = engine.run()
    # journey has 2 requests; with ~0.5s runtime and 0.05s think time, expect a small, bounded count
    assert 0 < len(result.results) < 50


def test_load_engine_duration_is_roughly_honored(api_server):
    config = LoadTestConfig(vusers=2, spawn_rate=2, duration_s=1.0, think_time_s=0.0, name="timing")
    engine = LoadEngine(base_url=api_server.base_url, scenario=read_only_journey, config=config)
    result = engine.run()
    # allow generous slack for thread join/scheduling overhead
    assert 0.8 <= result.wall_clock_s <= 3.0


def test_load_engine_handles_scenario_that_raises(api_server):
    def broken_scenario():
        raise RuntimeError("boom")

    config = LoadTestConfig(vusers=1, spawn_rate=1, duration_s=0.3, name="broken")
    engine = LoadEngine(base_url=api_server.base_url, scenario=broken_scenario, config=config)
    result = engine.run()  # must not raise
    assert result.results == []
