"""AWS Lambda / API Gateway handler for PeakMeter.

Routes: POST /analyze, GET /result/{id}, GET /health, OPTIONS (CORS preflight).
Analysis runs locally in deterministic Python modules; results persist to DynamoDB
when RESULTS_TABLE is configured.
"""
from __future__ import annotations
import base64
import json
import logging
import os
from pathlib import Path
from typing import Any
from peakmeter.analyze import analyze
from peakmeter.db import get_result, save_result
from peakmeter.errors import ValidationError

logger = logging.getLogger(__name__)
EXAMPLES_DIR = Path(__file__).resolve().parents[2] / "docs" / "examples"


def _headers(extra: dict[str, str] | None = None) -> dict[str, str]:
    origin = os.getenv("CORS_ALLOW_ORIGIN", "*")
    headers = {
        "Content-Type": "application/json",
        "Access-Control-Allow-Origin": origin,
        "Access-Control-Allow-Headers": "Content-Type,Authorization",
        "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
        "Vary": "Origin",
    }
    if extra:
        headers.update(extra)
    return headers


def _resp(code: int, body: Any, extra_headers: dict[str, str] | None = None) -> dict[str, Any]:
    return {
        "statusCode": code,
        "headers": _headers(extra_headers),
        "body": json.dumps(body, ensure_ascii=False),
    }


def _err(code: int, err_code: str, message: str, field: str | None = None) -> dict[str, Any]:
    return _resp(code, {"error": {"code": err_code, "message": message, "field": field}})


def _method(event: dict) -> str | None:
    return event.get("httpMethod") or event.get("requestContext", {}).get("http", {}).get("method")


def _path(event: dict) -> str:
    return event.get("rawPath") or event.get("path") or ""


def _parse_body(event: dict) -> dict:
    body = event.get("body") or "{}"
    if event.get("isBase64Encoded"):
        body = base64.b64decode(body).decode("utf-8")
    data = json.loads(body)
    if not isinstance(data, dict):
        raise ValidationError("INVALID_TYPE", "Request body must be a JSON object", "body")
    return data


def _mock_response(payload: dict) -> dict[str, Any]:
    if payload.get("what_if") is not None:
        name = "what_if.json"
    elif payload.get("subsidy_opted_in") is False:
        name = "subsidy_not_opted_in.json"
    else:
        name = "just_over_cliff.json"
    path = EXAMPLES_DIR / name
    data = json.loads(path.read_text(encoding="utf-8"))
    data["mock"] = True
    return data


def lambda_handler(event, context):
    method = _method(event)
    if method == "OPTIONS":
        return _resp(204, {})
    try:
        path = _path(event).rstrip("/") or "/"
        if method == "GET" and path.endswith("/health"):
            return _resp(200, {"status": "ok", "service": "PeakMeter API"})
        if method == "POST" and (path.endswith("/analyze") or path == "/"):
            payload = _parse_body(event)
            if os.getenv("PEAKMETER_MOCK") == "1":
                return _resp(200, _mock_response(payload), {"X-PeakMeter-Mock": "1"})
            result = analyze(payload)
            try:
                save_result(result)
            except Exception:
                logger.exception("Failed to save analysis result to DynamoDB")
            return _resp(200, result)
        if method == "GET" and "/result/" in path:
            result_id = (event.get("pathParameters") or {}).get("id")
            if not result_id:
                result_id = path.rsplit("/", 1)[-1]
            result = get_result(result_id)
            return _resp(200, result) if result else _err(404, "NOT_FOUND", "Result not found", "id")
        if method not in ("GET", "POST"):
            return _err(405, "METHOD_NOT_ALLOWED", "Method not allowed")
        return _err(404, "NOT_FOUND", "Route not found")
    except json.JSONDecodeError:
        return _err(400, "INVALID_JSON", "Request body must contain valid JSON", "body")
    except ValidationError as exc:
        return _resp(400, exc.to_dict())
    except (ValueError, KeyError, TypeError):
        return _err(400, "INVALID_INPUT", "Invalid request input")
    except Exception:
        logger.exception("Unhandled error in lambda_handler")
        return _err(500, "INTERNAL_ERROR", "Internal server error")
