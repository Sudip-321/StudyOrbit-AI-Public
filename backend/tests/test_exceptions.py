"""
Tests for Centralized Exception Handling in StudyOrbit AI.
"""

from fastapi.testclient import TestClient


def test_404_not_found_handling(client: TestClient) -> None:
    """Verifies that non-existent routes return formatted JSON error response."""
    response = client.get("/api/v1/non-existent-endpoint-12345")
    assert response.status_code == 404
    data = response.json()
    assert data["success"] is False
    assert "error" in data
    assert data["error"]["code"] == "HTTP_EXCEPTION"
    assert data["error"]["status_code"] == 404
    assert data["error"]["path"] == "/api/v1/non-existent-endpoint-12345"
