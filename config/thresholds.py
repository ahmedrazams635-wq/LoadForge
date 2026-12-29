"""Configurable performance thresholds and PASS/FAIL evaluation."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Thresholds:
    """Pass/fail criteria evaluated against a MetricsReport."""

    max_error_rate_pct: float = 5.0
    max_avg_latency_ms: float = 500.0
    max_p95_latency_ms: float = 1000.0
    min_rps: float = 0.0


@dataclass
class ThresholdCheck:
    name: str
    passed: bool
    actual: float
    limit: float
    comparison: str  # "<=" or ">="


@dataclass
class ThresholdResult:
    checks: list[ThresholdCheck]

    @property
    def passed(self) -> bool:
        return all(c.passed for c in self.checks)


def evaluate_thresholds(metrics, thresholds: Thresholds) -> ThresholdResult:
    """``metrics`` is a metrics.calculator.MetricsReport."""
    checks = [
        # A run that sent nothing has 0% errors and 0ms latency; it must not pass.
        ThresholdCheck(
            name="total_requests",
            passed=metrics.total_requests >= 1,
            actual=metrics.total_requests,
            limit=1,
            comparison=">=",
        ),
        ThresholdCheck(
            name="error_rate_pct",
            passed=metrics.error_rate_pct <= thresholds.max_error_rate_pct,
            actual=metrics.error_rate_pct,
            limit=thresholds.max_error_rate_pct,
            comparison="<=",
        ),
        ThresholdCheck(
            name="avg_latency_ms",
            passed=metrics.avg_latency_ms <= thresholds.max_avg_latency_ms,
            actual=metrics.avg_latency_ms,
            limit=thresholds.max_avg_latency_ms,
            comparison="<=",
        ),
        ThresholdCheck(
            name="p95_latency_ms",
            passed=metrics.p95_latency_ms <= thresholds.max_p95_latency_ms,
            actual=metrics.p95_latency_ms,
            limit=thresholds.max_p95_latency_ms,
            comparison="<=",
        ),
        ThresholdCheck(
            name="rps",
            passed=metrics.rps >= thresholds.min_rps,
            actual=metrics.rps,
            limit=thresholds.min_rps,
            comparison=">=",
        ),
    ]
    return ThresholdResult(checks=checks)
