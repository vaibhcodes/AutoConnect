from __future__ import annotations

import unittest

from autoconnect import constants
from autoconnect.config import validate_config
from autoconnect.credentials import save_settings_transaction
from autoconnect.exceptions import CredentialError
from autoconnect.platform_services import initial_setup_complete
from autoconnect.ui.onboarding import build_onboarding_summary, validate_onboarding_fields


class FakeKeyring:
    def __init__(self, store: dict[str, str] | None = None):
        self.store = dict(store or {})

    def get_keyring(self):
        return type("B", (), {"priority": 5})()

    def get_password(self, service: str, username: str) -> str | None:
        return self.store.get(username)

    def set_password(self, service: str, username: str, password: str) -> None:
        self.store[username] = password

    def delete_password(self, service: str, username: str) -> None:
        self.store.pop(username, None)


class OnboardingAndSettingsTests(unittest.TestCase):
    def test_setup_complete_decoupled_from_startup_registration(self) -> None:
        cfg = validate_config({"username": "student"})
        # New default: startup disabled does NOT block setup completion.
        self.assertTrue(
            initial_setup_complete(cfg, startup_installed=False, password_loader=lambda u: "secret")
        )
        # Legacy callers can still require startup explicitly.
        self.assertFalse(
            initial_setup_complete(cfg, startup_installed=False, require_startup=True, password_loader=lambda u: "secret")
        )

    def test_missing_credentials_keep_setup_incomplete(self) -> None:
        cfg = validate_config({"username": "student"})
        self.assertFalse(
            initial_setup_complete(cfg, startup_installed=True, password_loader=lambda u: (_ for _ in ()).throw(CredentialError("missing")))
        )

    def test_changing_portal_requires_reentering_password(self) -> None:
        kr = FakeKeyring({"alice": "saved-pass"})
        with self.assertRaisesRegex(CredentialError, "Enter the password again"):
            save_settings_transaction(
                {**constants.DEFAULT_CONFIG, "username": "alice", "portal_host": "10.99.99.1"},
                new_password="",
                previous_username="alice",
                previous_portal="https://192.168.1.2:8090",
                keyring_module=kr,
                config_saver=lambda cfg, expected_revision=None: cfg,
            )

    def test_unchanged_account_and_portal_keeps_saved_password(self) -> None:
        kr = FakeKeyring({"alice": "saved-pass"})
        saved = save_settings_transaction(
            {**constants.DEFAULT_CONFIG, "username": "alice", "portal_host": "192.168.1.2", "portal_port": 8090},
            new_password="",
            previous_username="alice",
            previous_portal="https://192.168.1.2:8090",
            keyring_module=kr,
            config_saver=lambda cfg, expected_revision=None: {**cfg, "config_revision": 1},
        )
        self.assertEqual(saved["config_revision"], 1)
        self.assertEqual(kr.store["alice"], "saved-pass")

    def test_validate_onboarding_fields_inline_errors(self) -> None:
        errs, normalized = validate_onboarding_fields(
            {**constants.DEFAULT_CONFIG, "username": "", "portal_host": "https://bad/url"},
            password="",
            require_password=True,
        )
        self.assertIsNone(normalized)
        self.assertIn("username", errs)
        self.assertIn("password", errs)
        self.assertIn("portal_host", errs)

    def test_validate_onboarding_fields_success(self) -> None:
        errs, normalized = validate_onboarding_fields(
            {**constants.DEFAULT_CONFIG, "username": "student"},
            password="secret",
            require_password=True,
        )
        self.assertEqual(errs, {})
        self.assertIsNotNone(normalized)

    def test_onboarding_summary_distinguishes_reachability_from_auth(self) -> None:
        summary = build_onboarding_summary(
            {**constants.DEFAULT_CONFIG, "username": "student"},
            adapter_available=True,
            portal_reachable=True,
            vault_ready=True,
            enable_startup=False,
        )
        self.assertIn("not verified", summary.portal_reachability.casefold())
        self.assertEqual(summary.certificate_trust, "Verified HTTPS (system trust)")
        self.assertEqual(summary.startup_preference, "Manual start only")
        self.assertNotIn("secret", str(summary))


if __name__ == "__main__":
    unittest.main()
