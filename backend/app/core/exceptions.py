"""
Centralized Exception Handling and Custom Exception Classes for StudyOrbit AI.
"""

from datetime import datetime, timezone
from typing import Any, Dict, Optional
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger("studyorbit.exceptions")


class AppException(Exception):
    """
    Base domain exception for StudyOrbit AI.
    """
    def __init__(
        self,
        message: str,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        code: str = "INTERNAL_SERVER_ERROR",
        details: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.details = details or {}
        self.headers = headers or {}


class DatabaseConnectionError(AppException):
    """Raised when database connection fails or times out."""
    def __init__(self, message: str = "Database connection error", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="DATABASE_CONNECTION_ERROR",
            details=details,
        )


class EntityNotFoundError(AppException):
    """Raised when a requested resource is not found."""
    def __init__(self, entity_name: str, entity_id: Any):
        super().__init__(
            message=f"{entity_name} with identifier '{entity_id}' was not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            code="ENTITY_NOT_FOUND",
            details={"entity": entity_name, "id": str(entity_id)},
        )


class ConfigurationError(AppException):
    """Raised when system or provider configuration is invalid or missing."""
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="CONFIGURATION_ERROR",
            details=details,
        )


def _build_error_payload(
    message: str,
    code: str,
    status_code: int,
    path: str,
    details: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    return {
        "success": False,
        "error": {
            "code": code,
            "message": message,
            "status_code": status_code,
            "path": path,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "details": details or {},
        }
    }


def register_exception_handlers(app: FastAPI) -> None:
    """
    Registers centralized exception handlers onto the FastAPI application.
    """

    @app.exception_handler(AppException)
    async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
        logger.warning(
            f"AppException handled: {exc.code} - {exc.message} on path {request.url.path}"
        )
        return JSONResponse(
            status_code=exc.status_code,
            headers=exc.headers or None,
            content=_build_error_payload(
                message=exc.message,
                code=exc.code,
                status_code=exc.status_code,
                path=request.url.path,
                details=exc.details,
            ),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        safe_errors = [
            {
                "loc": err.get("loc"),
                "msg": err.get("msg"),
                "type": err.get("type"),
            }
            for err in exc.errors()
        ]
        logger.info(f"Validation error on {request.url.path}: {len(safe_errors)} field issue(s)")
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=_build_error_payload(
                message="Request validation failed. Verify input payloads.",
                code="VALIDATION_ERROR",
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                path=request.url.path,
                details={"errors": safe_errors},
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        cfg = get_settings()
        is_prod = cfg.ENVIRONMENT == "production" and not cfg.DEBUG
        safe_msg = (
            "An internal server error occurred."
            if (is_prod and exc.status_code >= 500)
            else str(exc.detail)
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=_build_error_payload(
                message=safe_msg,
                code="HTTP_EXCEPTION",
                status_code=exc.status_code,
                path=request.url.path,
            ),
        )

    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception(f"Unhandled internal server error on {request.url.path}: {exc}")
        headers: Dict[str, str] = {}
        origin = request.headers.get("origin")
        allowed = get_settings().BACKEND_CORS_ORIGINS
        if origin and (allowed == ["*"] or origin in allowed):
            headers["Access-Control-Allow-Origin"] = origin
            headers["Access-Control-Allow-Credentials"] = "true"
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            headers=headers,
            content=_build_error_payload(
                message="An unexpected internal server error occurred.",
                code="INTERNAL_APPLICATION_ERROR",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                path=request.url.path,
            ),
        )
