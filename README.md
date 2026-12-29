# LoadForge

A custom HTTP load-testing framework built entirely on the Python standard
library, plus a tiny bundled demo API to test it against.

## Important: what this project is NOT

- **LoadForge is not Locust.** It does not use Locust's event-loop/gevent
  architecture, its web UI, or its distributed master/worker model. It is a
  small, hand-rolled thread-per-virtual-user load generator built on
  `threading` and `urllib.request`, written to demonstrate the same core
  concepts (virtual users, spawn rate, duration, scenarios, metrics,
  thresholds) without a third-party dependency.
- **The sample target API is not FastAPI.** `app/sample_api.py` is built on
  Python's standard-library `http.server.ThreadingHTTPServer`. It exists only
  to give the load engine something realistic to hit end-to-end in tests and
  demos.
- **Zero required third-party runtime dependencies.** The only optional
  third-party package used is `matplotlib`, and only for rendering PNG charts
  in the HTML report — everything else (JSON/CSV/HTML reports, metrics math,
  the HTTP client, the concurrency engine) is stdlib-only.

This project exists in a sandbox with no PyPI/network access, which is why
the originally planned FastAPI/Locust/HTTPX/Pandas stack was replaced with
stdlib equivalents (`http.server`, custom engine, `urllib`) plus whatever was
already installed locally (`pytest`, `matplotlib`). Pandas was planned for
report post-processing but is not required by any shipped feature, so it was
not used, to avoid an unnecessary dependency.

## Architecture

```
app/sample_api.py       Demo REST API (http.server) used as a load target
engine/requests_client.py  Minimal HTTP client wrapper (urllib) + result model
engine/load_engine.py   Thread-based concurrent load engine (vusers, ramp-up,
                         duration, thread-safe result collection)
config/scenarios.py     Request journeys + smoke/load/stress/spike/soak presets
config/thresholds.py    Configurable pass/fail performance thresholds
metrics/calculator.py   RPS, avg/median/p90/p95/p99, min/max, error rate
reports/charts.py       Matplotlib charts (latency, throughput, errors)
reports/report_generator.py  JSON + CSV + HTML report writers
cli.py                  Command-line entry point
tests/                  Pytest suite (API, engine/concurrency, metrics,
                         thresholds, config, reports)
```

## Test modes

| Mode   | Virtual users | Spawn rate | Duration | Purpose                          |
|--------|---------------|------------|----------|-----------------------------------|
| smoke  | 1             | 1/s        | 2s       | Fast sanity check                |
| load   | 10            | 5/s        | 5s       | Typical expected load             |
| stress | 30            | 15/s       | 6s       | Push past normal capacity         |
| spike  | 50            | 50/s       | 3s       | Sudden burst of concurrent users  |
| soak   | 5             | 5/s        | 15s      | Sustained load over a longer run  |

All defaults are intentionally short/small so the full test suite (including
a real end-to-end run against the sample API) finishes in seconds and never
overwhelms the host machine. Override any of them from the CLI.

## Usage

```bash
# Install dev/test tooling (runtime itself needs nothing extra)
pip install -r requirements.txt

# Run a smoke test against the bundled sample API (starts it automatically)
python cli.py run --mode smoke

# Run a heavier custom scenario against an external target
python cli.py run --mode load --target http://localhost:9000 \
    --scenario read_only --vusers 20 --duration 10 \
    --max-error-rate 2 --max-p95 300

# List generated reports
python cli.py list-reports
```

Reports (HTML, JSON, CSV, and PNG charts if matplotlib is available) are
written to `reports/output/`.

## Metrics

Each run computes: total requests, total failures, error rate %, requests
per second (RPS), average/median/P90/P95/P99 latency, and min/max latency,
both overall and broken down per request label (e.g. `GET /health`).

## Thresholds

`config/thresholds.py` defines a `Thresholds` dataclass
(`max_error_rate_pct`, `max_avg_latency_ms`, `max_p95_latency_ms`,
`min_rps`) and `evaluate_thresholds()` returns a per-check PASS/FAIL plus an
overall `passed` flag. The CLI exposes these as `--max-error-rate`,
`--max-avg-latency`, `--max-p95`, `--min-rps` and exits non-zero on failure
(useful for CI gating). A run that records no requests always fails.

## Testing

```bash
ruff check .
pytest -v
```

The suite covers: the sample API's routes (success, 404/400/401, simulated
errors, slow responses), the load engine's concurrency and thread-safety
(a dedicated test hammers the shared result store from 10 threads and
asserts no updates are lost), timeout/connection-failure handling in the
HTTP client, metrics math against hand-computed expected values, threshold
pass/fail logic, scenario/test-mode configuration, and report generation
(JSON/CSV/HTML/chart file creation and content).

## CI

`.github/workflows/ci.yml` installs dependencies, lints with ruff, runs the
full pytest suite, and runs a real `smoke` scenario against the bundled
sample API on every push/PR.

## Known limitations

- This is a single-process, thread-based engine — it is suitable for
  moderate concurrency (tens of virtual users) on a single machine, not
  distributed, multi-machine load generation the way Locust supports.
- The demo API's `/api/error` endpoint is randomised (~20% failure rate) to
  give the error-rate/threshold machinery something real to react to; it is
  not meant to model any particular production failure mode.
- Pandas was part of the originally planned stack but was not used — no
  shipped feature required a DataFrame, and avoiding the dependency keeps
  the project runnable in network-restricted environments.
