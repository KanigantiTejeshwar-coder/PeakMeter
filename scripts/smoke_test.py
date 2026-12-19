"""Standard-library-only smoke test for a deployed PeakMeter API.

Usage:
    python scripts/smoke_test.py https://<api-id>.execute-api.<region>.amazonaws.com
"""
from __future__ import annotations
import argparse
import json
import sys
import urllib.error
import urllib.request


def _request(method: str, url: str, payload: dict | None = None) -> tuple[int, dict, dict]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode("utf-8")
            hdrs = {k.lower(): v for k, v in resp.headers.items()}
            return resp.status, hdrs, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8")
        hdrs = {k.lower(): v for k, v in err.headers.items()}
        return err.code, hdrs, json.loads(raw) if raw else {}


def _check(name: str, ok: bool, detail: str = "") -> bool:
    status = "PASS" if ok else "FAIL"
    suffix = f" ({detail})" if detail else ""
    print(f"[{status}] {name}{suffix}")
    return ok


def main() -> int:
    parser = argparse.ArgumentParser(description="Smoke test a deployed PeakMeter API.")
    parser.add_argument("base_url", help="Deployed API base URL (without trailing slash)")
    parser.add_argument(
        "--mode",
        choices=("auto", "real", "mock"),
        default="auto",
        help="Expected API mode; 'real' fails if a mock response is returned",
    )
    args = parser.parse_args()
    base = args.base_url.rstrip("/")

    all_ok = True

    # 1. GET /health
    code, _, body = _request("GET", f"{base}/health")
    all_ok &= _check("GET /health", code == 200 and body.get("status") == "ok", f"status={code}")

    # 2. POST /analyze (Golden Demo Scenario)
    demo_req = {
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
    code, hdrs, body = _request("POST", f"{base}/analyze", demo_req)
    is_mock = body.get("mock") is True or hdrs.get("x-peakmeter-mock") == "1"

    if args.mode == "real" and is_mock:
        _check("POST /analyze (real mode guard)", False, "received mock response in real mode")
        return 1
    if args.mode == "mock" and not is_mock:
        _check("POST /analyze (mock mode guard)", False, "expected mock response, got live response")
        return 1

    if is_mock:
        all_ok &= _check(
            "POST /analyze (mock mode)",
            code == 200 and body.get("mock") is True and hdrs.get("x-peakmeter-mock") == "1",
            f"status={code}, mock={body.get('mock')}, header={hdrs.get('x-peakmeter-mock')}",
        )
        rid = body.get("id", "mock-id")
        code_get, _, _ = _request("GET", f"{base}/result/{rid}")
        all_ok &= _check("GET /result/{id} (mock mode)", code_get in (200, 404), f"status={code_get}")
    else:
        demo_ok = (
            code == 200
            and body.get("projected_units") == 410
            and body.get("projected_bill") == 2423.30
        )
        all_ok &= _check(
            "POST /analyze (golden demo 410 units)",
            demo_ok,
            f"status={code}, units={body.get('projected_units')}, bill={body.get('projected_bill')}",
        )

        # Verify 400-unit cliff penalty range & estimate flag
        cliff_req = dict(demo_req, manual={"units_so_far": 240, "days_elapsed": 18, "billing_days": 30})
        c_code, _, c_body = _request("POST", f"{base}/analyze", cliff_req)
        cliff_ok = (
            c_code == 200
            and c_body.get("cliff_penalty_min") == 759.22
            and c_body.get("cliff_penalty_max") == 809.22
            and c_body.get("cliff_is_estimate") is True
        )
        all_ok &= _check(
            "POST /analyze (400-unit cliff range)",
            cliff_ok,
            f"min={c_body.get('cliff_penalty_min')}, max={c_body.get('cliff_penalty_max')}, est={c_body.get('cliff_is_estimate')}",
        )

        rid = body.get("id")
        code_get, _, body_get = _request("GET", f"{base}/result/{rid}")
        all_ok &= _check(
            "GET /result/{id}",
            code_get == 200 and body_get.get("id") == rid,
            f"status={code_get}, id={body_get.get('id')}",
        )

    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())

