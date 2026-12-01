from __future__ import annotations

from engine.requests_client import RequestResult
from metrics.calculator import calculate_metrics, percentile


def _mk(latency_ms, success=True, label="x", status=200):
    return RequestResult(label=label, status_code=status, latency_ms=latency_ms, success=success, timestamp=0.0)


def test_percentile_known_values():
    values = [10, 20, 30, 40, 50]
    assert percentile(values, 0) == 10
    assert percentile(values, 100) == 50
    assert percentile(values, 50) == 30


def test_percentile_empty_list_returns_zero():
    assert percentile([], 95) == 0.0


def test_calculate_metrics_empty_results():
    metrics = calculate_metrics([], wall_clock_s=5.0)
    assert metrics.total_requests == 0
    assert metrics.error_rate_pct == 0.0
    assert metrics.rps == 0.0


def test_calculate_metrics_basic_aggregates():
    results = [_mk(100), _mk(200), _mk(300), _mk(400), _mk(500, success=False, status=500)]
    metrics = calculate_metrics(results, wall_clock_s=5.0)

    assert metrics.total_requests == 5
    assert metrics.total_failures == 1
    assert metrics.error_rate_pct == 20.0
    assert metrics.rps == 1.0  # 5 requests / 5 seconds
    assert metrics.avg_latency_ms == 300.0
    assert metrics.median_latency_ms == 300.0
    assert metrics.min_latency_ms == 100.0
    assert metrics.max_latency_ms == 500.0


def test_calculate_metrics_per_label_breakdown():
    results = [
        _mk(100, label="a"),
        _mk(200, label="a"),
        _mk(50, label="b", success=False, status=500),
    ]
    metrics = calculate_metrics(results, wall_clock_s=1.0)
    by_label = {pl.label: pl for pl in metrics.per_label}

    assert by_label["a"].count == 2
    assert by_label["a"].failures == 0
    assert by_label["b"].count == 1
    assert by_label["b"].failures == 1


def test_calculate_metrics_handles_near_zero_wall_clock():
    results = [_mk(10)]
    metrics = calculate_metrics(results, wall_clock_s=0.0)
    assert metrics.rps > 0  # must not divide by zero / raise
