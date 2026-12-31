"""Consistent exception hierarchy for AutoConnect."""

from __future__ import annotations


class AutoConnectError(Exception):
    """Base exception for domain errors raised by AutoConnect."""


class ConfigurationError(AutoConnectError, ValueError):
    """Raised when configuration values are missing, invalid, or unreadable."""


class CredentialError(AutoConnectError, RuntimeError):
    """Raised when the OS credential vault is unavailable or missing a secret."""


class PortalError(AutoConnectError, RuntimeError):
    """Raised when portal communication or response parsing fails."""


class UpdateError(AutoConnectError, RuntimeError):
    """Raised when checking, downloading, verifying, or installing an update fails."""


class SingleInstanceError(AutoConnectError, RuntimeError):
    """Raised when another instance already holds the process lock."""


class PlatformServiceError(AutoConnectError, RuntimeError):
    """Raised when installing, querying, or removing a startup service fails."""
