"""Placeholder handlers for the rebuild's phase 2: api, web and worker Lambdas plus the ECS media task."""

import json
import os
import ssl
import sys

import boto3

RDS_CA_BUNDLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rds-global-bundle.pem")

WEB_PAGE = """<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Vivekium</title></head>
<body><p>Vivekium is being rebuilt. Back soon.</p></body>
</html>
"""


def log(message, context=None, **fields):
    entry = {"message": message, **fields}
    request_id = getattr(context, "aws_request_id", None)
    if request_id:
        entry["request_id"] = request_id
    print(json.dumps(entry), flush=True)


def _json(status, body):
    return {"statusCode": status, "headers": {"content-type": "application/json"}, "body": json.dumps(body)}


def _method_and_path(event):
    http = event.get("requestContext", {}).get("http", {})
    return http.get("method", ""), event.get("rawPath", "")


def _database_awake():
    secret = boto3.client("secretsmanager").get_secret_value(SecretId=os.environ["DB_SECRET_ARN"])
    creds = json.loads(secret["SecretString"])
    import pg8000.native  # imported here so the shallow health path never loads the driver

    conn = pg8000.native.Connection(
        user=creds["username"],
        password=creds["password"],
        host=os.environ["DB_ENDPOINT"],
        port=5432,
        database=os.environ["DB_NAME"],
        ssl_context=ssl.create_default_context(cafile=RDS_CA_BUNDLE),
        timeout=10,
    )
    try:
        conn.run("SELECT 1")
    finally:
        conn.close()


def api(event, context):
    method, path = _method_and_path(event)
    log("api request", context, method=method, path=path)
    if method == "GET" and path == "/api/health":
        return _json(200, {"status": "ok", "image_digest": os.environ["IMAGE_DIGEST"]})
    if method == "GET" and path == "/api/health/deep":
        try:
            _database_awake()
        except Exception as exc:  # degradation is reported as 503 and logged by type only, never the secret
            log("deep health failed", context, error_type=type(exc).__name__)
            return _json(503, {"status": "degraded", "database": "unavailable"})
        return _json(200, {"status": "ok", "database": "awake"})
    return _json(404, {"status": "not_found"})


def web(event, context):
    method, path = _method_and_path(event)
    log("web request", context, method=method, path=path)
    if method != "GET":
        return {"statusCode": 405, "headers": {"allow": "GET", "content-type": "text/plain"}, "body": "Method Not Allowed"}
    return {
        "statusCode": 200,
        "headers": {"content-type": "text/html; charset=utf-8", "cache-control": "public, max-age=300"},
        "body": WEB_PAGE,
    }


def worker(event, context):
    for record in event.get("Records", []):
        queue = record.get("eventSourceARN", "").rsplit(":", 1)[-1]
        log("message received", context, message_id=record.get("messageId"), queue=queue)
    return {"batchItemFailures": []}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    log("media task ran", task=argv[0] if argv else None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
