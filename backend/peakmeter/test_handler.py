import base64
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from peakmeter import db, handler


def _body(resp):
    return json.loads(resp["body"])


# 1. Health route & CORS header from env var
with patch.dict(os.environ, {"CORS_ALLOW_ORIGIN": "https://peakmeter.example"}):
    r_health = handler.lambda_handler({"rawPath": "/health", "requestContext": {"http": {"method": "GET"}}}, None)
assert r_health["statusCode"] == 200
assert _body(r_health) == {"status": "ok", "service": "PeakMeter API"}
assert r_health["headers"]["Access-Control-Allow-Origin"] == "https://peakmeter.example"

# 2. Invalid JSON -> 400 INVALID_JSON
r_bad_json = handler.lambda_handler({"httpMethod": "POST", "path": "/analyze", "body": "{not-json"}, None)
assert r_bad_json["statusCode"] == 400
assert _body(r_bad_json) == {
    "error": {"code": "INVALID_JSON", "message": "Request body must contain valid JSON", "field": "body"}
}

# 3. Validation error -> 400 structured ValidationError
r_val = handler.lambda_handler({
    "httpMethod": "POST",
    "path": "/analyze",
    "body": json.dumps({
        "utility": "bses_brpl",
        "sanctioned_load_kw": -2,
        "manual": {"units_so_far": 100, "days_elapsed": 10, "billing_days": 30},
    }),
}, None)
assert r_val["statusCode"] == 400
assert _body(r_val)["error"]["code"] == "OUT_OF_RANGE"
assert _body(r_val)["error"]["field"] == "sanctioned_load_kw"

# 4. Unknown utility -> 400 UNKNOWN_UTILITY
r_unk = handler.lambda_handler({
    "httpMethod": "POST",
    "path": "/analyze",
    "body": json.dumps({
        "utility": "nonexistent_discom",
        "manual": {"units_so_far": 100, "days_elapsed": 10, "billing_days": 30},
    }),
}, None)
assert r_unk["statusCode"] == 400
assert _body(r_unk)["error"]["code"] == "UNKNOWN_UTILITY"
assert _body(r_unk)["error"]["field"] == "utility"

# 5. Successful analysis (including base64 encoded body)
valid_payload = {
    "utility": "bses_brpl",
    "sanctioned_load_kw": 3,
    "subsidy_opted_in": True,
    "billing_date": "2026-12-18",
    "manual": {"units_so_far": 246, "days_elapsed": 18, "billing_days": 30},
    "appliances": [{"name": "heater", "watts": 2000, "hours_per_day": 3}],
}
b64_body = base64.b64encode(json.dumps(valid_payload).encode("utf-8")).decode("ascii")
r_ok = handler.lambda_handler({
    "httpMethod": "POST",
    "path": "/analyze",
    "isBase64Encoded": True,
    "body": b64_body,
}, None)
assert r_ok["statusCode"] == 200
ok_body = _body(r_ok)
assert ok_body["projected_units"] == 410
assert ok_body["projected_bill"] == 2423.3

# 6. Mock mode (PEAKMETER_MOCK=1) returns saved example with mock: true and X-PeakMeter-Mock: 1
with patch.dict(os.environ, {"PEAKMETER_MOCK": "1"}):
    r_mock = handler.lambda_handler({
        "httpMethod": "POST",
        "path": "/analyze",
        "body": json.dumps({"utility": "bses_brpl", "manual": {"units_so_far": 1, "days_elapsed": 1, "billing_days": 30}}),
    }, None)
assert r_mock["statusCode"] == 200
assert r_mock["headers"].get("X-PeakMeter-Mock") == "1"
mock_body = _body(r_mock)
assert mock_body["mock"] is True
assert mock_body["projected_units"] == 410

# 6b. Dummy utility "sample" is refused unless PEAKMETER_ALLOW_SAMPLE=1
with patch.dict(os.environ, {}, clear=False):
    os.environ.pop("PEAKMETER_ALLOW_SAMPLE", None)
    r_sample = handler.lambda_handler({
        "httpMethod": "POST",
        "path": "/analyze",
        "body": json.dumps({"utility": "sample", "manual": {"units_so_far": 100, "days_elapsed": 10, "billing_days": 30}}),
    }, None)
assert r_sample["statusCode"] == 400
assert _body(r_sample)["error"]["code"] == "UNKNOWN_UTILITY"

# 7. Simulated DynamoDB save failure still returns 200
with patch.object(handler, "save_result", side_effect=RuntimeError("ddb unavailable")):
    r_ddb_fail = handler.lambda_handler({
        "httpMethod": "POST",
        "path": "/analyze",
        "body": json.dumps(valid_payload),
    }, None)
assert r_ddb_fail["statusCode"] == 200
assert _body(r_ddb_fail)["projected_bill"] == 2423.3

# 8. Generic TypeError/KeyError -> 400 INVALID_INPUT without leaking internal text
with patch.object(handler, "analyze", side_effect=KeyError("secret_internal_key")):
    r_key = handler.lambda_handler({
        "httpMethod": "POST",
        "path": "/analyze",
        "body": json.dumps(valid_payload),
    }, None)
assert r_key["statusCode"] == 400
assert _body(r_key) == {"error": {"code": "INVALID_INPUT", "message": "Invalid request input", "field": None}}

# 9. Unexpected exception -> 500 INTERNAL_ERROR without leaking internal text
with patch.object(handler, "analyze", side_effect=RuntimeError("boom")):
    r_500 = handler.lambda_handler({
        "httpMethod": "POST",
        "path": "/analyze",
        "body": json.dumps(valid_payload),
    }, None)
assert r_500["statusCode"] == 500
assert _body(r_500) == {"error": {"code": "INTERNAL_ERROR", "message": "Internal server error", "field": None}}

# 10. db.save_result sets expires_at TTL as integer epoch seconds (~7 days)
saved_items = []
class _FakeTable:
    def put_item(self, Item):
        saved_items.append(Item)

with patch.object(db, "_table", return_value=_FakeTable()):
    now = int(time.time())
    assert db.save_result({"id": "abc123", "projected_bill": 100.0}) is True
    assert len(saved_items) == 1
    expires = saved_items[0]["expires_at"]
    assert isinstance(expires, int) and not isinstance(expires, bool)
    assert now + 6 * 24 * 60 * 60 <= expires <= now + 8 * 24 * 60 * 60

# 11. Packaged backend isolation test: copy ONLY backend/ to temp dir (no docs/ next to it)
repo_root = pathlib.Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory() as tmp:
    pkg_backend = pathlib.Path(tmp) / "backend"
    shutil.copytree(repo_root / "backend", pkg_backend)
    assert not (pathlib.Path(tmp) / "docs").exists()
    env = dict(os.environ, PEAKMETER_MOCK="1")
    proc = subprocess.run(
        [
            sys.executable, "-c",
            "import json, sys; sys.path.insert(0, r'" + str(pkg_backend) + "'); "
            "from peakmeter import handler; "
            "r = handler.lambda_handler({'httpMethod': 'POST', 'path': '/analyze', 'body': '{}'}, None); "
            "b = json.loads(r['body']); "
            "assert r['statusCode'] == 200 and b['mock'] is True and r['headers']['X-PeakMeter-Mock'] == '1'",
        ],
        env=env, capture_output=True, text=True, check=True,
    )

# 12. Sync check: backend/peakmeter/mock_examples/ must match docs/examples/
docs_examples = repo_root / "docs" / "examples"
mock_examples = pathlib.Path(__file__).resolve().parent / "mock_examples"
docs_files = sorted(p.name for p in docs_examples.glob("*.json"))
mock_files = sorted(p.name for p in mock_examples.glob("*.json"))
assert docs_files == mock_files, (docs_files, mock_files)
for fname in docs_files:
    assert json.loads((docs_examples / fname).read_text(encoding="utf-8")) == json.loads(
        (mock_examples / fname).read_text(encoding="utf-8")
    ), f"Out of sync: {fname}"

# 13. smoke_test.py --mode real rejects mock responses
sys.path.insert(0, str(repo_root / "scripts"))
import smoke_test
with patch.object(smoke_test, "_request", side_effect=[
    (200, {}, {"status": "ok"}),
    (200, {"x-peakmeter-mock": "1"}, {"mock": True, "projected_units": 410}),
]):
    with patch.object(sys, "argv", ["smoke_test.py", "https://example.test", "--mode", "real"]):
        assert smoke_test.main() == 1

print("all handler tests passed")

