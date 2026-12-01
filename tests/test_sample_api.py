from __future__ import annotations

import json
import urllib.request

from engine.requests_client import RequestSpec, execute_request


def _get(base_url, path):
    with urllib.request.urlopen(base_url + path, timeout=5) as resp:
        return resp.status, json.loads(resp.read())


def test_health_endpoint(api_server):
    status, body = _get(api_server.base_url, "/health")
    assert status == 200
    assert body == {"status": "ok"}


def test_list_items_returns_seed_data(api_server):
    status, body = _get(api_server.base_url, "/api/items")
    assert status == 200
    ids = {item["id"] for item in body["items"]}
    assert {1, 2}.issubset(ids)


def test_get_single_item(api_server):
    status, body = _get(api_server.base_url, "/api/items/1")
    assert status == 200
    assert body["name"] == "widget"


def test_get_missing_item_returns_404(api_server):
    result = execute_request(api_server.base_url, RequestSpec("GET", "/api/items/9999"))
    assert result.status_code == 404
    assert result.success is False


def test_get_invalid_id_returns_400(api_server):
    result = execute_request(api_server.base_url, RequestSpec("GET", "/api/items/not-a-number"))
    assert result.status_code == 400


def test_create_item_success(api_server):
    result = execute_request(api_server.base_url, RequestSpec("POST", "/api/items", body={"name": "new-thing"}))
    assert result.status_code == 201
    assert result.success is True


def test_create_item_missing_name_fails(api_server):
    result = execute_request(api_server.base_url, RequestSpec("POST", "/api/items", body={}))
    assert result.status_code == 400
    assert result.success is False


def test_login_valid_credentials(api_server):
    result = execute_request(
        api_server.base_url, RequestSpec("POST", "/api/login", body={"username": "admin", "password": "secret123"})
    )
    assert result.status_code == 200


def test_login_invalid_credentials(api_server):
    result = execute_request(
        api_server.base_url, RequestSpec("POST", "/api/login", body={"username": "admin", "password": "wrong"})
    )
    assert result.status_code == 401
    assert result.success is False


def test_slow_endpoint_respects_delay(api_server):
    result = execute_request(api_server.base_url, RequestSpec("GET", "/api/slow?ms=50"))
    assert result.status_code == 200
    assert result.latency_ms >= 40  # allow small scheduling slack


def test_unknown_route_returns_404(api_server):
    result = execute_request(api_server.base_url, RequestSpec("GET", "/nope"))
    assert result.status_code == 404


def test_connection_error_is_handled_not_raised():
    # Nothing listening on this port -> connection refused, must not raise.
    result = execute_request("http://127.0.0.1:1", RequestSpec("GET", "/health"), timeout=1)
    assert result.success is False
    assert result.status_code is None
    assert result.error is not None


def test_timeout_is_handled_not_raised(api_server):
    # Ask the slow endpoint to sleep longer than our client timeout.
    result = execute_request(api_server.base_url, RequestSpec("GET", "/api/slow?ms=400"), timeout=0.05)
    assert result.success is False
    assert result.status_code is None
    assert "timeout" in (result.error or "").lower() or "connection_error" in (result.error or "")
