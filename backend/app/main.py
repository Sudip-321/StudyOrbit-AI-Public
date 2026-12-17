"""
StudyOrbit AI – Main FastAPI Application Entry Point.
Configures CORS, logging, centralized exception handling, and API routing.
"""

import asyncio
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Optional
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.api.v1.api_router import api_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import get_logger, setup_logging

settings = get_settings()
setup_logging()
logger = get_logger("studyorbit.main")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Application lifecycle manager. Executes initialization, periodic smart-notification
    scheduler (disabled during automated testing), and graceful shutdown tasks.
    """
    logger.info(
        f"Starting {settings.PROJECT_NAME} v{settings.VERSION} "
        f"[Env: {settings.ENVIRONMENT}] [AI: {settings.AI_PROVIDER}]"
    )

    scheduler_task: Optional[asyncio.Task] = None
    env_lower = (settings.ENVIRONMENT or "").strip().lower()
    if env_lower not in ("test", "testing"):
        async def _notification_scheduler_loop() -> None:
            from app.db.session import SessionLocal
            from app.services.notification_service import notification_service

            # Initial short delay so startup finishes cleanly before first sync pass
            await asyncio.sleep(10)
            while True:
                db = None
                try:
                    db = SessionLocal()
                    notification_service.sync_all_active_students_notifications(db)
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    logger.warning(f"Periodic notification scheduler error: {exc}")
                finally:
                    if db is not None:
                        db.close()
                await asyncio.sleep(120)

        scheduler_task = asyncio.create_task(_notification_scheduler_loop())

    try:
        yield
    finally:
        if scheduler_task is not None and not scheduler_task.done():
            scheduler_task.cancel()
            try:
                await scheduler_task
            except asyncio.CancelledError:
                pass
        logger.info(f"Shutting down {settings.PROJECT_NAME} gracefully.")


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Applies defensive HTTP security headers without breaking Mermaid, KaTeX, or CORS."""

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        if not settings.SECURITY_HEADERS_ENABLED:
            return response
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy",
            "camera=(), microphone=(self), geolocation=()",
        )
        response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        if settings.ENVIRONMENT == "production":
            response.headers.setdefault(
                "Strict-Transport-Security",
                "max-age=31536000; includeSubDomains",
            )
        return response


def create_application() -> FastAPI:
    """
    Application factory initializing FastAPI with middleware, routes, and error handlers.
    """
    is_prod_strict = settings.ENVIRONMENT == "production" and not settings.DEBUG
    app = FastAPI(
        title=settings.PROJECT_NAME,
        version=settings.VERSION,
        description=settings.DESCRIPTION,
        lifespan=lifespan,
        docs_url=None if is_prod_strict else "/docs",
        redoc_url=None if is_prod_strict else "/redoc",
        openapi_url=None if is_prod_strict else f"{settings.API_V1_STR}/openapi.json",
    )

    app.add_middleware(SecurityHeadersMiddleware)

    # 1. Configure CORS
    cors_origins = (
        settings.BACKEND_CORS_ORIGINS
        if isinstance(settings.BACKEND_CORS_ORIGINS, list)
        else [settings.BACKEND_CORS_ORIGINS]
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 2. Register Centralized Exception Handlers
    register_exception_handlers(app)

    # 3. Include API Routers
    app.include_router(api_router, prefix=settings.API_V1_STR)

    # 4. Root Welcome Endpoint
    @app.get("/", tags=["Root"])
    def root_endpoint() -> JSONResponse:
        return JSONResponse(
            content={
                "project": settings.PROJECT_NAME,
                "version": settings.VERSION,
                "status": "online",
                "docs": "/docs",
                "health": f"{settings.API_V1_STR}/health",
                "database_health": f"{settings.API_V1_STR}/health/db",
            }
        )

    return app


app = create_application()
