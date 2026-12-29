from __future__ import annotations

from config.thresholds import Thresholds, evaluate_thresholds
from engine.requests_client import RequestResult
from metrics.calculator import calculate_metrics


def _results(n_ok, n_fail, latency_ms=50.0):
    out = [RequestResult("x", 200, latency_ms, True, timestamp=0.0) for _ in range(n_ok)]
    out += [RequestResult("x", 500, latency_ms, False, error="HTTP 500", timestamp=0.0) for _ in range(n_fail)]
    return out


def test_all_checks_pass_when_within_limits():
    metrics = calculate_metrics(_results(100, 0, latency_ms=50), wall_clock_s=10)
    thresholds = Thresholds(max_error_rate_pct=5, max_avg_latency_ms=100, max_p95_latency_ms=200, min_rps=1)
    result = evaluate_thresholds(metrics, thresholds)
    assert result.passed is True
    assert all(c.passed for c in result.checks)


def test_error_rate_failure_is_detected():
    metrics = calculate_metrics(_results(80, 20, latency_ms=50), wall_clock_s=10)  # 20% error rate
    thresholds = Thresholds(max_error_rate_pct=5)
    result = evaluate_thresholds(metrics, thresholds)
    assert result.passed is False
    error_check = next(c for c in result.checks if c.name == "error_rate_pct")
    assert error_check.passed is False


def test_latency_threshold_failure_is_detected():
    metrics = calculate_metrics(_results(100, 0, latency_ms=900), wall_clock_s=10)
    thresholds = Thresholds(max_avg_latency_ms=100, max_p95_latency_ms=100)
    result = evaluate_thresholds(metrics, thresholds)
    assert result.passed is False


def test_min_rps_failure_is_detected():
    metrics = calculate_metrics(_results(5, 0, latency_ms=10), wall_clock_s=100)  # 0.05 rps
    thresholds = Thresholds(min_rps=10)
    result = evaluate_thresholds(metrics, thresholds)
    rps_check = next(c for c in result.checks if c.name == "rps")
    assert rps_check.passed is False
    assert result.passed is False


def test_run_with_no_requests_fails():
    metrics = calculate_metrics([], wall_clock_s=1)
    result = evaluate_thresholds(metrics, Thresholds())
    assert result.passed is False
    assert [c.name for c in result.checks if not c.passed] == ["total_requests"]
