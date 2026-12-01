"""
Test-mode presets and the request journeys LoadForge exercises.

Durations are kept intentionally short by default so the full suite
(including a real end-to-end run) finishes quickly and does not
overwhelm the host machine. Any value can be overridden from the CLI.
"""
from __future__ import annotations

from engine.load_engine import LoadTestConfig
from engine.requests_client import RequestSpec

# ---------------------------------------------------------------------------
# Request journeys (what a virtual user actually does on each iteration)
# ---------------------------------------------------------------------------


def default_journey() -> list[RequestSpec]:
    """A realistic mixed-read/write user journey against the sample API."""
    return [
        RequestSpec("GET", "/health", name="health_check"),
        RequestSpec("GET", "/api/items", name="list_items"),
        RequestSpec("POST", "/api/items", body={"name": "load-test-item"}, name="create_item"),
        RequestSpec("GET", "/api/items/1", name="get_item"),
    ]


def read_only_journey() -> list[RequestSpec]:
    return [
        RequestSpec("GET", "/health", name="health_check"),
        RequestSpec("GET", "/api/items", name="list_items"),
    ]


def error_prone_journey() -> list[RequestSpec]:
    return [
        RequestSpec("GET", "/api/error", name="flaky_endpoint"),
    ]


def slow_journey() -> list[RequestSpec]:
    return [
        RequestSpec("GET", "/api/slow?ms=100", name="slow_endpoint"),
    ]


SCENARIOS = {
    "default": default_journey,
    "read_only": read_only_journey,
    "error_prone": error_prone_journey,
    "slow": slow_journey,
}


# ---------------------------------------------------------------------------
# Test-mode presets: smoke / load / stress / spike / soak
# ---------------------------------------------------------------------------
# Kept deliberately small/short by default -- these are meant to prove the
# engine and reporting work end-to-end against a local demo API, not to
# benchmark real infrastructure. Override vusers/duration from the CLI for
# heavier runs.

TEST_MODES: dict[str, LoadTestConfig] = {
    "smoke": LoadTestConfig(vusers=1, spawn_rate=1, duration_s=2, think_time_s=0.0, name="smoke"),
    "load": LoadTestConfig(vusers=10, spawn_rate=5, duration_s=5, think_time_s=0.05, name="load"),
    "stress": LoadTestConfig(vusers=30, spawn_rate=15, duration_s=6, think_time_s=0.0, name="stress"),
    "spike": LoadTestConfig(vusers=50, spawn_rate=50, duration_s=3, think_time_s=0.0, name="spike"),
    "soak": LoadTestConfig(vusers=5, spawn_rate=5, duration_s=15, think_time_s=0.2, name="soak"),
}


def get_test_mode(name: str) -> LoadTestConfig:
    if name not in TEST_MODES:
        raise ValueError(f"Unknown test mode '{name}'. Choices: {list(TEST_MODES)}")
    # Return a copy so callers can mutate without affecting the preset.
    preset = TEST_MODES[name]
    return LoadTestConfig(
        vusers=preset.vusers,
        spawn_rate=preset.spawn_rate,
        duration_s=preset.duration_s,
        think_time_s=preset.think_time_s,
        request_timeout_s=preset.request_timeout_s,
        name=preset.name,
    )


def get_scenario(name: str):
    if name not in SCENARIOS:
        raise ValueError(f"Unknown scenario '{name}'. Choices: {list(SCENARIOS)}")
    return SCENARIOS[name]
