#!/usr/bin/env python3
"""Standard-library-only smoke test for the local PeakMeter server (no DynamoDB).

Checks GET /health, OPTIONS CORS preflight, the golden demo scenario (410 units,
Rs 2423.30, advice ~20/7 min/day) without any ppac_percent override, the
400-unit cliff boundary (Rs 759.22 - Rs 809.22, cliff_is_estimate true),
malformed JSON (400 INVALID_JSON), and unknown routes (404).

Usage (from the repo root):
  python scripts/smoke_test_local.py
  python scripts/smoke_test_local.py http://127.0.0.1:8000
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from typing import Any

GOLDEN_PAYLOAD_410: dict[str, Any] = {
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

GOLDEN_PAYLOAD_400_CLIFF: dict[str, Any] = {
    **GOLDEN_PAYLOAD_410,
    "manual": {"units_so_far": 240, "days_elapsed": 18, "billing_days": 30},
}


def _request(
    method: str,
    url: str,
    payload: dict[str, Any] | str | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, str], dict[str, Any]]:
    req_headers = dict(headers or {})
    data = None
    if payload is not None:
        raw = payload if isinstance(payload, str) else json.dumps(payload)
        data = raw.encode("utf-8")
        req_headers.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw_body = resp.read().decode("utf-8")
            hdrs = {k.lower(): v for k, v in resp.headers.items()}
            return resp.status, hdrs, json.loads(raw_body) if raw_body else {}
    except urllib.error.HTTPError as err:
        raw_body = err.read().decode("utf-8")
        hdrs = {k.lower(): v for k, v in err.headers.items()}
        return err.code, hdrs, json.loads(raw_body) if raw_body else {}


def _check(name: str, ok: bool, detail: str = "") -> bool:
    status = "PASS" if ok else "FAIL"
    suffix = f" ({detail})" if detail else ""
    print(f"[{status}] {name}{suffix}")
    return ok


def main() -> int:
    parser = argparse.ArgumentParser(description="Smoke test the local PeakMeter server.")
    parser.add_argument("base_url", nargs="?", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    base = args.base_url.rstrip("/")

    all_ok = True

    # 1. GET /health
    code, hdrs, body = _request("GET", f"{base}/health")
    all_ok &= _check(
        "GET /health",
        code == 200
        and body == {"status": "ok", "service": "PeakMeter API"}
        and hdrs.get("access-control-allow-origin") == "*",
        f"status={code}",
    )

    # 2. OPTIONS /analyze CORS preflight
    code, hdrs, _ = _request(
        "OPTIONS",
        f"{base}/analyze",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type",
        },
    )
    all_ok &= _check(
        "OPTIONS /analyze (CORS)",
        code == 204
        and hdrs.get("access-control-allow-origin") == "*"
        and "POST" in hdrs.get("access-control-allow-methods", ""),
        f"status={code}",
    )

    # 3. POST /analyze golden scenario (410 units, no ppac_percent override)
    code, hdrs, body = _request("POST", f"{base}/analyze", GOLDEN_PAYLOAD_410)
    advice_map = {a["appliance"]: a["cut_minutes_per_day"] for a in body.get("advice", [])}
    is_mock = body.get("mock") is True or hdrs.get("x-peakmeter-mock") == "1"
    all_ok &= _check(
        "POST /analyze (golden 410 units, real mode)",
        code == 200
        and not is_mock
        and body.get("projected_units") == 410
        and body.get("projected_bill") == 2423.30
        and advice_map.get("heater") == 20
        and advice_map.get("geyser") == 7,
        f"units={body.get('projected_units')}, bill={body.get('projected_bill')}, advice={advice_map}",
    )

    # 4. POST /analyze 400-unit cliff boundary (Rs 759.22 - Rs 809.22, estimate true)
    code, _, edge = _request("POST", f"{base}/analyze", GOLDEN_PAYLOAD_400_CLIFF)
    all_ok &= _check(
        "POST /analyze (400-unit cliff edge)",
        code == 200
        and edge.get("projected_units") == 400
        and edge.get("cliff_penalty_min") == 759.22
        and edge.get("cliff_penalty_max") == 809.22
        and edge.get("cliff_is_estimate") is True,
        f"min={edge.get('cliff_penalty_min')}, max={edge.get('cliff_penalty_max')}, est={edge.get('cliff_is_estimate')}",
    )

    # 5. Malformed JSON -> 400 INVALID_JSON
    code, _, err = _request("POST", f"{base}/analyze", "{not valid json")
    all_ok &= _check(
        "POST /analyze (malformed JSON)",
        code == 400 and err.get("error", {}).get("code") == "INVALID_JSON",
        f"status={code}, code={err.get('error', {}).get('code')}",
    )

    # 6. Unknown route -> 404
    code, _, _ = _request("GET", f"{base}/unknown")
    all_ok &= _check("GET /unknown", code == 404, f"status={code}")

    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
