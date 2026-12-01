"""Turns raw RequestResult lists into aggregate performance metrics."""
from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field

from engine.requests_client import RequestResult


def percentile(sorted_values: list[float], pct: float) -> float:
    """Nearest-rank percentile. ``sorted_values`` must already be sorted ascending."""
    if not sorted_values:
        return 0.0
    if len(sorted_values) == 1:
        return sorted_values[0]
    k = (len(sorted_values) - 1) * (pct / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return sorted_values[int(k)]
    d0 = sorted_values[int(f)] * (c - k)
    d1 = sorted_values[int(c)] * (k - f)
    return d0 + d1


@dataclass
class PerLabelMetrics:
    label: str
    count: int
    failures: int
    avg_latency_ms: float
    p95_latency_ms: float


@dataclass
class MetricsReport:
    total_requests: int
    total_failures: int
    error_rate_pct: float
    rps: float
    avg_latency_ms: float
    median_latency_ms: float
    p90_latency_ms: float
    p95_latency_ms: float
    p99_latency_ms: float
    min_latency_ms: float
    max_latency_ms: float
    wall_clock_s: float
    per_label: list[PerLabelMetrics] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "total_requests": self.total_requests,
            "total_failures": self.total_failures,
            "error_rate_pct": round(self.error_rate_pct, 3),
            "rps": round(self.rps, 3),
            "avg_latency_ms": round(self.avg_latency_ms, 3),
            "median_latency_ms": round(self.median_latency_ms, 3),
            "p90_latency_ms": round(self.p90_latency_ms, 3),
            "p95_latency_ms": round(self.p95_latency_ms, 3),
            "p99_latency_ms": round(self.p99_latency_ms, 3),
            "min_latency_ms": round(self.min_latency_ms, 3),
            "max_latency_ms": round(self.max_latency_ms, 3),
            "wall_clock_s": round(self.wall_clock_s, 3),
            "per_label": [
                {
                    "label": pl.label,
                    "count": pl.count,
                    "failures": pl.failures,
                    "avg_latency_ms": round(pl.avg_latency_ms, 3),
                    "p95_latency_ms": round(pl.p95_latency_ms, 3),
                }
                for pl in self.per_label
            ],
        }


def calculate_metrics(results: list[RequestResult], wall_clock_s: float) -> MetricsReport:
    """Compute aggregate + per-label metrics. Handles the empty-results case safely."""
    if not results:
        return MetricsReport(
            total_requests=0,
            total_failures=0,
            error_rate_pct=0.0,
            rps=0.0,
            avg_latency_ms=0.0,
            median_latency_ms=0.0,
            p90_latency_ms=0.0,
            p95_latency_ms=0.0,
            p99_latency_ms=0.0,
            min_latency_ms=0.0,
            max_latency_ms=0.0,
            wall_clock_s=wall_clock_s,
            per_label=[],
        )

    latencies = sorted(r.latency_ms for r in results)
    total = len(results)
    failures = sum(1 for r in results if not r.success)
    wall_clock_s = max(wall_clock_s, 1e-9)  # avoid div by zero on near-instant runs

    labels = sorted({r.label for r in results})
    per_label: list[PerLabelMetrics] = []
    for label in labels:
        label_results = [r for r in results if r.label == label]
        label_latencies = sorted(r.latency_ms for r in label_results)
        per_label.append(
            PerLabelMetrics(
                label=label,
                count=len(label_results),
                failures=sum(1 for r in label_results if not r.success),
                avg_latency_ms=statistics.fmean(label_latencies),
                p95_latency_ms=percentile(label_latencies, 95),
            )
        )

    return MetricsReport(
        total_requests=total,
        total_failures=failures,
        error_rate_pct=(failures / total) * 100.0,
        rps=total / wall_clock_s,
        avg_latency_ms=statistics.fmean(latencies),
        median_latency_ms=statistics.median(latencies),
        p90_latency_ms=percentile(latencies, 90),
        p95_latency_ms=percentile(latencies, 95),
        p99_latency_ms=percentile(latencies, 99),
        min_latency_ms=min(latencies),
        max_latency_ms=max(latencies),
        wall_clock_s=wall_clock_s,
        per_label=per_label,
    )
