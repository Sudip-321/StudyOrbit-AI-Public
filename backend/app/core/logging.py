"""
Centralized Application Logging Configuration for StudyOrbit AI.
Provides structured, consistent logging across all services and endpoints.
"""

import logging
import sys
from typing import Optional
from app.core.config import get_settings

settings = get_settings()


class CustomFormatter(logging.Formatter):
    """
    Standard log formatter with clear timestamp, level, logger name, and message.
    """
    FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s:%(funcName)s:%(lineno)d - %(message)s"
    DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

    def __init__(self) -> None:
        super().__init__(fmt=self.FORMAT, datefmt=self.DATE_FORMAT)


def setup_logging(log_level: Optional[str] = None) -> None:
    """
    Configures root and app-specific loggers.
    """
    level = (log_level or settings.LOG_LEVEL).upper()
    numeric_level = getattr(logging, level, logging.INFO)

    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)

    # Avoid duplicate handlers if already configured
    if not root_logger.handlers:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(numeric_level)
        console_handler.setFormatter(CustomFormatter())
        root_logger.addHandler(console_handler)

    # Silence overly verbose third-party loggers
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(
        logging.INFO if settings.DEBUG else logging.WARNING
    )


def get_logger(name: str) -> logging.Logger:
    """
    Convenience helper to retrieve a named logger.
    """
    return logging.getLogger(name)
