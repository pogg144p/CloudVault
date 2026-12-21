import asyncio
import json
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import settings


class AWSCloudService:
    """Real AWS SDK (boto3) integration for S3 FinOps tiering, CloudWatch telemetry, SNS alerts, Lambda, and CloudFront."""

    @staticmethod
    def _boto_kwargs() -> Dict[str, Any]:
        kwargs: Dict[str, Any] = {"region_name": settings.S3_REGION or "us-east-1"}
        if settings.S3_ACCESS_KEY and settings.S3_SECRET_KEY:
            kwargs["aws_access_key_id"] = settings.S3_ACCESS_KEY
            kwargs["aws_secret_access_key"] = settings.S3_SECRET_KEY
        return kwargs

    @staticmethod
    def is_aws_s3_enabled() -> bool:
        return settings.STORAGE_BACKEND.lower() == "s3" and "amazonaws.com" in (
            settings.S3_ENDPOINT_URL or "amazonaws.com"
        )

    @classmethod
    def _sync_get_overview(cls) -> Dict[str, Any]:
        region = settings.S3_REGION or "us-east-1"
        bucket = settings.S3_BUCKET_NAME
        cf_id = settings.AWS_CLOUDFRONT_DISTRIBUTION_ID
        sns_arn = settings.AWS_SNS_ALERT_TOPIC_ARN
        lambda_name = settings.AWS_LAMBDA_FUNCTION_NAME
        ec2_id = settings.AWS_EC2_INSTANCE_ID
        rds_id = settings.AWS_RDS_IDENTIFIER

        s3_info: Dict[str, Any] = {
            "bucket": bucket,
            "region": region,
            "driver": settings.STORAGE_BACKEND,
            "encryption": "AES-256 (SSE-S3)",
            "versioning": "Unknown",
            "lifecycle_enabled": False,
            "connected": False,
        }
        cloudwatch_metrics: Dict[str, Any] = {
            "available": False,
            "ec2_cpu_pct": None,
            "rds_connections": None,
            "rds_free_storage_gb": None,
            "lambda_invocations_24h": None,
            "s3_bucket_bytes": None,
            "s3_object_count": None,
            "alarms": [],
        }
        sns_info: Dict[str, Any] = {
            "configured": bool(sns_arn),
            "topic_arn": sns_arn or None,
            "subscriptions": [],
        }
        cloudfront_info: Dict[str, Any] = {
            "configured": bool(cf_id),
            "distribution_id": cf_id or None,
            "domain_name": None,
            "status": "standby",
        }

        if not cls.is_aws_s3_enabled():
            return {
                "mode": "local_standby",
                "aws_region": region,
                "s3": s3_info,
                "cloudwatch": cloudwatch_metrics,
                "sns": sns_info,
                "cloudfront": cloudfront_info,
                "lambda_function": lambda_name or None,
            }

        kwargs = cls._boto_kwargs()

        # 1. Inspect S3 Bucket Versioning, Encryption & Lifecycle
        try:
            s3 = boto3.client("s3", **kwargs)
            ver = s3.get_bucket_versioning(Bucket=bucket)
            s3_info["versioning"] = ver.get("Status", "Suspended")
            try:
                lc = s3.get_bucket_lifecycle_configuration(Bucket=bucket)
                s3_info["lifecycle_enabled"] = len(lc.get("Rules", [])) > 0
            except ClientError:
                s3_info["lifecycle_enabled"] = False
            s3_info["connected"] = True
        except Exception as exc:
            s3_info["error"] = str(exc)[:120]

        # 2. Query AWS CloudWatch Metrics & Alarms (Always Free Tier)
        try:
            cw = boto3.client("cloudwatch", **kwargs)
            now = datetime.now(timezone.utc)

            def _latest_stat(ns: str, metric: str, dims: List[Dict[str, str]], stat: str = "Average", period: int = 300, hours: int = 1) -> Optional[float]:
                res = cw.get_metric_statistics(
                    Namespace=ns,
                    MetricName=metric,
                    Dimensions=dims,
                    StartTime=now - timedelta(hours=hours),
                    EndTime=now,
                    Period=period,
                    Statistics=[stat],
                )
                pts = sorted(res.get("Datapoints", []), key=lambda x: x["Timestamp"])
                if not pts:
                    return None
                return round(float(pts[-1][stat]), 2)

            if ec2_id:
                cloudwatch_metrics["ec2_cpu_pct"] = _latest_stat(
                    "AWS/EC2", "CPUUtilization", [{"Name": "InstanceId", "Value": ec2_id}]
                )
            if rds_id:
                cloudwatch_metrics["rds_connections"] = _latest_stat(
                    "AWS/RDS", "DatabaseConnections", [{"Name": "DBInstanceIdentifier", "Value": rds_id}]
                )
                free_bytes = _latest_stat(
                    "AWS/RDS", "FreeStorageSpace", [{"Name": "DBInstanceIdentifier", "Value": rds_id}]
                )
                if free_bytes is not None:
                    cloudwatch_metrics["rds_free_storage_gb"] = round(free_bytes / (1024**3), 2)
            if lambda_name:
                cloudwatch_metrics["lambda_invocations_24h"] = _latest_stat(
                    "AWS/Lambda",
                    "Invocations",
                    [{"Name": "FunctionName", "Value": lambda_name}],
                    stat="Sum",
                    period=86400,
                    hours=24,
                )

            cloudwatch_metrics["s3_bucket_bytes"] = _latest_stat(
                "AWS/S3",
                "BucketSizeBytes",
                [{"Name": "BucketName", "Value": bucket}, {"Name": "StorageType", "Value": "StandardStorage"}],
                period=86400,
                hours=48,
            )
            cloudwatch_metrics["s3_object_count"] = _latest_stat(
                "AWS/S3",
                "NumberOfObjects",
                [{"Name": "BucketName", "Value": bucket}, {"Name": "StorageType", "Value": "AllStorageTypes"}],
                period=86400,
                hours=48,
            )

            alarms_res = cw.describe_alarms(AlarmNamePrefix="cloudvault-", MaxRecords=10)
            cloudwatch_metrics["alarms"] = [
                {
                    "name": a["AlarmName"],
                    "state": a["StateValue"],
                    "metric": a.get("MetricName"),
                    "reason": (a.get("StateReason") or "")[:140],
                }
                for a in alarms_res.get("MetricAlarms", [])
            ]
            cloudwatch_metrics["available"] = True
        except Exception as exc:
            cloudwatch_metrics["error"] = str(exc)[:120]

        # 3. Query Amazon SNS Subscriptions
        if sns_arn:
            try:
                sns = boto3.client("sns", **kwargs)
                subs = sns.list_subscriptions_by_topic(TopicArn=sns_arn)
                sns_info["subscriptions"] = [
                    {
                        "protocol": s.get("Protocol"),
                        "endpoint": s.get("Endpoint"),
                        "confirmed": s.get("SubscriptionArn") != "PendingConfirmation",
                    }
                    for s in subs.get("Subscriptions", [])
                ]
            except Exception as exc:
                sns_info["error"] = str(exc)[:120]

        # 4. Query CloudFront Distribution Status
        if cf_id:
            try:
                cf = boto3.client("cloudfront", **kwargs)
                dist = cf.get_distribution(Id=cf_id)["Distribution"]
                cloudfront_info["domain_name"] = dist.get("DomainName")
                cloudfront_info["status"] = dist.get("Status", "Deployed")
            except Exception as exc:
                cloudfront_info["error"] = str(exc)[:120]

        return {
            "mode": "aws_live",
            "aws_region": region,
            "s3": s3_info,
            "cloudwatch": cloudwatch_metrics,
            "sns": sns_info,
            "cloudfront": cloudfront_info,
            "lambda_function": lambda_name or None,
        }

    @classmethod
    async def get_overview(cls) -> Dict[str, Any]:
        return await asyncio.to_thread(cls._sync_get_overview)

    @classmethod
    def _sync_inspect_s3_object(cls, storage_key: str) -> Dict[str, Any]:
        if not cls.is_aws_s3_enabled():
            return {
                "mode": "local_standby",
                "storage_key": storage_key,
                "storage_class": "LOCAL_DISK",
                "encryption": "Local POSIX",
                "etag": None,
                "version_id": None,
                "tags": {},
                "versions": [],
            }

        s3 = boto3.client("s3", **cls._boto_kwargs())
        bucket = settings.S3_BUCKET_NAME
        head = s3.head_object(Bucket=bucket, Key=storage_key)

        tags: Dict[str, str] = {}
        try:
            tag_res = s3.get_object_tagging(Bucket=bucket, Key=storage_key)
            tags = {t["Key"]: t["Value"] for t in tag_res.get("TagSet", [])}
        except Exception:
            pass

        versions: List[Dict[str, Any]] = []
        try:
            ver_res = s3.list_object_versions(Bucket=bucket, Prefix=storage_key, MaxKeys=10)
            for v in ver_res.get("Versions", []):
                if v.get("Key") == storage_key:
                    versions.append(
                        {
                            "version_id": v.get("VersionId"),
                            "is_latest": v.get("IsLatest", False),
                            "size_bytes": v.get("Size", 0),
                            "storage_class": v.get("StorageClass", "STANDARD"),
                            "last_modified": v["LastModified"].isoformat() if v.get("LastModified") else None,
                        }
                    )
        except Exception:
            pass

        return {
            "mode": "aws_live",
            "storage_key": storage_key,
            "storage_class": head.get("StorageClass") or "STANDARD",
            "encryption": head.get("ServerSideEncryption") or "AES256",
            "etag": (head.get("ETag") or "").strip('"'),
            "version_id": head.get("VersionId"),
            "last_modified": head["LastModified"].isoformat() if head.get("LastModified") else None,
            "tags": tags,
            "versions": versions,
        }

    @classmethod
    async def inspect_s3_object(cls, storage_key: str) -> Dict[str, Any]:
        return await asyncio.to_thread(cls._sync_inspect_s3_object, storage_key)

    @classmethod
    def _sync_transition_storage_class(cls, storage_key: str, target_class: str) -> Dict[str, Any]:
        if not cls.is_aws_s3_enabled():
            raise ValueError("S3 Storage Class transition requires AWS S3 storage backend.")

        s3 = boto3.client("s3", **cls._boto_kwargs())
        bucket = settings.S3_BUCKET_NAME
        res = s3.copy_object(
            Bucket=bucket,
            Key=storage_key,
            CopySource={"Bucket": bucket, "Key": storage_key},
            StorageClass=target_class,
            MetadataDirective="COPY",
        )
        return {
            "storage_key": storage_key,
            "new_storage_class": target_class,
            "version_id": res.get("VersionId"),
            "status": "TRANSITIONED",
        }

    @classmethod
    async def transition_storage_class(cls, storage_key: str, target_class: str) -> Dict[str, Any]:
        return await asyncio.to_thread(cls._sync_transition_storage_class, storage_key, target_class)

    @classmethod
    def _sync_invoke_lambda_audit(cls, storage_key: str) -> Dict[str, Any]:
        fn = settings.AWS_LAMBDA_FUNCTION_NAME
        if not fn:
            raise ValueError("AWS Lambda processor is not configured in this environment.")

        client = boto3.client("lambda", **cls._boto_kwargs())
        payload = json.dumps({"bucket": settings.S3_BUCKET_NAME, "key": storage_key})
        res = client.invoke(
            FunctionName=fn,
            InvocationType="RequestResponse",
            Payload=payload.encode("utf-8"),
        )
        body = json.loads(res["Payload"].read().decode("utf-8"))
        return body

    @classmethod
    async def invoke_lambda_audit(cls, storage_key: str) -> Dict[str, Any]:
        return await asyncio.to_thread(cls._sync_invoke_lambda_audit, storage_key)

    @classmethod
    def _sync_subscribe_sns(cls, email: str) -> Dict[str, Any]:
        if not settings.AWS_SNS_ALERT_TOPIC_ARN:
            raise ValueError("AWS SNS alert topic ARN is not configured.")
        sns = boto3.client("sns", **cls._boto_kwargs())
        res = sns.subscribe(
            TopicArn=settings.AWS_SNS_ALERT_TOPIC_ARN,
            Protocol="email",
            Endpoint=email.strip(),
            ReturnSubscriptionArn=True,
        )
        return {
            "topic_arn": settings.AWS_SNS_ALERT_TOPIC_ARN,
            "email": email.strip(),
            "subscription_arn": res.get("SubscriptionArn"),
            "message": "Confirmation email sent via Amazon SNS. Check your inbox to confirm.",
        }

    @classmethod
    async def subscribe_sns(cls, email: str) -> Dict[str, Any]:
        return await asyncio.to_thread(cls._sync_subscribe_sns, email)

    @classmethod
    def _sync_publish_test_alert(cls, triggered_by: str) -> Dict[str, Any]:
        if not settings.AWS_SNS_ALERT_TOPIC_ARN:
            raise ValueError("AWS SNS alert topic ARN is not configured.")
        kwargs = cls._boto_kwargs()
        sns = boto3.client("sns", **kwargs)
        msg_id = sns.publish(
            TopicArn=settings.AWS_SNS_ALERT_TOPIC_ARN,
            Subject="[CloudVault Ops] Test Security & Infrastructure Alert",
            Message=(
                f"CloudVault AWS SNS integration test triggered by {triggered_by} "
                f"at {datetime.now(timezone.utc).isoformat()}."
            ),
        ).get("MessageId")

        # Also push a custom CloudWatch metric datapoint
        try:
            cw = boto3.client("cloudwatch", **kwargs)
            cw.put_metric_data(
                Namespace="CloudVault/Operations",
                MetricData=[
                    {
                        "MetricName": "ManualSecurityAlertTests",
                        "Value": 1,
                        "Unit": "Count",
                    }
                ],
            )
        except Exception:
            pass

        return {"message_id": msg_id, "status": "PUBLISHED"}

    @classmethod
    async def publish_test_alert(cls, triggered_by: str) -> Dict[str, Any]:
        return await asyncio.to_thread(cls._sync_publish_test_alert, triggered_by)

    @classmethod
    def _sync_invalidate_cloudfront(cls) -> Dict[str, Any]:
        dist_id = settings.AWS_CLOUDFRONT_DISTRIBUTION_ID
        if not dist_id:
            raise ValueError("AWS CloudFront Distribution ID is not configured.")
        cf = boto3.client("cloudfront", **cls._boto_kwargs())
        caller_ref = f"cloudvault-ui-{int(datetime.now(timezone.utc).timestamp())}"
        res = cf.create_invalidation(
            DistributionId=dist_id,
            InvalidationBatch={
                "Paths": {"Quantity": 1, "Items": ["/*"]},
                "CallerReference": caller_ref,
            },
        )["Invalidation"]
        return {
            "invalidation_id": res["Id"],
            "status": res["Status"],
            "distribution_id": dist_id,
        }

    @classmethod
    async def invalidate_cloudfront(cls) -> Dict[str, Any]:
        return await asyncio.to_thread(cls._sync_invalidate_cloudfront)
