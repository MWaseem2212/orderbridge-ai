import logging

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.core.config import settings
from backend.core.database import engine


router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/health", tags=["Health"])
def readiness_check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

    except SQLAlchemyError as exc:
        original_error = exc.orig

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
