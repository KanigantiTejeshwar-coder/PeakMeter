"""Tests for scripts/local_server.py (standard library only, no AWS or DynamoDB).

Run from the `backend` folder:
  python peakmeter/test_local_server.py
"""
from __future__ import annotations

import json
import os
import pathlib
import sys
import threading
import urllib.error
import urllib.request

BACKEND_DIR = pathlib.Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import local_server
from peakmeter import handler

GOLDEN_PAYLOAD_410 = {
    "utility": "bses_brpl",
    "sanctioned_load_kw": 3,
    "subsidy_opted_in": True,
    "billing_date": "2026-12-18",
    "manual": {"units_so_far": 246, "days_elapsed": 18, "billing_days": 30},
    "appliances": [
        {"name": "heater", "watts": 2000, "hours_per_day": 3},
        {"name": "geyser", "watts": 1500, "hours_per_day": 1},
    ],
}

GOLDEN_PAYLOAD_400_CLIFF = {
    **GOLDEN_PAYLOAD_410,
    "manual": {"units_so_far": 240, "days_elapsed": 18, "billing_days": 30},
}


def _http(
    base: str,
    path: str,
    method: str = "GET",
    body: str | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, str], str]:
    req_headers = dict(headers or {})
    data = body.encode("utf-8") if body is not None else None
    req = urllib.request.Request(f"{base}{path}", data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return (
                resp.status,
                {k.lower(): v for k, v in resp.headers.items()},
                resp.read().decode("utf-8"),
            )
    except urllib.error.HTTPError as exc:
        return (
            exc.code,
            {k.lower(): v for k, v in exc.headers.items()},
            exc.read().decode("utf-8"),
        )


def _with_server(fn) -> None:
    prev_table = os.environ.get("RESULTS_TABLE")
    prev_mock = os.environ.get("PEAKMETER_MOCK")
    os.environ["RESULTS_TABLE"] = "should-be-removed"
    os.environ["PEAKMETER_MOCK"] = "1"
    server = local_server.create_server("127.0.0.1", 0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        assert "RESULTS_TABLE" not in os.environ
        assert os.environ.get("PEAKMETER_MOCK") == "0"
        fn(f"http://127.0.0.1:{port}")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
        if prev_table is None:
            os.environ.pop("RESULTS_TABLE", None)
        else:
            os.environ["RESULTS_TABLE"] = prev_table
        if prev_mock is None:
            os.environ.pop("PEAKMETER_MOCK", None)
        else:
            os.environ["PEAKMETER_MOCK"] = prev_mock


def test_health_and_cors() -> None:
    def check(base: str) -> None:
        code, headers, body = _http(base, "/health")
        assert code == 200, (code, body)
        assert headers.get("access-control-allow-origin") == "*"
        assert headers.get("content-type") == "application/json"
        assert json.loads(body) == {"status": "ok", "service": "PeakMeter API"}

        opt_code, opt_headers, _ = _http(
            base,
            "/analyze",
            method="OPTIONS",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Content-Type",
            },
        )
        assert opt_code == 204, opt_code
        assert opt_headers.get("access-control-allow-origin") == "*"
        assert "POST" in opt_headers.get("access-control-allow-methods", "")
        assert "Content-Type" in opt_headers.get("access-control-allow-headers", "")

    _with_server(check)


def test_analyze_parity_and_golden_scenario() -> None:
    def check(base: str) -> None:
        raw_body = json.dumps(GOLDEN_PAYLOAD_410)
        code, headers, body = _http(
            base,
            "/analyze",
            method="POST",
            body=raw_body,
            headers={"Content-Type": "application/json"},
        )
        assert code == 200, (code, body)
        assert "x-peakmeter-mock" not in headers
        data = json.loads(body)
        assert data["projected_units"] == 410
        assert data["projected_bill"] == 2423.30
        advice_map = {a["appliance"]: a["cut_minutes_per_day"] for a in data["advice"]}
        assert advice_map["heater"] == 20
        assert advice_map["geyser"] == 7

        # Verify status, headers, and computed fields match lambda_handler unchanged
        direct = handler.lambda_handler(
            local_server.build_apigw_event(
                "POST",
                "/analyze",
                "",
                {"Content-Type": "application/json"},
                raw_body,
            ),
            None,
        )
        assert code == direct["statusCode"]
        for hk, hv in direct["headers"].items():
            assert headers.get(hk.lower()) == hv, (hk, headers.get(hk.lower()), hv)
        direct_data = json.loads(direct["body"])
        assert data["projected_units"] == direct_data["projected_units"]
        assert data["projected_bill"] == direct_data["projected_bill"]
        assert data["breakdown"] == direct_data["breakdown"]
        assert data["advice"] == direct_data["advice"]

        # 400-unit subsidy cliff boundary (no ppac_percent override)
        e_code, _, e_body = _http(
            base,
            "/analyze",
            method="POST",
            body=json.dumps(GOLDEN_PAYLOAD_400_CLIFF),
            headers={"Content-Type": "application/json"},
        )
        assert e_code == 200, (e_code, e_body)
        edge = json.loads(e_body)
        assert edge["projected_units"] == 400
        assert edge["cliff_penalty_min"] == 759.22
        assert edge["cliff_penalty_max"] == 809.22
        assert edge["cliff_is_estimate"] is True

    _with_server(check)


def test_invalid_json_and_unknown_route() -> None:
    def check(base: str) -> None:
        code, headers, body = _http(
            base,
            "/analyze",
            method="POST",
            body="{bad json",
            headers={"Content-Type": "application/json"},
        )
        assert code == 400, (code, body)
        assert headers.get("access-control-allow-origin") == "*"
        err = json.loads(body)
        assert err == {
            "error": {
                "code": "INVALID_JSON",
                "message": "Request body must contain valid JSON",
                "field": "body",
            }
        }

        bad_code, bad_headers, bad_body = _http(base, "/unknown")
        assert bad_code == 404, (bad_code, bad_body)
        assert bad_headers.get("access-control-allow-origin") == "*"

    _with_server(check)


def main() -> int:
    tests = [
        test_health_and_cors,
        test_analyze_parity_and_golden_scenario,
        test_invalid_json_and_unknown_route,
    ]
    for fn in tests:
        fn()
    print(f"all {len(tests)} local server tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
