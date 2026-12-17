"""
Tests for Health and Diagnostic Endpoints in StudyOrbit AI.
"""

from fastapi.testclient import TestClient


def test_root_endpoint(client: TestClient) -> None:
    """Verifies that the root welcome endpoint is online."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "StudyOrbit AI" in data["project"]
    assert data["status"] == "online"
    assert "/docs" in data["docs"]


def test_service_health_endpoint(client: TestClient) -> None:
    """Verifies that GET /api/v1/health returns healthy liveness status."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "studyorbit-api"
    assert "version" in data
    assert "uptime_seconds" in data
    assert data["uptime_seconds"] >= 0


def test_database_health_endpoint(client: TestClient) -> None:
    """
    Verifies that GET /api/v1/health/db returns the expected contract.
    Returns 200 if PostgreSQL is active, or 503 if unreachable (graceful degradation).
    """
    response = client.get("/api/v1/health/db")
    assert response.status_code in (200, 503)
    data = response.json()
    assert data["database"] == "postgresql"
    assert data["status"] in ("connected", "unreachable")
    assert "host" in data
    assert "port" in data
    assert "database_name" in data


def test_system_status_endpoint(client: TestClient) -> None:
    """Verifies that GET /api/v1/health/system returns aggregated diagnostics."""
    response = client.get("/api/v1/health/system")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] in ("healthy", "degraded")
    assert "database" in data
    assert "ai_provider" in data
    assert data["ai_provider"]["configured_provider"] in ("gemini", "openai")
