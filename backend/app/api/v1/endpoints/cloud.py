from typing import Any
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api import deps
from app.core.database import get_db
from app.models.user import User
from app.services.aws_cloud_service import AWSCloudService
from app.services.file_service import FileService

router = APIRouter()


class StorageTransitionRequest(BaseModel):
    storage_class: str = Field(..., pattern="^(STANDARD|STANDARD_IA|GLACIER_IR)$")


class SnsSubscribeRequest(BaseModel):
    email: EmailStr


@router.get("/overview")
async def get_cloud_overview(
    current_user: User = Depends(deps.get_current_user),
) -> Any:
    """Return live AWS infrastructure status: S3 versioning/lifecycle, CloudWatch telemetry, SNS, CloudFront, and Lambda."""
    return await AWSCloudService.get_overview()


@router.get("/s3/object/{file_id}")
async def inspect_s3_object(
    file_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user),
) -> Any:
    """Inspect real S3 object metadata, storage class, SSE-S3 encryption, tags, and S3 object versions."""
    file = await FileService.get_file(db, current_user.id, file_id)
    try:
        data = await AWSCloudService.inspect_s3_object(file.storage_key)
        data["file_id"] = file.id
        data["file_name"] = file.name
        return data
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Unable to inspect S3 object: {exc}",
        )


@router.post("/s3/transition/{file_id}")
async def transition_s3_storage_class(
    file_id: str,
    req: StorageTransitionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user),
) -> Any:
    """FinOps Cloud Tiering: transition an S3 object between STANDARD, STANDARD_IA, and GLACIER_IR."""
    file = await FileService.get_file(db, current_user.id, file_id)
    try:
        return await AWSCloudService.transition_storage_class(file.storage_key, req.storage_class)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"S3 storage transition failed: {exc}",
        )


@router.post("/lambda/audit/{file_id}")
async def invoke_lambda_object_audit(
    file_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user),
) -> Any:
    """Invoke the CloudVault AWS Lambda serverless processor to audit encryption, SHA-256, and tags."""
    file = await FileService.get_file(db, current_user.id, file_id)
    try:
        return await AWSCloudService.invoke_lambda_audit(file.storage_key)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Lambda invocation failed: {exc}",
        )


@router.post("/sns/subscribe")
async def subscribe_sns_alerts(
    req: SnsSubscribeRequest,
    current_user: User = Depends(deps.get_current_active_superuser),
) -> Any:
    """Admin only: Subscribe an email address to Amazon SNS security & CloudWatch alarm notifications."""
    try:
        return await AWSCloudService.subscribe_sns(req.email)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"SNS subscription failed: {exc}",
        )


@router.post("/sns/test-alert")
async def publish_sns_test_alert(
    current_user: User = Depends(deps.get_current_active_superuser),
) -> Any:
    """Admin only: Publish a live test alert to Amazon SNS and record a custom CloudWatch metric."""
    try:
        return await AWSCloudService.publish_test_alert(current_user.email)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"SNS publish failed: {exc}",
        )


@router.post("/cloudfront/invalidate")
async def invalidate_cloudfront_cache(
    current_user: User = Depends(deps.get_current_active_superuser),
) -> Any:
    """Admin only: Invalidate AWS CloudFront CDN edge cache across all global POPs."""
    try:
        return await AWSCloudService.invalidate_cloudfront()
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"CloudFront invalidation failed: {exc}",
        )
