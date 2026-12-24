import json
import logging
from datetime import datetime, timezone

from backend.core.config import settings


class StructuredJsonFormatter(logging.Formatter):
    """Format application logs as privacy-conscious JSON records."""

    SAFE_EXTRA_FIELDS = (
        "event",
        "operation",
        "component",
        "environment",
        "error_type",
        "sqlstate",
        "connection_error",
        "request_id",
    )

    def format(self, record: logging.LogRecord) -> str:
        timestamp = (
            datetime.fromtimestamp(record.created, tz=timezone.utc)
            .isoformat(timespec="milliseconds")
            .replace("+00:00", "Z")
        )

        payload = {
            "timestamp": timestamp,
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        for field in self.SAFE_EXTRA_FIELDS:
            value = getattr(record, field, None)
            if value is not None:
                payload[field] = value

        # Record the exception class only. Do not serialize exception
        # messages or stack traces, which may contain sensitive data.
        if record.exc_info and record.exc_info[0]:
            payload["exception_type"] = record.exc_info[0].__name__

        return json.dumps(payload, ensure_ascii=False, default=str)


def configure_logging() -> None:
    """Configure consistent JSON logging for the application."""

    log_level = getattr(
        logging,
        settings.log_level.upper(),
        logging.INFO,
    )

    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)

    if not root_logger.handlers:
        root_logger.addHandler(logging.StreamHandler())

    formatter = StructuredJsonFormatter()

    for handler in root_logger.handlers:
        handler.setFormatter(formatter)
