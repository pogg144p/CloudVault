"""
CloudVault Serverless S3 Event Processor (AWS Lambda — Always Free Tier)
Triggered automatically by S3 ObjectCreated events AND synchronous audit invocations.
"""
import hashlib
import json
import os
import urllib.parse
import boto3

s3 = boto3.client("s3")
cloudwatch = boto3.client("cloudwatch")
sns = boto3.client("sns")

SNS_TOPIC_ARN = os.environ.get("SNS_ALERT_TOPIC_ARN", "")
SUSPICIOUS_EXTENSIONS = (".exe", ".bat", ".cmd", ".ps1", ".vbs", ".dll", ".scr")


def _audit_object(bucket: str, key: str) -> dict:
    head = s3.head_object(Bucket=bucket, Key=key)
    size_bytes = head.get("ContentLength", 0)
    sse = head.get("ServerSideEncryption") or "NONE"
    storage_class = head.get("StorageClass") or "STANDARD"
    etag = (head.get("ETag") or "").strip('"')
    version_id = head.get("VersionId")

    sha256_hex = None
    # Compute SHA-256 directly inside Lambda for objects up to 25 MB
    if size_bytes <= 25 * 1024 * 1024:
        obj = s3.get_object(Bucket=bucket, Key=key)
        hasher = hashlib.sha256()
        for chunk in iter(lambda: obj["Body"].read(1024 * 1024), b""):
            hasher.update(chunk)
        sha256_hex = hasher.hexdigest()

    lower_key = key.lower()
    is_suspicious = lower_key.endswith(SUSPICIOUS_EXTENSIONS)
    risk_status = "SUSPICIOUS_EXTENSION" if is_suspicious else "CLEAN"

    # Tag the S3 object with serverless audit verification metadata
    try:
        s3.put_object_tagging(
            Bucket=bucket,
            Key=key,
            Tagging={
                "TagSet": [
                    {"Key": "cloudvault-audited", "Value": "true"},
                    {"Key": "cloudvault-risk", "Value": risk_status},
                    {"Key": "cloudvault-sse", "Value": sse},
                ]
            },
        )
    except Exception:
        pass

    # Publish CloudWatch Serverless Telemetry Metric (Free Tier)
    try:
        cloudwatch.put_metric_data(
            Namespace="CloudVault/Serverless",
            MetricData=[
                {
                    "MetricName": "ObjectsAudited",
                    "Value": 1,
                    "Unit": "Count",
                    "Dimensions": [{"Name": "RiskStatus", "Value": risk_status}],
                },
                {
                    "MetricName": "AuditedBytes",
                    "Value": size_bytes,
                    "Unit": "Bytes",
                },
            ],
        )
    except Exception:
        pass

    # Publish Amazon SNS Alert on suspicious object upload
    if is_suspicious and SNS_TOPIC_ARN:
        try:
            sns.publish(
                TopicArn=SNS_TOPIC_ARN,
                Subject="[CloudVault Security Alert] Suspicious Object Uploaded",
                Message=json.dumps(
                    {
                        "bucket": bucket,
                        "key": key,
                        "size_bytes": size_bytes,
                        "risk_status": risk_status,
                        "sse": sse,
                        "sha256": sha256_hex,
                    },
                    indent=2,
                ),
            )
        except Exception:
            pass

    return {
        "bucket": bucket,
        "key": key,
        "size_bytes": size_bytes,
        "encryption": sse,
        "storage_class": storage_class,
        "etag": etag,
        "version_id": version_id,
        "sha256": sha256_hex,
        "risk_status": risk_status,
    }


def handler(event, context):
    results = []

    # Case 1: S3 Event Notification trigger
    if "Records" in event:
        for record in event["Records"]:
            bucket = record["s3"]["bucket"]["name"]
            key = urllib.parse.unquote_plus(record["s3"]["object"]["key"])
            if key.endswith("_thumb.jpg") or key.startswith("__diagnostic"):
                continue
            results.append(_audit_object(bucket, key))
        return {"statusCode": 200, "mode": "s3_event", "audited": results}

    # Case 2: Direct On-Demand Invocation from FastAPI backend
    bucket = event.get("bucket")
    key = event.get("key")
    if bucket and key:
        res = _audit_object(bucket, key)
        return {"statusCode": 200, "mode": "on_demand", "audit": res}

    return {"statusCode": 400, "error": "Missing bucket/key or S3 Records"}
