from typing import List, Union
from pydantic import AnyHttpUrl, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "CloudVault"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = "development"

    # Security
    SECRET_KEY: str = "cloudvault-super-secure-dev-secret-key-change-in-prod-xyz123"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30  # 30 minutes — industry standard
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./cloudvault.db"
    ECHO_SQL: bool = False

    # Storage
    STORAGE_BACKEND: str = "local"  # 'local' or 's3'
    LOCAL_STORAGE_DIR: str = "./storage_data"

    # S3 / AWS S3 / MinIO
    S3_ENDPOINT_URL: str = "https://s3.us-east-1.amazonaws.com"
    S3_ACCESS_KEY: str = ""
    S3_SECRET_KEY: str = ""
    S3_BUCKET_NAME: str = "cloudvault-bucket"
    S3_REGION: str = "us-east-1"
    S3_SECURE: bool = True

    # Storage Quota: 100 MB per user (can be raised per AWS S3 budget)
    DEFAULT_STORAGE_QUOTA_BYTES: int = 100 * 1024 * 1024

    # CORS & Public Endpoints — add your AWS CloudFront / custom URL via FRONTEND_URL env var in production
    FRONTEND_URL: str = ""
    CLOUD_BACKEND_URL: str = ""

    # AWS Cloud Services Control Plane (Optional — active when deployed on AWS)
    AWS_CLOUDFRONT_DISTRIBUTION_ID: str = ""
    AWS_SNS_ALERT_TOPIC_ARN: str = ""
    AWS_LAMBDA_FUNCTION_NAME: str = ""
    AWS_EC2_INSTANCE_ID: str = ""
    AWS_RDS_IDENTIFIER: str = ""
    BACKEND_CORS_ORIGINS: Union[List[str], str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    @field_validator("BACKEND_CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[List[str], str]) -> List[str]:
        if isinstance(v, str):
            return [i.strip() for i in v.split(",")]
        return v

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


settings = Settings()
