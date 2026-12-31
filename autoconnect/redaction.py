"""Centralized redaction utility for logs, diagnostics, errors, and exports."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable

_URL_CREDS_RE = re.compile(r"([a-zA-Z][a-zA-Z0-9+.-]*://)([^/\s:@]+):([^/\s@]+)@")
_QUERY_SECRET_RE = re.compile(
    r"(?i)([?&](?:password|passwd|pwd|token|access_token|secret|auth|apikey|api_key|key|session_id)=)([^&\s#\"']+)"
)
_BEARER_RE = re.compile(r"(?i)(Bearer\s+)[A-Za-z0-9._\-~+/]+=*")
_WIN_USER_RE = re.compile(r"(?i)([A-Z]:\\Users\\)([^\\/\s\"']+)")
_MAC_USER_RE = re.compile(r"(/Users/)([^/\s\"']+)")
_LINUX_USER_RE = re.compile(r"(/home/)([^/\s\"']+)")


def redact_sensitive(
    text: str,
    *,
    secrets: Iterable[str] = (),
    mask_usernames: bool = True,
    home_dir: Path | None = None,
) -> str:
    """Remove or mask passwords, tokens, URL secrets, and private filesystem usernames."""
    sanitized = str(text)
    for secret in secrets:
        if secret:
            sanitized = sanitized.replace(secret, "[redacted]")
    sanitized = _URL_CREDS_RE.sub(r"\1[redacted]@", sanitized)
    sanitized = _QUERY_SECRET_RE.sub(r"\1[redacted]", sanitized)
    sanitized = _BEARER_RE.sub(r"\1[redacted]", sanitized)
    if mask_usernames:
        if home_dir is not None:
            home_str = str(home_dir)
            if home_str:
                sanitized = sanitized.replace(home_str, "<HOME>")
        sanitized = _WIN_USER_RE.sub(r"\1<USER>", sanitized)
        sanitized = _MAC_USER_RE.sub(r"\1<USER>", sanitized)
        sanitized = _LINUX_USER_RE.sub(r"\1<USER>", sanitized)
    return sanitized
