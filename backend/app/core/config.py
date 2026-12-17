"""
Core Configuration Module for StudyOrbit AI.
Handles strongly-typed environment variables, database URLs, and AI provider configurations.
"""

from functools import lru_cache
from pathlib import Path
from typing import Any, List, Optional, Union
from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
ROOT_DIR = BACKEND_DIR.parent
ENV_FILES = (
    str(ROOT_DIR / ".env"),
    str(BACKEND_DIR / ".env"),
)


class Settings(BaseSettings):
    """
    Application Settings loaded from environment variables or .env file.
    """
    model_config = SettingsConfigDict(
        env_file=ENV_FILES,
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )

    # General Project Info
    PROJECT_NAME: str = "StudyOrbit AI – Multi-Agent AI Study Planner"
    VERSION: str = "0.1.0"
    DESCRIPTION: str = (
        "Production-oriented, scalable AI-powered academic planning platform "
        "orchestrated with LangGraph and FastAPI."
    )
    ENVIRONMENT: str = "development"
    DEBUG: bool = False  # Enable explicitly (DEBUG=True) in local .env for development debugging
    LOG_LEVEL: str = "INFO"

    # Server Bindings
    BACKEND_HOST: str = "127.0.0.1"
    BACKEND_PORT: int = 8000
    API_V1_STR: str = "/api/v1"

    # Security & Tokens
    SECRET_KEY: str = "dev_secret_key_change_me_in_production_studyorbit_ai_2026_super_secure_32_bytes_min"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15  # Short-lived access token
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7     # Secure refresh token lifetime
    PASSWORD_RESET_TOKEN_EXPIRE_MINUTES: int = 15  # Secure reset window
    RATE_LIMIT_ENABLED: bool = True
    SECURITY_HEADERS_ENABLED: bool = True

    # Configurable Email Dispatcher & Verification Settings
    EMAIL_PROVIDER: str = "console"  # 'console', 'smtp', or 'sendgrid'
    SMTP_HOST: Optional[str] = None
    SMTP_PORT: int = 587
    SMTP_USER: Optional[str] = None
    SMTP_USERNAME: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    SMTP_STARTTLS: bool = True
    SMTP_SSL: bool = False
    SMTP_TIMEOUT_SECONDS: int = 10
    EMAILS_FROM_EMAIL: str = "noreply@studyorbit.ai"
    EMAILS_FROM_NAME: str = "StudyOrbit AI Support"
    FRONTEND_URL: str = "http://localhost:5173"
    EMAIL_VERIFICATION_REQUIRED: bool = False  # Temporarily disabled for local development in Phase 3.6
    ALLOW_UNVERIFIED_REGISTRATION_IN_PRODUCTION: bool = False  # Production security gate
    PASSWORD_RESET_ENABLED: bool = False  # Disabled until working SMTP is confirmed
    EMAIL_VERIFICATION_EXPIRY_HOURS: int = 24
    EMAIL_RESEND_COOLDOWN_SECONDS: int = 60

    @model_validator(mode="after")
    def validate_production_security(self) -> "Settings":
        """
        Enforces strict production security: public registration in production
        mandates email verification unless an explicit override is configured.
        """
        if self.ENVIRONMENT == "production":
            if (
                not self.SECRET_KEY
                or len(self.SECRET_KEY) < 32
                or self.SECRET_KEY.startswith("dev_secret_key_change_me")
            ):
                raise ValueError(
                    "CRITICAL SECURITY CONFIGURATION ERROR: Production deployment requires a unique SECRET_KEY "
                    "of at least 32 characters (never use the default development key)."
                )
            if not self.EMAIL_VERIFICATION_REQUIRED and not self.ALLOW_UNVERIFIED_REGISTRATION_IN_PRODUCTION:
                raise ValueError(
                    "CRITICAL SECURITY CONFIGURATION ERROR: Public student registration in production requires "
                    "email verification (EMAIL_VERIFICATION_REQUIRED=True). To explicitly bypass this for private "
                    "or staging deployments, you must explicitly set ALLOW_UNVERIFIED_REGISTRATION_IN_PRODUCTION=True."
                )
        return self

    @property
    def effective_smtp_username(self) -> Optional[str]:
        """Returns SMTP_USERNAME if set, otherwise falls back to SMTP_USER."""
        return self.SMTP_USERNAME or self.SMTP_USER

    @property
    def effective_from_email(self) -> str:
        """Returns the sender address, aligning with SMTP username for Gmail to prevent sender rejection."""
        if self.EMAIL_PROVIDER == "smtp" and "gmail.com" in (self.SMTP_HOST or "").lower():
            if self.effective_smtp_username and ("noreply" in self.EMAILS_FROM_EMAIL or not self.EMAILS_FROM_EMAIL):
                return self.effective_smtp_username
        return self.EMAILS_FROM_EMAIL or "noreply@studyorbit.ai"

    # CORS Allowed Origins
    BACKEND_CORS_ORIGINS: Union[List[str], str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    @field_validator("BACKEND_CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",") if i.strip()]
        elif isinstance(v, (list, str)):
            return v  # Handled by pydantic's default JSON parser
        raise ValueError(v)

    # PostgreSQL Database Configuration
    POSTGRES_SERVER: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "postgres"
    POSTGRES_DB: str = "studyorbit_db"
    DATABASE_URL: Optional[str] = None

    # Connection Pooling
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_TIMEOUT: int = 30
    DB_POOL_RECYCLE: int = 1800

    @property
    def sqlalchemy_database_uri(self) -> str:
        """
        Constructs the SQLAlchemy connection URI.
        Defaults to psycopg v3 driver: postgresql+psycopg://user:pass@host:port/db
        """
        if self.DATABASE_URL:
            # Normalize standard postgresql:// to postgresql+psycopg:// if needed
            uri = self.DATABASE_URL
            if uri.startswith("postgresql://") and not uri.startswith("postgresql+"):
                return uri.replace("postgresql://", "postgresql+psycopg://", 1)
            return uri
        return (
            f"postgresql+psycopg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_SERVER}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    # AI Provider Configuration
    # Supported: 'gemini' or 'openai'
    AI_PROVIDER: str = "gemini"

    # Google Gemini Settings
    GEMINI_API_KEY: Optional[str] = None
    GEMINI_MODEL: str = "gemini-3.1-flash-lite-preview"
    GEMINI_EMBEDDING_MODEL: str = "gemini-embedding-001"
    RAG_CHUNK_TOKENS: int = 750
    RAG_CHUNK_OVERLAP_TOKENS: int = 110

    # OpenAI Settings
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_MODEL: str = "gpt-4o-mini"


@lru_cache()
def get_settings() -> Settings:
    """
    Cached settings factory to prevent re-reading environment variables on each call.
    """
    return Settings()
