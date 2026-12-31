"""GitHub Releases update checker, verifier, downloader, and installer."""

from __future__ import annotations

import hashlib
import json
import platform
import re
import ssl
import subprocess
import sys
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener

from autoconnect.constants import (
    APP_NAME,
    APP_VERSION,
    GITHUB_API_VERSION,
    MAX_UPDATE_SIZE,
    RELEASES_API_URL,
    WINDOWS_NO_WINDOW,
    updates_dir,
)
from autoconnect.exceptions import UpdateError

EXPECTED_REPO_PREFIX = "/vaibhcodes/AutoConnect/"
TRUSTED_REDIRECT_HOSTS = frozenset({
    "github.com",
    "objects.githubusercontent.com",
    "release-assets.githubusercontent.com",
})
_DOWNLOAD_LOCK = threading.Lock()


@dataclass(frozen=True)
class UpdateInfo:
    version: str
    asset_name: str
    download_url: str
    release_url: str
    size: int
    sha256: str
    published_at: str = ""
    release_notes: str = ""
    verification_note: str = (
        "SHA-256 digest verification checks file integrity; "
        "it does not by itself verify a publisher code-signing certificate."
    )


class _TrustedRedirectHandler(HTTPRedirectHandler):
    """Allow redirects only to trusted GitHub HTTPS delivery hosts."""

    def redirect_request(self, request, file_pointer, code, message, headers, new_url):
        parsed = urlparse(new_url)
        if parsed.scheme != "https" or parsed.hostname not in TRUSTED_REDIRECT_HOSTS:
            raise UpdateError(f"Blocked untrusted update redirect to {parsed.scheme}://{parsed.hostname or 'unknown'}.")
        return super().redirect_request(request, file_pointer, code, message, headers, new_url)


def _version_tuple(value: str) -> tuple[int, int, int]:
    match = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", value.strip())
    if not match:
        raise ValueError(f"Unsupported release version: {value!r}")
    return tuple(int(part) for part in match.groups())  # type: ignore[return-value]


def _update_asset_name(version: str, system: str | None = None, machine: str | None = None) -> str:
    system = system or sys.platform
    machine = (machine or platform.machine()).casefold()
    if system == "win32":
        if machine not in {"amd64", "x86_64"}:
            raise UpdateError(f"Automatic updates are not available for Windows architecture {machine}.")
        return f"AutoConnect-{version}-Windows-x64-Setup.exe"
    if system == "darwin":
        if machine in {"arm64", "aarch64"}:
            architecture = "arm64"
        elif machine in {"amd64", "x86_64"}:
            architecture = "x86_64"
        else:
            raise UpdateError(f"Automatic updates are not available for Mac architecture {machine}.")
        return f"AutoConnect-{version}-macOS-{architecture}.pkg"
    raise UpdateError("Automatic updates are currently available only for native Windows and macOS installations.")


def _validate_repo_https_url(url: str, label: str) -> None:
    parsed = urlparse(url)
    if (
        parsed.scheme != "https"
        or parsed.hostname != "github.com"
        or not parsed.path.startswith(EXPECTED_REPO_PREFIX)
    ):
        raise UpdateError(f"The update {label} URL is not a trusted GitHub HTTPS URL for this repository.")


def check_for_update(
    *,
    opener=None,
    system: str | None = None,
    machine: str | None = None,
    current_version: str | None = None,
) -> UpdateInfo | None:
    """Return the latest compatible stable update, if it is newer."""
    active_version = current_version if current_version is not None else APP_VERSION
    request = Request(
        RELEASES_API_URL,
        headers={
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": GITHUB_API_VERSION,
            "User-Agent": f"{APP_NAME}/{active_version}",
        },
    )
    release_opener = opener or build_opener(
        _TrustedRedirectHandler(),
        HTTPSHandler(context=ssl.create_default_context()),
    )
    try:
        with release_opener.open(request, timeout=15) as response:
            payload = json.loads(response.read(1024 * 1024).decode("utf-8"))
    except (HTTPError, URLError, OSError, TimeoutError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise UpdateError(f"Could not check for updates: {exc}") from exc
    if not isinstance(payload, dict):
        raise UpdateError("GitHub returned an invalid release response.")
    if payload.get("draft") or payload.get("prerelease"):
        return None

    tag = str(payload.get("tag_name", ""))
    latest = _version_tuple(tag)
    if latest <= _version_tuple(active_version):
        return None
    version = ".".join(str(part) for part in latest)
    expected_name = _update_asset_name(version, system, machine)
    assets = payload.get("assets")
    if not isinstance(assets, list):
        raise UpdateError(f"Release {version} does not contain installer assets. Your current installation is unchanged.")
    asset = next(
        (candidate for candidate in assets if isinstance(candidate, dict) and candidate.get("name") == expected_name),
        None,
    )
    if asset is None or asset.get("state") not in {None, "uploaded"}:
        raise UpdateError(
            f"Release {version} does not include {expected_name} for your platform. "
            "Your current working installation has been preserved."
        )

    download_url = str(asset.get("browser_download_url", ""))
    _validate_repo_https_url(download_url, "download")
    release_url = str(payload.get("html_url", ""))
    _validate_repo_https_url(release_url, "release")
    try:
        size = int(asset.get("size", 0))
    except (TypeError, ValueError) as exc:
        raise UpdateError("The update has an invalid download size.") from exc
    if not 0 < size <= MAX_UPDATE_SIZE:
        raise UpdateError("The update download size is invalid or exceeds the safety limit.")
    digest = str(asset.get("digest", ""))
    if not re.fullmatch(r"sha256:[0-9a-fA-F]{64}", digest):
        raise UpdateError("The update does not provide a valid SHA-256 digest.")

    return UpdateInfo(
        version=version,
        asset_name=expected_name,
        download_url=download_url,
        release_url=release_url,
        size=size,
        sha256=digest.partition(":")[2].casefold(),
        published_at=str(payload.get("published_at") or "")[:10],
        release_notes=str(payload.get("body") or "").strip()[:4000],
    )


def verify_file_sha256(path: Path, expected_sha256: str, *, expected_size: int | None = None) -> None:
    """Recompute SHA-256 digest (and optional size) of a local installer before execution."""
    digest = hashlib.sha256()
    total = 0
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            total += len(chunk)
            digest.update(chunk)
    if expected_size is not None and total != expected_size:
        raise UpdateError(f"Update size mismatch ({total} of {expected_size} bytes).")
    if digest.hexdigest().casefold() != expected_sha256.casefold():
        raise UpdateError("The update failed SHA-256 verification and was not opened.")


def download_update(
    update: UpdateInfo,
    *,
    opener=None,
    target_dir: Path | None = None,
    cancel_event: threading.Event | None = None,
    on_progress: Callable[[int, int], None] | None = None,
) -> Path:
    """Download and verify an update installer into the private app directory."""
    if not _DOWNLOAD_LOCK.acquire(blocking=False):
        raise UpdateError("Another update download is already in progress.")
    temporary: Path | None = None
    try:
        update_directory = target_dir or updates_dir()
        update_directory.mkdir(parents=True, exist_ok=True)
        destination = update_directory / update.asset_name
        fd, tmp_name = tempfile.mkstemp(
            dir=str(update_directory),
            prefix=f".{update.asset_name}.",
            suffix=".part",
        )
        temporary = Path(tmp_name)
        request = Request(update.download_url, headers={"User-Agent": f"{APP_NAME}/{APP_VERSION}"})
        download_opener = opener or build_opener(
            _TrustedRedirectHandler(),
            HTTPSHandler(context=ssl.create_default_context()),
        )
        digest = hashlib.sha256()
        downloaded = 0
        try:
            with download_opener.open(request, timeout=30) as response, open(fd, "wb") as output:
                while True:
                    if cancel_event is not None and cancel_event.is_set():
                        raise UpdateError("Update download cancelled.")
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    downloaded += len(chunk)
                    if downloaded > update.size or downloaded > MAX_UPDATE_SIZE:
                        raise UpdateError("The update download exceeded its declared size.")
                    digest.update(chunk)
                    output.write(chunk)
                    if on_progress is not None:
                        on_progress(downloaded, update.size)
            if downloaded != update.size:
                raise UpdateError(f"The update download was incomplete ({downloaded} of {update.size} bytes).")
            if digest.hexdigest().casefold() != update.sha256.casefold():
                raise UpdateError("The update failed SHA-256 verification and was not opened.")
            temporary.replace(destination)
            temporary = None
        except (HTTPError, URLError, OSError, TimeoutError) as exc:
            raise UpdateError(f"Could not download the update: {exc}") from exc
        return destination
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        _DOWNLOAD_LOCK.release()


def install_downloaded_update(
    installer: Path,
    *,
    allowed_dir: Path | None = None,
    expected_sha256: str | None = None,
    expected_size: int | None = None,
) -> None:
    """Re-verify and start the platform-native installer for a verified update."""
    installer = installer.resolve(strict=True)
    expected_parent = (allowed_dir or updates_dir()).resolve()
    if installer.parent != expected_parent:
        raise UpdateError("Refusing to open an update outside the private update directory.")
    if expected_sha256 is not None:
        verify_file_sha256(installer, expected_sha256, expected_size=expected_size)
    if sys.platform == "win32":
        subprocess.Popen(
            [
                str(installer),
                "/VERYSILENT",
                "/SUPPRESSMSGBOXES",
                "/NORESTART",
                "/CLOSEAPPLICATIONS",
                "/FORCECLOSEAPPLICATIONS",
            ],
            cwd=str(installer.parent),
            creationflags=WINDOWS_NO_WINDOW,
        )
        return
    if sys.platform == "darwin":
        apple_script = (
            'on run argv\n'
            'do shell script "/usr/sbin/installer -pkg " & quoted form of item 1 of argv & '
            '" -target /" with administrator privileges\n'
            'end run'
        )
        subprocess.run(
            ["osascript", "-e", apple_script, str(installer)],
            check=True,
            capture_output=True,
            text=True,
        )
        return
    raise UpdateError("Automatic installation is currently available only on Windows and macOS.")


def format_bytes_human(num_bytes: int) -> str:
    """Format a byte count into a concise human-readable label."""
    if num_bytes < 1024:
        return f"{num_bytes} B"
    kb = num_bytes / 1024.0
    if kb < 1024:
        return f"{kb:.1f} KB"
    return f"{kb / 1024.0:.2f} MB"


def confirm_installed_version(expected_version: str, *, actual_version: str | None = None) -> bool:
    """Return True if the running application matches the expected updated version."""
    actual = actual_version if actual_version is not None else APP_VERSION
    return _version_tuple(actual) == _version_tuple(expected_version)
