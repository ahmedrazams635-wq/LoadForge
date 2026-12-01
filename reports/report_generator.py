"""Writes JSON, CSV, and HTML reports for a completed load test run."""
from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from config.thresholds import ThresholdResult
from engine.load_engine import LoadTestRunResult
from metrics.calculator import MetricsReport
from reports.charts import generate_charts


def write_json_report(path: Path, metrics: MetricsReport, threshold_result: ThresholdResult, run: LoadTestRunResult) -> None:
    payload = {
        "scenario": run.config.name,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "config": {
            "vusers": run.config.vusers,
            "spawn_rate": run.config.spawn_rate,
            "duration_s": run.config.duration_s,
            "think_time_s": run.config.think_time_s,
        },
        "metrics": metrics.as_dict(),
        "thresholds": {
            "passed": threshold_result.passed,
            "checks": [
                {
                    "name": c.name,
                    "passed": c.passed,
                    "actual": round(c.actual, 3),
                    "limit": c.limit,
                    "comparison": c.comparison,
                }
                for c in threshold_result.checks
            ],
        },
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def write_csv_report(path: Path, run: LoadTestRunResult) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["label", "status_code", "latency_ms", "success", "error", "timestamp"])
        for r in run.results:
            writer.writerow([r.label, r.status_code, round(r.latency_ms, 3), r.success, r.error or "", r.timestamp])


_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>LoadForge Report - {scenario}</title>
<style>
  body {{ font-family: -apple-system, Segoe UI, Arial, sans-serif; margin: 2rem; background: #f8fafc; color: #0f172a; }}
  h1 {{ margin-bottom: 0.2rem; }}
  .subtitle {{ color: #64748b; margin-top: 0; }}
  .status {{ display: inline-block; padding: 0.3rem 0.8rem; border-radius: 999px; font-weight: 600; }}
  .pass {{ background: #dcfce7; color: #166534; }}
  .fail {{ background: #fee2e2; color: #991b1b; }}
  table {{ border-collapse: collapse; width: 100%; margin: 1rem 0; background: white; }}
  th, td {{ border: 1px solid #e2e8f0; padding: 0.5rem 0.8rem; text-align: left; }}
  th {{ background: #f1f5f9; }}
  .charts img {{ max-width: 100%; margin: 1rem 0; border: 1px solid #e2e8f0; border-radius: 8px; }}
  .card {{ background: white; border: 1px solid #e2e8f0; border-radius: 8px; padding: 1rem 1.5rem; margin-bottom: 1rem; }}
</style>
</head>
<body>
  <h1>LoadForge Report</h1>
  <p class="subtitle">Scenario: <strong>{scenario}</strong> | Generated: {generated_at}</p>

  <div class="card">
    <h2>Result: <span class="status {status_class}">{status_text}</span></h2>
    <table>
      <tr><th>Check</th><th>Actual</th><th>Comparison</th><th>Limit</th><th>Pass</th></tr>
      {threshold_rows}
    </table>
  </div>

  <div class="card">
    <h2>Summary Metrics</h2>
    <table>
      <tr><th>Total Requests</th><td>{total_requests}</td><th>Total Failures</th><td>{total_failures}</td></tr>
      <tr><th>Error Rate</th><td>{error_rate_pct}%</td><th>RPS</th><td>{rps}</td></tr>
      <tr><th>Avg Latency</th><td>{avg_latency_ms} ms</td><th>Median Latency</th><td>{median_latency_ms} ms</td></tr>
      <tr><th>P90 Latency</th><td>{p90_latency_ms} ms</td><th>P95 Latency</th><td>{p95_latency_ms} ms</td></tr>
      <tr><th>P99 Latency</th><td>{p99_latency_ms} ms</td><th>Wall Clock</th><td>{wall_clock_s} s</td></tr>
      <tr><th>Min Latency</th><td>{min_latency_ms} ms</td><th>Max Latency</th><td>{max_latency_ms} ms</td></tr>
    </table>
  </div>

  <div class="card">
    <h2>Per-Request Breakdown</h2>
    <table>
      <tr><th>Label</th><th>Count</th><th>Failures</th><th>Avg Latency (ms)</th><th>P95 Latency (ms)</th></tr>
      {per_label_rows}
    </table>
  </div>

  <div class="card charts">
    <h2>Charts</h2>
    {chart_tags}
  </div>
</body>
</html>
"""


def write_html_report(
    path: Path,
    metrics: MetricsReport,
    threshold_result: ThresholdResult,
    run: LoadTestRunResult,
    chart_filenames: list[str],
) -> None:
    threshold_rows = "\n".join(
        f"<tr><td>{c.name}</td><td>{round(c.actual, 3)}</td><td>{c.comparison}</td>"
        f"<td>{c.limit}</td><td>{'✅' if c.passed else '❌'}</td></tr>"
        for c in threshold_result.checks
    )
    per_label_rows = "\n".join(
        f"<tr><td>{pl.label}</td><td>{pl.count}</td><td>{pl.failures}</td>"
        f"<td>{round(pl.avg_latency_ms, 3)}</td><td>{round(pl.p95_latency_ms, 3)}</td></tr>"
        for pl in metrics.per_label
    )
    chart_tags = "\n".join(f'<img src="{fname}" alt="{fname}">' for fname in chart_filenames) or "<p>No charts generated.</p>"

    html = _HTML_TEMPLATE.format(
        scenario=run.config.name,
        generated_at=datetime.now(timezone.utc).isoformat(),
        status_class="pass" if threshold_result.passed else "fail",
        status_text="PASS" if threshold_result.passed else "FAIL",
        threshold_rows=threshold_rows,
        total_requests=metrics.total_requests,
        total_failures=metrics.total_failures,
        error_rate_pct=round(metrics.error_rate_pct, 3),
        rps=round(metrics.rps, 3),
        avg_latency_ms=round(metrics.avg_latency_ms, 3),
        median_latency_ms=round(metrics.median_latency_ms, 3),
        p90_latency_ms=round(metrics.p90_latency_ms, 3),
        p95_latency_ms=round(metrics.p95_latency_ms, 3),
        p99_latency_ms=round(metrics.p99_latency_ms, 3),
        wall_clock_s=round(metrics.wall_clock_s, 3),
        min_latency_ms=round(metrics.min_latency_ms, 3),
        max_latency_ms=round(metrics.max_latency_ms, 3),
        per_label_rows=per_label_rows,
        chart_tags=chart_tags,
    )
    path.write_text(html, encoding="utf-8")


def generate_all_reports(
    run: LoadTestRunResult,
    metrics: MetricsReport,
    threshold_result: ThresholdResult,
    out_dir: Path,
) -> dict[str, Path]:
    """Writes json/csv/html reports plus charts into ``out_dir``. Returns paths written."""
    out_dir.mkdir(parents=True, exist_ok=True)
    chart_filenames = generate_charts(run.results, metrics, out_dir)

    json_path = out_dir / f"{run.config.name}_report.json"
    csv_path = out_dir / f"{run.config.name}_report.csv"
    html_path = out_dir / f"{run.config.name}_report.html"

    write_json_report(json_path, metrics, threshold_result, run)
    write_csv_report(csv_path, run)
    write_html_report(html_path, metrics, threshold_result, run, chart_filenames)

    return {"json": json_path, "csv": csv_path, "html": html_path}
