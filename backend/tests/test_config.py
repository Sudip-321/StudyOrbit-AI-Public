"""
Tests for Core Configuration and AI Provider settings.
"""

from app.core.config import Settings, get_settings


def test_default_settings() -> None:
    """Verifies default settings structure and properties."""
    settings = get_settings()
    assert settings.PROJECT_NAME.startswith("StudyOrbit AI")
    assert settings.API_V1_STR == "/api/v1"
    assert "postgresql" in settings.sqlalchemy_database_uri
    assert settings.AI_PROVIDER in ("gemini", "openai")


def test_cors_origins_parsing() -> None:
    """Verifies that CORS origins can parse list or string formats."""
    s1 = Settings(BACKEND_CORS_ORIGINS=["http://localhost:3000"])
    assert "http://localhost:3000" in s1.BACKEND_CORS_ORIGINS

    s2 = Settings(BACKEND_CORS_ORIGINS="http://localhost:3000,http://example.com")
    assert "http://example.com" in s2.BACKEND_CORS_ORIGINS
