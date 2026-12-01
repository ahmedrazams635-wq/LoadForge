"""
LoadForge CLI.

Examples
--------
Run a short smoke test against the bundled sample API and generate reports:

    python cli.py run --mode smoke

Run a heavier custom load test against an external target:

    python cli.py run --mode load --target http://localhost:9000 --scenario read_only \\
        --vusers 20 --duration 10 --max-error-rate 2 --max-p95 300

List available report files:

    python cli.py list-reports
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from app.sample_api import SampleAPIServer
from config.scenarios import SCENARIOS, TEST_MODES, get_scenario, get_test_mode
from config.thresholds import Thresholds, evaluate_thresholds
from engine.load_engine import LoadEngine
from metrics.calculator import calculate_metrics
from reports.report_generator import generate_all_reports

REPORTS_DIR = Path(__file__).parent / "reports" / "output"


def run_command(args: argparse.Namespace) -> int:
    test_config = get_test_mode(args.mode)
    if args.vusers is not None:
        test_config.vusers = args.vusers
    if args.spawn_rate is not None:
        test_config.spawn_rate = args.spawn_rate
    if args.duration is not None:
        test_config.duration_s = args.duration
    test_config.name = args.mode

    scenario_fn = get_scenario(args.scenario)

    server = None
    target = args.target
    if target is None:
        print("No --target given; starting the bundled sample API on a local port...")
        server = SampleAPIServer(port=0).start()
        target = server.base_url
        time.sleep(0.1)  # let the server socket fully settle

    print(f"Running '{args.mode}' mode against {target} "
          f"(vusers={test_config.vusers}, spawn_rate={test_config.spawn_rate}, "
          f"duration={test_config.duration_s}s, scenario={args.scenario})")

    try:
        engine = LoadEngine(base_url=target, scenario=scenario_fn, config=test_config)
        run_result = engine.run()
    finally:
        if server is not None:
            server.stop()

    metrics = calculate_metrics(run_result.results, run_result.wall_clock_s)
    thresholds = Thresholds(
        max_error_rate_pct=args.max_error_rate,
        max_avg_latency_ms=args.max_avg_latency,
        max_p95_latency_ms=args.max_p95,
        min_rps=args.min_rps,
    )
    threshold_result = evaluate_thresholds(metrics, thresholds)
    paths = generate_all_reports(run_result, metrics, threshold_result, REPORTS_DIR)

    print()
    print(f"Total requests: {metrics.total_requests}  Failures: {metrics.total_failures}  "
          f"Error rate: {metrics.error_rate_pct:.2f}%")
    print(f"RPS: {metrics.rps:.2f}  Avg: {metrics.avg_latency_ms:.1f}ms  "
          f"P90: {metrics.p90_latency_ms:.1f}ms  P95: {metrics.p95_latency_ms:.1f}ms  "
          f"P99: {metrics.p99_latency_ms:.1f}ms")
    print(f"Result: {'PASS' if threshold_result.passed else 'FAIL'}")
    print(f"Reports written to: {paths['html']}, {paths['json']}, {paths['csv']}")

    return 0 if threshold_result.passed else 1


def list_reports_command(_args: argparse.Namespace) -> int:
    if not REPORTS_DIR.exists():
        print("No reports generated yet.")
        return 0
    for f in sorted(REPORTS_DIR.iterdir()):
        print(f)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="loadforge", description="LoadForge - a custom HTTP load-testing CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    run_parser = sub.add_parser("run", help="Run a load test scenario")
    run_parser.add_argument("--mode", choices=list(TEST_MODES), default="smoke",
                             help="Test mode preset (smoke/load/stress/spike/soak)")
    run_parser.add_argument("--scenario", choices=list(SCENARIOS), default="default",
                             help="Request journey virtual users will run")
    run_parser.add_argument("--target", default=None,
                             help="Base URL to test. Defaults to starting the bundled sample API.")
    run_parser.add_argument("--vusers", type=int, default=None, help="Override virtual user count")
    run_parser.add_argument("--spawn-rate", type=float, default=None, help="Override spawn rate (users/sec)")
    run_parser.add_argument("--duration", type=float, default=None, help="Override duration in seconds")
    run_parser.add_argument("--max-error-rate", type=float, default=5.0, help="Max allowed error rate (%%)")
    run_parser.add_argument("--max-avg-latency", type=float, default=500.0, help="Max allowed average latency (ms)")
    run_parser.add_argument("--max-p95", type=float, default=1000.0, help="Max allowed P95 latency (ms)")
    run_parser.add_argument("--min-rps", type=float, default=0.0, help="Minimum required RPS")
    run_parser.set_defaults(func=run_command)

    list_parser = sub.add_parser("list-reports", help="List generated report files")
    list_parser.set_defaults(func=list_reports_command)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
