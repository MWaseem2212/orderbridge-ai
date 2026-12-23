import logging
from functools import wraps
from typing import Any, Callable

from langsmith import traceable

from backend.core.config import settings


logger = logging.getLogger("backend.ai")


def observe_ai_operation(
    *,
    name: str,
    component: str,
) -> Callable:
    """
    Add LangSmith tracing metadata and safe structured lifecycle logs.

    Function arguments and return values are handled by LangSmith.
    LANGSMITH_HIDE_INPUTS and LANGSMITH_HIDE_OUTPUTS remain enabled
    through the project's environment configuration.
    """

    metadata = {
        "service": "orderbridge-ai",
        "environment": settings.app_env,
        "component": component,
    }

    tags = [
        "orderbridge-ai",
        "ai-operation",
        component,
    ]

    def decorator(function: Callable) -> Callable:
        traced_function = traceable(
            name=name,
            run_type="chain",
            tags=tags,
            metadata=metadata,
        )(function)

        @wraps(function)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            context = {
                "operation": name,
                "component": component,
                "environment": settings.app_env,
            }

            logger.info(
                "AI operation started",
                extra={
                    **context,
                    "event": "ai_operation_started",
                },
            )

            try:
                result = traced_function(*args, **kwargs)
            except Exception as exc:
                logger.error(
                    "AI operation failed",
                    extra={
                        **context,
                        "event": "ai_operation_failed",
                        "error_type": type(exc).__name__,
                    },
                )
                raise

            logger.info(
                "AI operation completed",
                extra={
                    **context,
                    "event": "ai_operation_completed",
                },
            )

            return result

        return wrapper

    return decorator
