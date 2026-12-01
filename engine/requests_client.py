"""
Thin HTTP client wrapper around ``urllib.request``.

LoadForge intentionally avoids third-party HTTP clients (httpx, requests)
so the project has zero third-party runtime dependencies. This module
is the only place that talks to the network.
"""
from __future__ import annotations

import json
import socket
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field


@dataclass
class RequestSpec:
    """Describes a single HTTP call a virtual user should make."""

    method: str
    path: str
    body: dict | None = None
    headers: dict = field(default_factory=dict)
    name: str | None = None  # label used in metrics grouping; defaults to path

    @property
    def label(self) -> str:
        return self.name or f"{self.method} {self.path}"


@dataclass
class RequestResult:
    """Outcome of executing one RequestSpec against a target."""

    label: str
    status_code: int | None
    latency_ms: float
    success: bool
    error: str | None = None
    timestamp: float = 0.0


def execute_request(base_url: str, spec: RequestSpec, timeout: float = 5.0) -> RequestResult:
    """Execute a single HTTP request and time it. Never raises."""
    url = base_url.rstrip("/") + spec.path
    data = None
    headers = dict(spec.headers)
    if spec.body is not None:
        data = json.dumps(spec.body).encode("utf-8")
        headers.setdefault("Content-Type", "application/json")

    req = urllib.request.Request(url, data=data, headers=headers, method=spec.method.upper())
    start = time.perf_counter()
    ts = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            resp.read()
            latency_ms = (time.perf_counter() - start) * 1000.0
            status = resp.status
            # 2xx/3xx counted as success; 4xx/5xx counted as failure (but not an exception).
            return RequestResult(
                label=spec.label,
                status_code=status,
                latency_ms=latency_ms,
                success=200 <= status < 400,
                error=None if status < 400 else f"HTTP {status}",
                timestamp=ts,
            )
    except urllib.error.HTTPError as exc:
        latency_ms = (time.perf_counter() - start) * 1000.0
        return RequestResult(
            label=spec.label,
            status_code=exc.code,
            latency_ms=latency_ms,
            success=False,
            error=f"HTTP {exc.code}",
            timestamp=ts,
        )
    except (urllib.error.URLError, socket.timeout, TimeoutError) as exc:
        latency_ms = (time.perf_counter() - start) * 1000.0
        reason = getattr(exc, "reason", exc)
        kind = "timeout" if isinstance(exc, (socket.timeout, TimeoutError)) else "connection_error"
        return RequestResult(
            label=spec.label,
            status_code=None,
            latency_ms=latency_ms,
            success=False,
            error=f"{kind}: {reason}",
            timestamp=ts,
        )
    except Exception as exc:  # pragma: no cover - defensive catch-all
        latency_ms = (time.perf_counter() - start) * 1000.0
        return RequestResult(
            label=spec.label,
            status_code=None,
            latency_ms=latency_ms,
            success=False,
            error=f"unexpected_error: {exc}",
            timestamp=ts,
        )
