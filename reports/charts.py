"""
Matplotlib chart generation for LoadForge reports.

Matplotlib is the one third-party (but already-available) package
LoadForge uses, purely for static PNG charts embedded in HTML reports.
If matplotlib is unavailable, chart generation is skipped gracefully
and the HTML/JSON/CSV reports are still produced in full.
"""
from __future__ import annotations

from pathlib import Path

from engine.requests_client import RequestResult
from metrics.calculator import MetricsReport

try:
    import matplotlib

    matplotlib.use("Agg")  # headless rendering, no display needed
    import matplotlib.pyplot as plt

    MATPLOTLIB_AVAILABLE = True
except ImportError:  # pragma: no cover - exercised only when matplotlib is missing
    MATPLOTLIB_AVAILABLE = False


def generate_charts(results: list[RequestResult], metrics: MetricsReport, out_dir: Path) -> list[str]:
    """Generate latency, throughput, and error charts. Returns list of filenames written."""
    if not MATPLOTLIB_AVAILABLE or not results:
        return []

    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[str] = []

    # 1. Latency distribution histogram
    fig, ax = plt.subplots(figsize=(7, 4))
    latencies = [r.latency_ms for r in results]
    ax.hist(latencies, bins=min(30, max(5, len(latencies) // 5 or 1)), color="#3b82f6", edgecolor="white")
    ax.set_title("Latency Distribution")
    ax.set_xlabel("Latency (ms)")
    ax.set_ylabel("Request count")
    fig.tight_layout()
    fname = "latency_distribution.png"
    fig.savefig(out_dir / fname, dpi=110)
    plt.close(fig)
    written.append(fname)

    # 2. Throughput over time (requests completed per 1-second bucket)
    if results:
        start_ts = min(r.timestamp for r in results)
        buckets: dict[int, int] = {}
        for r in results:
            bucket = int(r.timestamp - start_ts)
            buckets[bucket] = buckets.get(bucket, 0) + 1
        max_bucket = max(buckets) if buckets else 0
        xs = list(range(max_bucket + 1))
        ys = [buckets.get(x, 0) for x in xs]

        fig, ax = plt.subplots(figsize=(7, 4))
        ax.plot(xs, ys, color="#16a34a", marker="o", markersize=3)
        ax.set_title("Throughput Over Time")
        ax.set_xlabel("Elapsed time (s)")
        ax.set_ylabel("Requests completed")
        fig.tight_layout()
        fname = "throughput_over_time.png"
        fig.savefig(out_dir / fname, dpi=110)
        plt.close(fig)
        written.append(fname)

    # 3. Errors by request label
    fig, ax = plt.subplots(figsize=(7, 4))
    labels = [pl.label for pl in metrics.per_label]
    failures = [pl.failures for pl in metrics.per_label]
    successes = [pl.count - pl.failures for pl in metrics.per_label]
    if labels:
        ax.bar(labels, successes, label="success", color="#16a34a")
        ax.bar(labels, failures, bottom=successes, label="failure", color="#dc2626")
        ax.set_title("Requests by Label (success vs failure)")
        ax.set_ylabel("Request count")
        ax.legend()
        fig.autofmt_xdate(rotation=30)
    fig.tight_layout()
    fname = "errors_by_label.png"
    fig.savefig(out_dir / fname, dpi=110)
    plt.close(fig)
    written.append(fname)

    return written
