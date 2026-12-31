"""Operating-system credential vault integration, redaction, and safe save transactions."""

from __future__ import annotations

import re
from typing import Any, Callable, Iterable

from autoconnect.config import save_config, validate_config
from autoconnect.constants import KEYRING_SERVICE
from autoconnect.exceptions import ConfigurationError, CredentialError
from autoconnect.redaction import redact_sensitive

try:
    import keyring
    from keyring.errors import KeyringError, NoKeyringError
except ImportError:  # Helpful error before the installer has installed dependencies.
    keyring = None
    KeyringError = NoKeyringError = Exception

try:
    import psutil
except ImportError:
    psutil = None

_URL_CREDS_RE = re.compile(r"([a-zA-Z][a-zA-Z0-9+.-]*://)([^/\s:@]+):([^/\s@]+)@")


def ensure_dependencies(*required: str) -> None:
    """Exit with an actionable message if required runtime packages are missing."""
    required = required or ("keyring", "psutil")
    missing = []
    if "keyring" in required and keyring is None:
        missing.append("keyring")
    if "psutil" in required and psutil is None:
        missing.append("psutil")
    if missing:
        raise SystemExit(
            "Missing dependencies: " + ", ".join(missing)
            + ". Run install.py first, or: python -m pip install -r requirements.txt"
        )


def redact_secrets(text: str, secrets: Iterable[str] = ()) -> str:
    """Remove explicit secret values and embedded URL credentials from text."""
    return redact_sensitive(text, secrets=secrets, mask_usernames=False)


def credential_backend_ready(*, keyring_module=None) -> tuple[bool, str]:
    kr = keyring_module if keyring_module is not None else keyring
    if kr is None:
        return False, "The keyring package is not installed."
    try:
        backend = kr.get_keyring()
        priority = getattr(backend, "priority", 0)
        if priority <= 0:
            return False, "No usable operating-system credential vault was found."
        return True, backend.__class__.__name__
    except Exception as exc:
        return False, redact_secrets(str(exc))


def store_credentials(
    username: str,
    password: str,
    old_username: str = "",
    *,
    keyring_module=None,
) -> None:
    """Store a password in the OS credential vault (never deleting old credentials first)."""
    kr = keyring_module if keyring_module is not None else keyring
    ready, detail = credential_backend_ready(keyring_module=kr)
    if not ready:
        raise CredentialError(
            detail + " Install/unlock Windows Credential Manager, macOS Keychain, "
            "or a Linux Secret Service keyring and try again."
        )
    try:
        kr.set_password(KEYRING_SERVICE, username, password)
        if old_username and old_username != username:
            try:
                kr.delete_password(KEYRING_SERVICE, old_username)
            except KeyringError:
                pass
    except (KeyringError, NoKeyringError, OSError) as exc:
        raise CredentialError(
            f"The password could not be saved in the OS credential vault: {redact_secrets(str(exc), (password,))}"
        ) from exc


def delete_credentials(
    username: str,
    *,
    confirmed: bool = False,
    keyring_module=None,
) -> bool:
    """Delete a saved credential only when explicitly confirmed."""
    if not confirmed:
        raise CredentialError("Credential deletion requires explicit user confirmation.")
    kr = keyring_module if keyring_module is not None else keyring
    if kr is None:
        return False
    try:
        kr.delete_password(KEYRING_SERVICE, username)
        return True
    except (KeyringError, NoKeyringError):
        return False


def get_password(username: str, *, keyring_module=None) -> str:
    kr = keyring_module if keyring_module is not None else keyring
    if keyring_module is None:
        ensure_dependencies("keyring")
    try:
        password = kr.get_password(KEYRING_SERVICE, username)
    except (KeyringError, NoKeyringError, OSError) as exc:
        raise CredentialError(f"The OS credential vault is unavailable: {redact_secrets(str(exc))}") from exc
    if not password:
        raise CredentialError("No saved password was found. Open setup and save the credentials again.")
    return password


def save_settings_transaction(
    candidate_config: dict[str, Any],
    *,
    new_password: str = "",
    previous_username: str = "",
    previous_portal: str = "",
    expected_revision: int | None = None,
    delete_old_credential: bool = True,
    keyring_module=None,
    config_saver: Callable[..., dict[str, Any]] = save_config,
) -> dict[str, Any]:
    """Atomically validate, save credentials, commit config, and roll back on failure.

    - Validates all configuration values before touching the credential vault.
    - Refuses to reuse an existing password when username or portal changes.
    - Never deletes the previous username's credential until config commit succeeds.
    - Restores the previous password (same username) or removes the newly written
      entry (changed username) if config persistence fails.
    """
    normalized = validate_config(candidate_config, require_username=True)
    new_username = str(normalized["username"])
    old_username = str(previous_username or "").strip()
    new_portal = f"{normalized['portal_scheme']}://{normalized['portal_host']}:{normalized['portal_port']}"
    old_portal = str(previous_portal or "").strip()
    identity_changed = bool(old_username and old_username != new_username)
    portal_changed = bool(old_portal and old_portal != new_portal)
    kr = keyring_module if keyring_module is not None else keyring

    ready, detail = credential_backend_ready(keyring_module=kr)
    if not ready:
        raise CredentialError(
            detail + " Install/unlock Windows Credential Manager, macOS Keychain, "
            "or a Linux Secret Service keyring and try again."
        )

    previous_password_for_same_user: str | None = None
    password_written = False

    if not new_password:
        if identity_changed or portal_changed:
            raise CredentialError(
                "Enter the password again when changing the username or portal address."
            )
        # Must already have a saved password for the unchanged target username & portal.
        get_password(new_username, keyring_module=kr)
    else:
        if old_username == new_username or not old_username:
            try:
                existing = kr.get_password(KEYRING_SERVICE, new_username)
                if existing:
                    previous_password_for_same_user = existing
            except (KeyringError, NoKeyringError, OSError):
                previous_password_for_same_user = None
        try:
            kr.set_password(KEYRING_SERVICE, new_username, new_password)
            password_written = True
        except (KeyringError, NoKeyringError, OSError) as exc:
            raise CredentialError(
                f"The password could not be saved in the OS credential vault: {redact_secrets(str(exc), (new_password,))}"
            ) from exc

    try:
        saved_config = config_saver(normalized, expected_revision=expected_revision)
    except (OSError, ConfigurationError, RuntimeError, ValueError) as exc:
        if password_written:
            try:
                if previous_password_for_same_user is not None:
                    kr.set_password(KEYRING_SERVICE, new_username, previous_password_for_same_user)
                elif old_username and old_username != new_username:
                    kr.delete_password(KEYRING_SERVICE, new_username)
                elif not old_username:
                    kr.delete_password(KEYRING_SERVICE, new_username)
            except (KeyringError, NoKeyringError, OSError):
                pass
        raise

    if old_username and old_username != new_username and delete_old_credential:
        try:
            kr.delete_password(KEYRING_SERVICE, old_username)
        except (KeyringError, NoKeyringError, OSError):
            pass

    return saved_config
