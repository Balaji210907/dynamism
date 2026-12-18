"""Structured local logging with an allow-list of fields and secret redaction.

Rules (SECURITY_AND_PRIVACY_ARCHITECTURE.md §8.4):
* JSON lines only.
* Only allow-listed contextual fields are emitted.
* Values that look like credentials are replaced with ``[REDACTED]``.
* Request bodies and document content are never logged.
"""

from __future__ import annotations

import json
import logging
import re
import sys
from datetime import UTC, datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

ALLOWED_FIELDS = frozenset(
    {
        "request_id",
        "method",
        "path",
        "status_code",
        "duration_ms",
        "task_id",
        "project_id",
        "job_id",
        "job_type",
        "event_type",
        "conversation_id",
        "stage",
        "component",
        "worker_id",
        "attempt",
        "code",
        "reason",
        "outcome",
        "model_id",
        "provider",
        "size_bytes",
        "count",
    }
)

_SECRET_PATTERNS = (
    re.compile(r"(?i)\b(bearer|token|api[_-]?key|secret|password|passphrase)\b\s*[:=]\s*\S+"),
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{6,}"),
    re.compile(r"\bsk-[A-Za-z0-9]{8,}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}\b"),
)

REDACTED = "[REDACTED]"


def redact(value: str) -> str:
    """Replace credential-shaped substrings in a string."""
    result = value
    for pattern in _SECRET_PATTERNS:
        result = pattern.sub(REDACTED, result)
    return result


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "level": record.levelname,
            "logger": record.name,
            "message": redact(record.getMessage()),
        }
        for key, value in record.__dict__.items():
            if key in ALLOWED_FIELDS:
                payload[key] = value
        if record.exc_info:
            payload["exc_type"] = record.exc_info[0].__name__ if record.exc_info[0] else "Exception"
            if record.exc_info[1] is not None:
                payload["exc_detail"] = redact(str(record.exc_info[1]))[:500]
        return json.dumps(payload, ensure_ascii=False, default=str)


def configure_logging(level: str = "INFO", log_dir: Path | None = None) -> None:
    """Install JSON logging on the root logger. Safe to call more than once."""
    root = logging.getLogger()
    root.setLevel(level.upper())
    for handler in list(root.handlers):
        root.removeHandler(handler)

    stream = logging.StreamHandler(sys.stdout)
    stream.setFormatter(JsonFormatter())
    root.addHandler(stream)

    if log_dir is not None:
        log_dir.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            log_dir / "api.jsonl", maxBytes=5_000_000, backupCount=3, encoding="utf-8"
        )
        file_handler.setFormatter(JsonFormatter())
        root.addHandler(file_handler)

    # Third-party loggers stay quiet unless something is wrong.
    for noisy in ("uvicorn.access", "httpx", "httpcore"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
