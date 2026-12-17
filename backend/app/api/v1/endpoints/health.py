"""
Health Check and Diagnostic Endpoints for StudyOrbit AI.
"""

from fastapi import APIRouter, Response, status
from app.schemas.health import (
    HealthCheckResponse,
    DatabaseHealthResponse,
    SystemStatusResponse,
)
from app.services.health_service import HealthService

router = APIRouter(prefix="/health", tags=["Health & Diagnostics"])


@router.get(
    "",
    response_model=HealthCheckResponse,
    summary="Service Liveness and Health Check",
    description="Returns general API liveness, version, and uptime status.",
    status_code=status.HTTP_200_OK,
)
def get_service_health() -> HealthCheckResponse:
    """
    Standard health check endpoint.
    """
    return HealthService.get_health_check()


@router.get(
    "/db",
    response_model=DatabaseHealthResponse,
    summary="Database Connectivity Health Check",
    description="Performs an active database ping to verify PostgreSQL availability and latency.",
)
def get_database_health(response: Response) -> DatabaseHealthResponse:
    """
    Database health check endpoint. Returns 200 if connected, 503 if unreachable.
    """
    db_health = HealthService.get_database_health()
    if db_health.status != "connected":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    else:
        response.status_code = status.HTTP_200_OK
    return db_health


@router.get(
    "/system",
    response_model=SystemStatusResponse,
    summary="Comprehensive System Health Check",
    description="Aggregated status of API, database connectivity, and configured AI models.",
)
def get_system_status(response: Response) -> SystemStatusResponse:
    """
    Full aggregated diagnostic endpoint for frontend dashboards and monitoring.
    """
    full_status = HealthService.get_full_status()
    if full_status.status == "degraded":
        response.status_code = status.HTTP_200_OK  # Return 200 with degraded state for frontend inspection
    return full_status
