from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.database import init_db
from app.core.metrics import PrometheusMiddleware, metrics_endpoint_handler
from app.core.security_firewall import firewall

tags_metadata = [
    {
        "name": "Authentication",
        "description": "🔐 User registration, secure Argon2id password verification, JWT token issuance and refresh.",
    },
    {
        "name": "Dashboard",
        "description": "📊 Real-time storage capacity, quota calculation, category breakdowns, and recent file telemetry.",
    },
    {
        "name": "Folders",
        "description": "📁 Hierarchical folder management with materialized paths (`/Design/Logos/`), breadcrumb trails, and cascade deletion.",
    },
    {
        "name": "Files",
        "description": "📄 Streaming multipart uploads, SHA-256 integrity checksum calculation, storage quota validation, and file downloads.",
    },
    {
        "name": "Shares",
        "description": "🔗 Public & private sharing links, permission control (`view` vs `download`), password protection, and token expiration handling.",
    },
    {
        "name": "Recycle Bin",
        "description": "🗑️ Soft delete recovery, file restoration, and permanent storage purge.",
    },
    {
        "name": "Users",
        "description": "👤 User profile settings and storage quota monitoring.",
    },
    {
        "name": "System",
        "description": "⚙️ System health checks and operational status.",
    },
]

API_DESCRIPTION = """
### ☁️ CloudVault API — Secure Cloud Storage & File Collaboration Platform

Welcome to the **CloudVault Interactive Backend Guide**. This API powers the entire CloudVault ecosystem — providing enterprise-grade authentication, storage abstraction (Local Disk & AWS S3), streaming uploads, and file collaboration.

---

### 🚀 Quick Testing Walkthrough (3 Steps)

1. **Step 1: Authenticate**
   - Open **`Authentication`** below $\\to$ select `POST /api/v1/auth/register` (or `POST /api/v1/auth/login`).
   - Click **Execute** and copy the returned `access_token`.

2. **Step 2: Authorize in Swagger**
   - Click the green **Authorize 🔓** button at the top right of this page.
   - Paste the token and click **Authorize**. All protected endpoints are now unlocked!

3. **Step 3: Try Operations**
   - **`GET /api/v1/dashboard/summary`**: View your storage usage & folders.
   - **`POST /api/v1/files/upload`**: Upload a real file directly through Swagger!
   - **`POST /api/v1/shares/`**: Generate an encrypted public share link with optional expiration & password.

---

### 🛡️ Security & Architecture Standards
- **Password Security:** Argon2id memory-hard hashing algorithm.
- **Session Tokens:** Cryptographically signed HMAC-SHA256 JWTs (Access + Refresh tokens).
- **Storage Engine:** Modular Storage Driver Pattern (swappable between Local disk and AWS S3).
- **Data Integrity:** Real-time SHA-256 checksum calculated on streaming file uploads.
"""


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan event handler: runs database table initialization on startup."""
    await init_db()
    yield


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description=API_DESCRIPTION,
    openapi_tags=tags_metadata,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url=f"{settings.API_V1_STR}/docs",
    redoc_url=f"{settings.API_V1_STR}/redoc",
    lifespan=lifespan,
)

# CORS middleware
cors_origins = [orig.strip() for orig in settings.BACKEND_CORS_ORIGINS if orig.strip()]
if settings.FRONTEND_URL and settings.FRONTEND_URL.strip() not in cors_origins:
    cors_origins.append(settings.FRONTEND_URL.strip())

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_origin_regex=r"https://.*\.cloudfront\.net",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Prometheus Telemetry Middleware
app.add_middleware(PrometheusMiddleware)


@app.middleware("http")
async def security_firewall_middleware(request: Request, call_next):
    """Cloud Networking & Security Firewall: Inspects client IP against WAF & DDoS rate limiter."""
    path = request.url.path
    # Bypass health check, metrics scrape, and swagger docs from WAF blocks
    if path in ("/health", "/metrics", "/", "/favicon.ico") or path.startswith("/api/v1/docs") or path.startswith("/api/v1/openapi.json"):
        return await call_next(request)

    # Extract real client IP
    forwarded = request.headers.get("x-forwarded-for")
    client_ip = forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "127.0.0.1")
    geo_country = request.headers.get("cf-ipcountry") or request.headers.get("x-geo-country") or "IN"

    is_allowed, block_reason = firewall.evaluate_request(client_ip, geo_country)
    if not is_allowed:
        status_code = status.HTTP_429_TOO_MANY_REQUESTS if "Rate limit" in (block_reason or "") else status.HTTP_403_FORBIDDEN
        return JSONResponse(
            status_code=status_code,
            content={
                "detail": block_reason or "Access Denied by Security Policy",
                "status_code": status_code,
                "client_ip": client_ip,
                "firewall_action": "BLOCKED",
            },
        )

    return await call_next(request)


@app.exception_handler(HTTPException)
async def custom_http_exception_handler(request: Request, exc: HTTPException):
    """Centralized HTTP exception handler ensuring structured error JSON."""
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail, "status_code": exc.status_code},
    )


@app.exception_handler(Exception)
async def global_unhandled_exception_handler(request: Request, exc: Exception):
    """Fallback error handler catching unexpected server errors."""
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "detail": "An internal server error occurred. Our engineering team has been notified.",
            "status_code": 500,
        },
    )


# Mount API routers
app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/health", tags=["System"])
async def health_check():
    """Health check endpoint to verify backend status and storage provider."""
    return {
        "status": "healthy",
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
        "storage_backend": settings.STORAGE_BACKEND,
    }


@app.get("/metrics", tags=["System"])
async def metrics():
    """Prometheus telemetry scrape endpoint."""
    return metrics_endpoint_handler()


@app.get("/", tags=["System"])
async def root():
    """Root navigation directory for CloudVault Backend API."""
    return {
        "project": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
        "status": "online",
        "storage_driver": settings.STORAGE_BACKEND,
        "documentation": {
            "interactive_swagger": f"{settings.API_V1_STR}/docs",
            "technical_spec_redoc": f"{settings.API_V1_STR}/redoc",
            "openapi_json": f"{settings.API_V1_STR}/openapi.json",
        },
        "endpoints_summary": {
            "auth": f"{settings.API_V1_STR}/auth",
            "dashboard": f"{settings.API_V1_STR}/dashboard",
            "folders": f"{settings.API_V1_STR}/folders",
            "files": f"{settings.API_V1_STR}/files",
            "shares": f"{settings.API_V1_STR}/shares",
            "users": f"{settings.API_V1_STR}/users",
        },
    }
