"""Centralised logging configuration (12-factor / industry standard)."""

from __future__ import annotations

import json
import logging
import logging.config
import os
import re
import traceback
from contextvars import ContextVar
from datetime import UTC, datetime
from pathlib import Path

_configured = False
request_id_context: ContextVar[str | None] = ContextVar("request_id", default=None)

# Log fields are intentionally allowlisted. Passing arbitrary ``extra`` data to
# a logger must never serialize request payloads, secrets, or PII by accident.
_STRUCTURED_FIELDS = (
    "event",
    "request_id",
    "method",
    "route_template",
    "status_code",
    "duration_ms",
    "client_ip",
    "client_id",
    "erp_batch_id",
    "erp_endpoint",
    "error_code",
    "error_class",
    "exception_class",
    "reason",
    "retryable",
    "received_count",
    "accepted_count",
    "duplicate_count",
    "failed_count",
    "retryable_failed_count",
)
_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{1,100}$")
_DEVELOPMENT_ENVIRONMENTS = {"development", "dev", "test", "local"}


def normalize_request_id(value: str | None) -> str | None:
    """Return a bounded, log-safe request id or None for untrusted input."""
    if value is None:
        return None
    candidate = value.strip()
    return candidate if _REQUEST_ID_PATTERN.fullmatch(candidate) else None


def effective_log_format(configured: str | None, environment: str) -> str:
    """Keep deployed environments machine-readable; allow console logs locally."""
    if environment.lower() not in _DEVELOPMENT_ENVIRONMENTS:
        return "json"
    return (configured or "console").lower() if (configured or "console").lower() in {"console", "json"} else "console"


class JsonFormatter(logging.Formatter):
    """Minimal structured JSON formatter for stdout / file sinks."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key in _STRUCTURED_FIELDS:
            if hasattr(record, key):
                payload[key] = getattr(record, key)
        if payload.get("request_id") is None:
            current_request_id = request_id_context.get()
            if current_request_id:
                payload["request_id"] = current_request_id
        if record.exc_info:
            exc_type, _, traceback_obj = record.exc_info
            payload["exception_class"] = exc_type.__name__ if exc_type else "Exception"
            if traceback_obj:
                payload["stacktrace"] = [
                    {
                        "file": os.path.basename(frame.filename),
                        "line": frame.lineno,
                        "function": frame.name,
                    }
                    for frame in traceback.extract_tb(traceback_obj)
                ]
        return json.dumps(payload, default=str)


def _resolve_log_file(settings) -> Path | None:
    if not settings.log_to_file:
        return None
    log_dir = Path(settings.log_dir)
    if not log_dir.is_absolute():
        # Resolved relative to the API package so prod deployments get a
        # stable location; dev keeps file logging OFF by default so this
        # path is never written under the `fastapi dev` watcher.
        log_dir = Path(__file__).resolve().parent.parent / log_dir
    log_dir.mkdir(parents=True, exist_ok=True)
    return log_dir / settings.log_file_name


def setup_logging(settings=None) -> logging.Logger:
    """Configure root + ``hrms`` + uvicorn loggers. Idempotent on reload."""
    global _configured

    if settings is None:
        from core.settings import get_settings

        settings = get_settings()

    level = str(getattr(settings, "log_level", "INFO") or "INFO").upper()
    if level not in ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"):
        level = "INFO"

    environment = str(getattr(settings, "environment", "development") or "development").lower()
    configured_format = str(getattr(settings, "log_format", "") or "").lower() or os.getenv("LOG_FORMAT")
    log_format = effective_log_format(configured_format, environment)

    console_formatter = "json" if log_format == "json" else "console"
    handlers: list[str] = ["console"]

    handler_cfg: dict = {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": console_formatter,
            "stream": "ext://sys.stdout",
        },
    }

    # Production output is stdout-only so systemd/journald owns collection and
    # retention; local rotating files remain available for development tools.
    log_file = _resolve_log_file(settings) if environment in _DEVELOPMENT_ENVIRONMENTS else None
    if log_file is not None:
        handlers.append("file")
        handler_cfg["file"] = {
            "class": "logging.handlers.RotatingFileHandler",
            "formatter": "json",
            "filename": str(log_file),
            "encoding": "utf-8",
            "maxBytes": int(getattr(settings, "log_file_max_bytes", 10 * 1024 * 1024)),
            "backupCount": int(getattr(settings, "log_file_backup_count", 5)),
        }

    config = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "json": {"()": JsonFormatter},
            "console": {
                "format": "%(asctime)s %(levelname)s %(name)s %(message)s",
                "datefmt": "%Y-%m-%d %H:%M:%S",
            },
        },
        "handlers": handler_cfg,
        "root": {"handlers": handlers, "level": level},
        "loggers": {
            "hrms": {"handlers": handlers, "level": level, "propagate": False},
            # Keep uvicorn output consistent with our sinks; do not duplicate.
            "uvicorn": {"handlers": handlers, "level": level, "propagate": False},
            "uvicorn.error": {"handlers": handlers, "level": level, "propagate": False},
            "uvicorn.access": {"handlers": handlers, "level": level, "propagate": False},
            # Watchfiles reports every reload; INFO is pure noise in dev.
            "watchfiles.main": {"handlers": handlers, "level": "WARNING", "propagate": False},
        },
    }

    # dictConfig on every reload would duplicate FileHandler writes; only
    # re-apply when the sink set actually changed (first import vs reload).
    if not _configured:
        logging.config.dictConfig(config)
        _configured = True
    else:
        # Still honour level changes without adding duplicate handlers.
        logging.getLogger().setLevel(level)
        logging.getLogger("hrms").setLevel(level)

    return logging.getLogger("hrms")


def get_logger(name: str = "hrms") -> logging.Logger:
    return logging.getLogger(name)
