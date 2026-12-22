"""Application-owned logging. Use trusted message templates and public labels."""

import json
import logging
import re
from datetime import UTC, datetime
from typing import TextIO


def _safe(value: object, depth: int = 0) -> object:
    if depth > 5:
        return "[REDACTED]"
    if isinstance(value, dict):
        return {
            key: _safe(item, depth + 1)
            for key, item in value.items()
            if key
            in (
                "context",
                "details",
                "items",
                "status",
                "count",
                "duration_ms",
                "operation",
                "reason",
            )
        }
    if isinstance(value, list):
        return [_safe(item, depth + 1) for item in value[:20]]
    if type(value) in (int, bool) or value is None:
        return value
    if isinstance(value, str) and re.fullmatch(r"[\w.-]{1,80}", value):
        return value
    return "[REDACTED]"


class EventFormatter(logging.Formatter):
    def __init__(self, structured: bool):
        super().__init__()
        self.structured = structured

    def format(self, record: logging.LogRecord) -> str:
        stamp = datetime.fromtimestamp(record.created, UTC).isoformat()
        event = _safe(getattr(record, "event", "log"))
        correlation = _safe(getattr(record, "correlation_id", None))
        message = record.getMessage()
        message = re.sub(
            r"(?i)\b[\w+.-]+://\S+|(?:password|api[_-]?key|authorization|(?:access|refresh)[_-]?token)\s*[:=].*",
            "[REDACTED]",
            message,
        )
        data = {
            "timestamp": stamp,
            "severity": record.levelname,
            "component": record.name,
            "event": event,
            "correlation_id": correlation,
            "message": message,
            "metadata": _safe(getattr(record, "metadata", {})),
            "exception": record.exc_info[0].__name__
            if record.exc_info and record.exc_info[0]
            else None,
        }
        if self.structured:
            return json.dumps(data)
        return f"{stamp} {record.levelname} {record.name} {event} [{correlation}] {json.dumps(message)} {data['exception'] or ''} {json.dumps(data['metadata'])}"


def configure_logger(
    component: str, *, level: str = "INFO", structured: bool = True, stream: TextIO | None = None
) -> logging.Logger:
    """Configure one dedicated logger without altering root handlers."""
    if not re.fullmatch(r"[\w.-]+", component):
        raise ValueError("Invalid component")
    logger = logging.getLogger(f"autoheal.{component}")
    logger.setLevel(level)
    logger.propagate = False
    for old in logger.handlers[:]:
        logger.removeHandler(old)
        old.close()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(EventFormatter(structured))
    logger.addHandler(handler)
    return logger
