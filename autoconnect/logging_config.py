"""Structured rotating logger configuration for AutoConnect."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from autoconnect.constants import APP_NAME, app_dir, log_path
from autoconnect.credentials import redact_secrets


class _RedactingFormatter(logging.Formatter):
    """Formatter that strips embedded URL credentials from every log line."""

    def format(self, record: logging.LogRecord) -> str:
        return redact_secrets(super().format(record))


def build_logger(
    console: bool = True,
    *,
    name: str = APP_NAME,
    target_path: Path | None = None,
    level: int = logging.INFO,
) -> logging.Logger:
    """Return a configured rotating file logger (and optional console handler)."""
    app_dir().mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(name)
    logger.setLevel(level)
    if logger.handlers:
        return logger
    formatter = _RedactingFormatter("%(asctime)s | %(levelname)s | %(message)s")
    resolved_path = target_path or log_path()
    resolved_path.parent.mkdir(parents=True, exist_ok=True)
    file_handler = RotatingFileHandler(resolved_path, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    if console:
        stream = logging.StreamHandler()
        stream.setFormatter(formatter)
        logger.addHandler(stream)
    return logger
