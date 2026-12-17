"""
Health and System Status Service for StudyOrbit AI.
"""

import time
from datetime import datetime, timezone
from app.core.config import get_settings
from app.db.session import check_db_connection
from app.schemas.health import (
    HealthCheckResponse,
    DatabaseHealthResponse,
    SystemStatusResponse,
)

settings = get_settings()

# Module-level startup timestamp to measure application uptime
START_TIME = time.time()


class HealthService:
    """
    Orchestrates application and database health inspections.
    """

    @staticmethod
    def get_uptime_seconds() -> float:
        return round(time.time() - START_TIME, 2)

    @classmethod
    def get_health_check(cls) -> HealthCheckResponse:
        """
        Returns general service liveness and health metadata.
        """
        return HealthCheckResponse(
            status="healthy",
            service="studyorbit-api",
            version=settings.VERSION,
            environment=settings.ENVIRONMENT,
            uptime_seconds=cls.get_uptime_seconds(),
            timestamp=datetime.now(timezone.utc),
        )

    @classmethod
    def get_database_health(cls) -> DatabaseHealthResponse:
        """
        Executes a live query to verify PostgreSQL connectivity and latency.
        Does not raise uncaught errors if the database is offline; gracefully reports unreachable.
        """
        is_connected, latency_ms, error = check_db_connection()

        return DatabaseHealthResponse(
            status="connected" if is_connected else "unreachable",
            database="postgresql",
            host=settings.POSTGRES_SERVER,
            port=settings.POSTGRES_PORT,
            database_name=settings.POSTGRES_DB,
            latency_ms=latency_ms if is_connected else None,
            error=error,
            timestamp=datetime.now(timezone.utc),
        )

    @classmethod
    def get_full_status(cls) -> SystemStatusResponse:
        """
        Aggregates application liveness, database status, and AI provider configuration.
        """
        db_health = cls.get_database_health()
        overall_status = "healthy" if db_health.status == "connected" else "degraded"

        ai_config = {
            "configured_provider": settings.AI_PROVIDER,
            "gemini_model": settings.GEMINI_MODEL,
            "gemini_key_configured": bool(settings.GEMINI_API_KEY),
            "openai_model": settings.OPENAI_MODEL,
            "openai_key_configured": bool(settings.OPENAI_API_KEY),
        }

        return SystemStatusResponse(
            status=overall_status,
            service="studyorbit-api",
            version=settings.VERSION,
            environment=settings.ENVIRONMENT,
            uptime_seconds=cls.get_uptime_seconds(),
            timestamp=datetime.now(timezone.utc),
            database=db_health,
            ai_provider=ai_config,
        )
