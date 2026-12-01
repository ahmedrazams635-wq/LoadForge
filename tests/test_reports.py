from __future__ import annotations

import csv
import json

from config.thresholds import Thresholds, evaluate_thresholds
from engine.load_engine import LoadTestConfig, LoadTestRunResult
from engine.requests_client import RequestResult
from metrics.calculator import calculate_metrics
from reports.report_generator import generate_all_reports


def _sample_run():
    config = LoadTestConfig(vusers=2, spawn_rate=2, duration_s=1, name="report_test")
    results = [
        RequestResult("health_check", 200, 20.0, True, timestamp=1000.0),
        RequestResult("health_check", 200, 25.0, True, timestamp=1000.5),
        RequestResult("list_items", 500, 40.0, False, error="HTTP 500", timestamp=1000.8),
    ]
    return LoadTestRunResult(config=config, results=results, started_at=1000.0, ended_at=1001.0)


def test_generate_all_reports_creates_expected_files(tmp_path):
    run = _sample_run()
    metrics = calculate_metrics(run.results, run.wall_clock_s)
    threshold_result = evaluate_thresholds(metrics, Thresholds())

    paths = generate_all_reports(run, metrics, threshold_result, tmp_path)

    assert paths["json"].exists()
    assert paths["csv"].exists()
    assert paths["html"].exists()


def test_json_report_contains_real_metrics(tmp_path):
    run = _sample_run()
    metrics = calculate_metrics(run.results, run.wall_clock_s)
    threshold_result = evaluate_thresholds(metrics, Thresholds())
    paths = generate_all_reports(run, metrics, threshold_result, tmp_path)

    data = json.loads(paths["json"].read_text())
    assert data["metrics"]["total_requests"] == 3
    assert data["metrics"]["total_failures"] == 1
    assert "thresholds" in data


def test_csv_report_has_one_row_per_request(tmp_path):
    run = _sample_run()
    metrics = calculate_metrics(run.results, run.wall_clock_s)
    threshold_result = evaluate_thresholds(metrics, Thresholds())
    paths = generate_all_reports(run, metrics, threshold_result, tmp_path)

    with paths["csv"].open() as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 3
    assert {r["label"] for r in rows} == {"health_check", "list_items"}


def test_html_report_contains_pass_fail_and_metrics(tmp_path):
    run = _sample_run()
    metrics = calculate_metrics(run.results, run.wall_clock_s)
    threshold_result = evaluate_thresholds(metrics, Thresholds())
    paths = generate_all_reports(run, metrics, threshold_result, tmp_path)

    html = paths["html"].read_text()
    assert "LoadForge Report" in html
    assert ("PASS" in html) or ("FAIL" in html)
    assert "Total Requests" in html


def test_charts_are_generated_when_matplotlib_available(tmp_path):
    from reports.charts import MATPLOTLIB_AVAILABLE

    run = _sample_run()
    metrics = calculate_metrics(run.results, run.wall_clock_s)
    threshold_result = evaluate_thresholds(metrics, Thresholds())
    generate_all_reports(run, metrics, threshold_result, tmp_path)

    pngs = list(tmp_path.glob("*.png"))
    if MATPLOTLIB_AVAILABLE:
        assert len(pngs) > 0
    else:
        assert len(pngs) == 0
