#!/usr/bin/env python3
"""Standard-library-only local HTTP server for PeakMeter.

Exposes GET /health, POST /analyze, and OPTIONS (CORS preflight) on
127.0.0.1:8000 by calling backend/peakmeter/handler.py's lambda_handler with
a synthetic API Gateway HTTP API (v2) event, returning the handler's status,
headers, and body unchanged.

Local safety guarantees:
- Forces PEAKMETER_MOCK=0 (real deterministic tariff engine).
- Removes RESULTS_TABLE so DynamoDB persistence is a no-op.

Usage (from the repo root):
  python scripts/local_server.py
  python scripts/local_server.py --port 8000
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlsplit

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def configure_local_env() -> None:
    """Force real local engine mode with no DynamoDB persistence."""
    os.environ["PEAKMETER_MOCK"] = "0"
    os.environ.pop("RESULTS_TABLE", None)


def build_apigw_event(
    method: str,
    raw_path: str,
    raw_query: str,
    headers: dict[str, str],
    body: str,
) -> dict[str, Any]:
    """Build a synthetic API Gateway HTTP API (v2) event dict."""
    return {
        "version": "2.0",
        "routeKey": f"{method} {raw_path}",
        "rawPath": raw_path,
        "rawQueryString": raw_query,
        "headers": {k.lower(): v for k, v in headers.items()},
        "requestContext": {
            "http": {
                "method": method,
                "path": raw_path,
                "protocol": "HTTP/1.1",
            }
        },
        "body": body,
        "isBase64Encoded": False,
    }


def _make_request_handler():
    configure_local_env()
    from peakmeter import handler

    allowed_routes = {
        ("GET", "/health"),
        ("POST", "/analyze"),
    }

    class PeakMeterLocalHandler(BaseHTTPRequestHandler):
        def _send_lambda_response(self, resp: dict[str, Any]) -> None:
            status = int(resp.get("statusCode", 500))
            headers = dict(resp.get("headers") or {})
            body_str = resp.get("body") or ""
            body_bytes = body_str.encode("utf-8")

            self.send_response(status)
            for key, value in headers.items():
                if key.lower() == "content-length":
                    continue
                self.send_header(key, str(value))
            self.send_header("Content-Length", str(len(body_bytes)))
            self.end_headers()
            if body_bytes and status != 204:
                self.wfile.write(body_bytes)

        def _dispatch(self, method: str) -> None:
            parts = urlsplit(self.path)
            raw_path = parts.path.rstrip("/") or "/"

            if method != "OPTIONS" and (method, raw_path) not in allowed_routes:
                cors_origin = os.getenv("CORS_ALLOW_ORIGIN", "*")
                self._send_lambda_response(
                    {
                        "statusCode": 404,
                        "headers": {
                            "Content-Type": "application/json",
                            "Access-Control-Allow-Origin": cors_origin,
                            "Access-Control-Allow-Headers": "Content-Type,Authorization",
                            "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
                            "Vary": "Origin",
                        },
                        "body": json.dumps(
                            {
                                "error": {
                                    "code": "NOT_FOUND",
                                    "message": "Route not found",
                                    "field": None,
                                }
                            }
                        ),
                    }
                )
                return

            content_length = int(self.headers.get("Content-Length") or "0")
            body = self.rfile.read(content_length).decode("utf-8") if content_length > 0 else ""

            configure_local_env()
            event = build_apigw_event(
                method=method,
                raw_path=raw_path,
                raw_query=parts.query,
                headers=dict(self.headers.items()),
                body=body,
            )
            resp = handler.lambda_handler(event, None)
            self._send_lambda_response(resp)

        def do_OPTIONS(self) -> None:  # noqa: N802
            self._dispatch("OPTIONS")

        def do_GET(self) -> None:  # noqa: N802
            self._dispatch("GET")

        def do_POST(self) -> None:  # noqa: N802
            self._dispatch("POST")

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            sys.stderr.write(f"[local_server] {self.address_string()} - {format % args}\n")

    return PeakMeterLocalHandler


def create_server(host: str = "127.0.0.1", port: int = 8000) -> ThreadingHTTPServer:
    """Create a ThreadingHTTPServer bound to host:port."""
    configure_local_env()
    return ThreadingHTTPServer((host, port), _make_request_handler())


def main() -> int:
    parser = argparse.ArgumentParser(description="Run PeakMeter locally without AWS.")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Bind port (default: 8000)")
    args = parser.parse_args()

    server = create_server(host=args.host, port=args.port)
    actual_host, actual_port = server.server_address[:2]
    print(f"PeakMeter local server listening on http://{actual_host}:{actual_port}")
    print("Routes: GET /health, POST /analyze, OPTIONS (CORS)")
    print("Mode: PEAKMETER_MOCK=0, RESULTS_TABLE unset (no DynamoDB)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping local server.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
