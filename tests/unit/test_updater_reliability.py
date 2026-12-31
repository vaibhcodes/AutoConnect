from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest

from autoconnect.exceptions import UpdateError
from autoconnect.updater import (
    UpdateInfo,
    _TrustedRedirectHandler,
    check_for_update,
    confirm_installed_version,
    download_update,
    install_downloaded_update,
    verify_file_sha256,
)


class FakeResp:
    def __init__(self, body: bytes):
        self._buf = io.BytesIO(body)

    def __enter__(self):
        return self

    def __exit__(self, *args) -> None:
        return None

    def read(self, size: int = -1) -> bytes:
        return self._buf.read(size)


class FakeOpener:
    def __init__(self, body: bytes):
        self._body = body

    def open(self, req, timeout: float):
        return FakeResp(self._body)


class UpdaterReliabilityTests(unittest.TestCase):
    def _payload(self, version: str = "2.0.0", **overrides) -> dict:
        name = f"AutoConnect-{version}-Windows-x64-Setup.exe"
        data = {
            "tag_name": f"v{version}",
            "html_url": f"https://github.com/vaibhcodes/AutoConnect/releases/tag/v{version}",
            "published_at": "2026-12-31T10:00:00Z",
            "body": "Bug fixes and improvements.",
            "draft": False,
            "prerelease": False,
            "assets": [
                {
                    "name": name,
                    "state": "uploaded",
                    "size": 100,
                    "digest": "sha256:" + "a" * 64,
                    "browser_download_url": f"https://github.com/vaibhcodes/AutoConnect/releases/download/v{version}/{name}",
                }
            ],
        }
        data.update(overrides)
        return data

    def test_draft_and_prerelease_are_ignored(self) -> None:
        for flag in ("draft", "prerelease"):
            payload = self._payload(**{flag: True})
            self.assertIsNone(
                check_for_update(
                    opener=FakeOpener(json.dumps(payload).encode()),
                    system="win32",
                    machine="AMD64",
                    current_version="1.0.0",
                )
            )

    def test_partial_platform_release_preserves_current_install(self) -> None:
        payload = self._payload(assets=[])
        with self.assertRaisesRegex(UpdateError, "preserved"):
            check_for_update(
                opener=FakeOpener(json.dumps(payload).encode()),
                system="win32",
                machine="AMD64",
                current_version="1.0.0",
            )

    def test_wrong_repository_url_is_rejected(self) -> None:
        payload = self._payload()
        payload["html_url"] = "https://github.com/otheruser/OtherRepo/releases/tag/v2.0.0"
        with self.assertRaisesRegex(UpdateError, "this repository"):
            check_for_update(
                opener=FakeOpener(json.dumps(payload).encode()),
                system="win32",
                machine="AMD64",
                current_version="1.0.0",
            )

    def test_trusted_redirect_handler_blocks_untrusted_and_http(self) -> None:
        handler = _TrustedRedirectHandler()
        with self.assertRaisesRegex(UpdateError, "untrusted"):
            handler.redirect_request(None, None, 302, "Found", {}, "https://evil.example/update.exe")
        with self.assertRaisesRegex(UpdateError, "untrusted"):
            handler.redirect_request(None, None, 302, "Found", {}, "http://github.com/vaibhcodes/AutoConnect/file.exe")

    def test_download_reports_progress_and_supports_cancel(self) -> None:
        content = b"installer-bytes"
        digest = hashlib.sha256(content).hexdigest()
        info = UpdateInfo(
            "2.0.0",
            "AutoConnect-2.0.0-Windows-x64-Setup.exe",
            "https://github.com/vaibhcodes/AutoConnect/releases/download/v2.0.0/test.exe",
            "https://github.com/vaibhcodes/AutoConnect/releases/tag/v2.0.0",
            len(content),
            digest,
        )
        progress: list[tuple[int, int]] = []
        with tempfile.TemporaryDirectory() as directory:
            out = download_update(
                info,
                opener=FakeOpener(content),
                target_dir=Path(directory),
                on_progress=lambda got, total: progress.append((got, total)),
            )
            self.assertEqual(out.read_bytes(), content)
            self.assertEqual(progress[-1], (len(content), len(content)))

        cancel = threading.Event()
        cancel.set()
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(UpdateError, "cancelled"):
                download_update(info, opener=FakeOpener(content), target_dir=Path(directory), cancel_event=cancel)
            self.assertEqual(list(Path(directory).glob("*.part")), [])

    def test_reverification_catches_tampered_installer_before_exec(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            installer = root / "update.exe"
            installer.write_bytes(b"tampered")
            with self.assertRaisesRegex(UpdateError, "SHA-256"):
                install_downloaded_update(
                    installer,
                    allowed_dir=root,
                    expected_sha256="0" * 64,
                    expected_size=8,
                )
            good = b"good-installer"
            installer.write_bytes(good)
            verify_file_sha256(installer, hashlib.sha256(good).hexdigest(), expected_size=len(good))

    def test_verification_note_discloses_signature_distinction(self) -> None:
        payload = self._payload()
        info = check_for_update(
            opener=FakeOpener(json.dumps(payload).encode()),
            system="win32",
            machine="AMD64",
            current_version="1.0.0",
        )
        assert info is not None
        self.assertIn("publisher code-signing", info.verification_note)
        self.assertEqual(info.published_at, "2026-12-31")
        self.assertTrue(confirm_installed_version("2.0.0", actual_version="2.0.0"))
        self.assertFalse(confirm_installed_version("2.0.0", actual_version="1.0.0"))


if __name__ == "__main__":
    unittest.main()
