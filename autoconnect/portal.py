"""Sophos/Cyberoam captive-portal HTTP/XML protocol client."""

from __future__ import annotations

import ssl
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import HTTPSHandler, Request, build_opener
import xml.etree.ElementTree as ET

from autoconnect.config import portal_authority, validate_ca_bundle
from autoconnect.constants import APP_NAME
from autoconnect.credentials import redact_secrets
from autoconnect.exceptions import ConfigurationError

_POSITIVE_STATUSES = frozenset({"ACK", "LIVE", "OK", "SUCCESS"})
_REJECTION_PHRASES = (
    "fail",
    "invalid",
    "denied",
    "error",
    "could not",
    "maximum login",
    "not logged",
    "logged out",
    "inactive",
    "expired",
    "dead",
    "please login",
    "please sign in",
    "login required",
    "unauthenticated",
)


class PortalClient:
    """Client for the legitimate Sophos/Cyberoam login and keep-alive endpoints."""

    def __init__(self, config: dict[str, Any], password: str, *, opener=None):
        self.username = str(config["username"])
        self.password = password
        self.scheme = str(config.get("portal_scheme", "https")).strip().casefold()
        self.host = str(config["portal_host"])
        self.port = int(config["portal_port"])
        self.base_url = f"{self.scheme}://{portal_authority(self.host, self.port)}"

        ca_bundle = str(config.get("portal_ca_bundle", "") or "").strip()
        if ca_bundle:
            verified_ca = validate_ca_bundle(ca_bundle)
            try:
                self.ssl_context = ssl.create_default_context(cafile=verified_ca)
            except (ssl.SSLError, OSError) as exc:
                raise ConfigurationError(f"CA bundle file could not be loaded: {exc}") from exc
        else:
            self.ssl_context = ssl.create_default_context()

        # Verified HTTPS is the default; relaxed TLS is honored ONLY when explicitly
        # opted in by the user (and never overrides an explicit CA bundle).
        if not ca_bundle and bool(config.get("allow_self_signed_portal", False)):
            self.ssl_context.check_hostname = False
            self.ssl_context.verify_mode = ssl.CERT_NONE

        self.opener = opener or build_opener(HTTPSHandler(context=self.ssl_context))

    def _request(self, request: Request, timeout: float = 10.0) -> str:
        with self.opener.open(request, timeout=timeout) as response:
            return response.read(64 * 1024).decode("utf-8", errors="replace")

    def _safe_message(self, message: str) -> str:
        value = redact_secrets(message, (self.password,) if self.password else ())
        return " ".join(value.split())[:300]

    @staticmethod
    def _response_summary(text: str) -> tuple[bool, str]:
        """Parse Sophos/Cyberoam XML responses conservatively.

        Only explicit positive status tokens (ACK, LIVE, OK, SUCCESS) without
        rejection or re-authentication phrases are treated as confirmed sessions.
        Malformed, empty-status, or HTML responses return ``False``.
        """
        status = ""
        message = ""
        try:
            root = ET.fromstring(text)
            for element in root.iter():
                tag = element.tag.rsplit("}", 1)[-1].casefold() if isinstance(element.tag, str) else ""
                value = (element.text or "").strip()
                if tag == "status" and not status:
                    status = value
                elif tag == "message" and not message:
                    message = value
        except ET.ParseError:
            return False, "Malformed or non-XML portal response"
        combined = " ".join(part for part in (status, message) if part) or "Empty portal response"
        lowered = combined.casefold()
        rejected = any(phrase in lowered for phrase in _REJECTION_PHRASES)
        success = status.upper() in _POSITIVE_STATUSES and not rejected
        return success, combined

    def login(self) -> tuple[bool, str]:
        if self.scheme != "https":
            return (
                False,
                "Refusing to submit credentials over unprotected HTTP. Switch Portal Protocol to HTTPS.",
            )
        form = urlencode({
            "mode": "191",
            "username": self.username,
            "password": self.password,
            "producttype": "0",
        }).encode("utf-8")
        request = Request(
            f"{self.base_url}/login.xml",
            data=form,
            headers={"Content-Type": "application/x-www-form-urlencoded", "User-Agent": f"{APP_NAME}/1.0"},
            method="POST",
        )
        try:
            success, message = self._response_summary(self._request(request))
            return success, self._safe_message(message)
        except (HTTPError, URLError, OSError, TimeoutError, ssl.SSLError) as exc:
            return False, self._safe_message(str(exc))

    def keep_alive(self) -> tuple[bool, str]:
        url = f"{self.base_url}/live?mode=192&username={quote(self.username, safe='')}"
        try:
            success, message = self._response_summary(
                self._request(Request(url, headers={"User-Agent": f"{APP_NAME}/1.0"}), 8)
            )
            return success, self._safe_message(message)
        except (HTTPError, URLError, OSError, TimeoutError, ssl.SSLError) as exc:
            return False, self._safe_message(str(exc))
