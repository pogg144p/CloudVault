from fastapi import APIRouter
from app.api.v1.endpoints import admin, auth, cloud, dashboard, files, folders, security, shares, system, trash, users

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(users.router, prefix="/users", tags=["Users"])
api_router.include_router(admin.router, prefix="/admin", tags=["Admin"])
api_router.include_router(dashboard.router, prefix="/dashboard", tags=["Dashboard"])
api_router.include_router(folders.router, prefix="/folders", tags=["Folders"])
api_router.include_router(files.router, prefix="/files", tags=["Files"])
api_router.include_router(shares.router, prefix="/shares", tags=["Shares"])
api_router.include_router(trash.router, prefix="/trash", tags=["Recycle Bin"])
api_router.include_router(system.router, prefix="/system", tags=["System & DevOps Telemetry"])
api_router.include_router(security.router, prefix="/security", tags=["Cloud Networking & Security"])
api_router.include_router(cloud.router, prefix="/cloud", tags=["AWS Cloud Control Plane"])
