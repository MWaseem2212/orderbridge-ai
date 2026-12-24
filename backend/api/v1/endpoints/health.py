import logging

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.core.config import settings
from backend.core.database import engine


router = APIRouter()
logger = logging.getLogger(__name__)


def classify_database_error(error: Exception) -> str:
    """Classify database errors without logging connection credentials."""
    message = str(error).lower()

    categories = {
        "dns_resolution": (
            "could not translate host name",
            "name or service not known",
            "temporary failure in name resolution",
            "nodename nor servname provided",
        ),
        "connection_timeout": (
            "connection timed out",
            "timeout expired",
            "operation timed out",
        ),
        "connection_refused": ("connection refused",),
        "network_unreachable": (
            "network is unreachable",
            "no route to host",
        ),
        "authentication_failed": (
            "password authentication failed",
            "no password supplied",
            "role does not exist",
        ),
        "ssl_error": (
            "ssl error",
            "ssl syscall error",
            "certificate verify failed",
            "sslmode",
        ),
        "too_many_connections": (
            "too many connections",
            "remaining connection slots are reserved",
        ),
    }

    for category, indicators in categories.items():
        if any(indicator in message for indicator in indicators):
            return category

    return "other"


@router.get("/health", tags=["Health"])
def readiness_check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

    except SQLAlchemyError as exc:
        original_error = exc.orig or exc

        sqlstate = (
            getattr(original_error, "sqlstate", None)
            or getattr(original_error, "pgcode", None)
        )

        logger.error(
            "Database health check failed",
            extra={
                "component": "database",
                "operation": "readiness_check",
                "environment": settings.app_env,
                "error_type": type(original_error).__name__,
                "sqlstate": sqlstate,
                "connection_error": classify_database_error(original_error),
            },
        )

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is unavailable",
        ) from exc

    return {
        "status": "ok",
        "service": "orderbridge-ai-backend",
        "environment": settings.app_env,
        "database": "connected",
    }
