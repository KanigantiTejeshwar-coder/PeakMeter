"""DynamoDB persistence helpers for PeakMeter analysis results.

RESULTS_TABLE is optional for local calculation-only use. In AWS, the SAM
template provisions the table and Lambda receives its name as an environment variable.
"""
from __future__ import annotations
import json
import os
import time
from typing import Any

DEFAULT_TTL_DAYS = 7


def _table():
    name = os.getenv("RESULTS_TABLE")
    if not name:
        return None
    try:
        import boto3
    except ImportError as exc:  # pragma: no cover - deployment dependency
        raise RuntimeError("boto3 is required when RESULTS_TABLE is configured") from exc
    return boto3.resource("dynamodb").Table(name)


def save_result(result: dict[str, Any]) -> bool:
    table = _table()
    if table is None:
        return False
    ttl_days = int(os.getenv("RESULTS_TTL_DAYS", str(DEFAULT_TTL_DAYS)))
    expires_at = int(time.time()) + ttl_days * 24 * 60 * 60
    table.put_item(
        Item={
            "id": result["id"],
            "payload": json.dumps(result),
            "expires_at": expires_at,
        }
    )
    return True


def get_result(result_id: str) -> dict[str, Any] | None:
    table = _table()
    if table is None:
        return None
    item = table.get_item(Key={"id": result_id}).get("Item")
    if not item:
        return None
    return json.loads(item["payload"])

