"""AWS Lambda entry point behind API Gateway (proxy integration).
POST /analyze        -> run analysis, save to DynamoDB if RESULTS_TABLE is set
GET  /result/{id}    -> fetch a saved result
"""
import json
import os
from peakmeter.analyze import analyze

HEADERS = {"Content-Type": "application/json", "Access-Control-Allow-Origin": "*",
           "Access-Control-Allow-Headers": "Content-Type"}


def _resp(code, body):
    return {"statusCode": code, "headers": HEADERS, "body": json.dumps(body)}


def _table():
    import boto3
    return boto3.resource("dynamodb").Table(os.environ["RESULTS_TABLE"])


def lambda_handler(event, context):
    method = event.get("httpMethod") or event.get("requestContext", {}).get("http", {}).get("method")
    if method == "OPTIONS":
        return _resp(200, {})
    try:
        if method == "POST":
            result = analyze(json.loads(event.get("body") or "{}"))
            if os.getenv("RESULTS_TABLE"):
                _table().put_item(Item={"id": result["id"], "payload": json.dumps(result)})
            return _resp(200, result)
        if method == "GET":
            rid = (event.get("pathParameters") or {}).get("id")
            item = _table().get_item(Key={"id": rid}).get("Item") if rid else None
            return _resp(200, json.loads(item["payload"])) if item else _resp(404, {"error": "not found"})
        return _resp(405, {"error": "method not allowed"})
    except (ValueError, KeyError) as e:
        return _resp(400, {"error": str(e)})
