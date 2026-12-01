from __future__ import annotations

import pytest

from config.scenarios import SCENARIOS, TEST_MODES, get_scenario, get_test_mode


def test_all_test_modes_have_positive_duration_and_vusers():
    for name, preset in TEST_MODES.items():
        assert preset.vusers >= 1, name
        assert preset.duration_s > 0, name


def test_get_test_mode_returns_independent_copy():
    a = get_test_mode("smoke")
    b = get_test_mode("smoke")
    a.vusers = 999
    assert b.vusers != 999  # mutating one copy must not affect another


def test_get_test_mode_unknown_raises():
    with pytest.raises(ValueError):
        get_test_mode("not_a_real_mode")


def test_get_scenario_unknown_raises():
    with pytest.raises(ValueError):
        get_scenario("not_a_real_scenario")


def test_all_scenarios_return_nonempty_request_lists():
    for name, fn in SCENARIOS.items():
        specs = fn()
        assert len(specs) > 0, name
        for spec in specs:
            assert spec.method in {"GET", "POST", "PUT", "DELETE", "PATCH"}
            assert spec.path.startswith("/")


def test_default_test_modes_are_short_by_design():
    # Guard against accidentally bumping default durations up and
    # overwhelming the host machine when the suite runs unattended.
    for name, preset in TEST_MODES.items():
        assert preset.duration_s <= 20, f"{name} duration should stay short by default"
        assert preset.vusers <= 50, f"{name} vuser count should stay bounded by default"
