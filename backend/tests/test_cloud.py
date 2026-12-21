import io
import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio


async def _register_user(client: AsyncClient, email: str) -> str:
    res = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Cloud Tester", "password": "Password123!"},
    )
    return res.json()["access_token"]


async def test_cloud_overview_and_s3_object_inspect_local_standby(client: AsyncClient):
    token = await _register_user(client, "cloud.ops@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    ov = await client.get("/api/v1/cloud/overview", headers=headers)
    assert ov.status_code == 200
    body = ov.json()
    assert body["mode"] == "local_standby"
    assert "s3" in body and "cloudwatch" in body and "sns" in body and "cloudfront" in body

    # Upload a file and inspect its cloud metadata
    up = await client.post(
        "/api/v1/files/upload",
        files={"file": ("arch.pdf", io.BytesIO(b"%PDF-1.4 sample"), "application/pdf")},
        headers=headers,
    )
    assert up.status_code == 201
    file_id = up.json()["id"]

    insp = await client.get(f"/api/v1/cloud/s3/object/{file_id}", headers=headers)
    assert insp.status_code == 200
    insp_data = insp.json()
    assert insp_data["file_id"] == file_id
    assert insp_data["storage_class"] == "LOCAL_DISK"


async def test_presigned_upload_and_download_contract(client: AsyncClient):
    token = await _register_user(client, "presign.user@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    req = await client.post(
        "/api/v1/files/presigned-upload",
        json={
            "filename": "photo.png",
            "content_type": "image/png",
            "size_bytes": 128,
            "auto_sort": True,
        },
        headers=headers,
    )
    assert req.status_code == 200
    data = req.json()
    assert "upload_url" in data
    assert "storage_key" in data
    assert data["direct_cloud"] is False
