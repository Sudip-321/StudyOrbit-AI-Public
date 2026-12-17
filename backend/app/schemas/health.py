"""
Health and System Status Schemas for StudyOrbit AI.
"""

from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field


class HealthCheckResponse(BaseModel):
    """
    Standard lightweight health check response schema.
    """
    status: str = Field(..., description="Overall health status: 'healthy' or 'degraded'")
    service: str = Field(default="studyorbit-api", description="Service identifier")
    version: str = Field(..., description="Application version")
    environment: str = Field(..., description="Deployment environment: development, staging, production")
    uptime_seconds: float = Field(..., description="Application uptime in seconds")
    timestamp: datetime = Field(..., description="UTC timestamp of the health check")


class DatabaseHealthResponse(BaseModel):
    """
    Detailed database connectivity health check schema.
    """
    status: str = Field(..., description="Database connection state: 'connected' or 'unreachable'")
    database: str = Field(default="postgresql", description="Database engine type")
    host: str = Field(..., description="Target database host")
    port: int = Field(..., description="Target database port")
    database_name: str = Field(..., description="Target database name")
    latency_ms: Optional[float] = Field(None, description="Ping query execution latency in milliseconds")
    error: Optional[str] = Field(None, description="Error detail if connection failed")
    timestamp: datetime = Field(..., description="UTC timestamp of the health check")


class SystemStatusResponse(BaseModel):
    """
    Comprehensive aggregated system status response schema.
    """
    status: str
    service: str
    version: str
    environment: str
    uptime_seconds: float
    timestamp: datetime
    database: DatabaseHealthResponse
    ai_provider: Dict[str, Any]
