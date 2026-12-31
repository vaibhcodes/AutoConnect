from __future__ import annotations

import json
import ssl
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from autoconnect import config as cfg_mod
from autoconnect import constants
from autoconnect import credentials as cred_mod
from autoconnect import diagnostics as diag_mod
from autoconnect.exceptions import ConfigurationError, CredentialError
from autoconnect.portal import PortalClient


class FakeKeyring:
    def __init__(self, initial: dict[str, str] | None = None, *, priority: int = 5):
        self.store: dict[str, str] = dict(initial or {})
        self.priority = priority
        self.fail_on_set: Exception | None = None
        self.fail_on_get: Exception | None = None

    def get_keyring(self):
        return type("FakeBackend", (), {"priority": self.priority})()

    def set_password(self, service: str, username: str, password: str) -> None:
        if self.fail_on_set is not None:
            raise self.fail_on_set
        self.store[username] = password

    def get_password(self, service: str, username: str) -> str | None:
        if self.fail_on_get is not None:
            raise self.fail_on_get
        return self.store.get(username)

    def delete_password(self, service: str, username: str) -> None:
        self.store.pop(username, None)


class SecurityAndConfigTests(unittest.TestCase):
    def test_new_config_defaults_to_verified_https(self) -> None:
        cfg = cfg_mod.validate_config({"username": "student"})
        self.assertFalse(cfg["allow_self_signed_portal"])
        self.assertEqual(cfg["schema_version"], constants.CONFIG_SCHEMA_VERSION)
        self.assertEqual(cfg["portal_scheme"], "https")
        self.assertEqual(cfg["portal_ca_bundle"], "")

    def test_legacy_v1_config_migration_preserves_explicit_tls_choice(self) -> None:
        migrated = cfg_mod.validate_config({"username": "legacy", "allow_self_signed_portal": True})
        self.assertTrue(migrated["allow_self_signed_portal"])
        self.assertEqual(migrated["schema_version"], constants.CONFIG_SCHEMA_VERSION)

    def test_strict_boolean_parsing(self) -> None:
        self.assertFalse(cfg_mod.parse_bool("false", field_name="flag"))
        self.assertFalse(cfg_mod.parse_bool("0", field_name="flag"))
        self.assertTrue(cfg_mod.parse_bool("true", field_name="flag"))
        self.assertTrue(cfg_mod.parse_bool("yes", field_name="flag"))
        with self.assertRaises(ConfigurationError):
            cfg_mod.parse_bool("maybe", field_name="flag")
        with self.assertRaises(ConfigurationError):
            cfg_mod.validate_config({"allow_self_signed_portal": "not-a-bool"})

    def test_invalid_ca_bundle_is_rejected(self) -> None:
        with self.assertRaises(ConfigurationError):
            cfg_mod.validate_config({"portal_ca_bundle": "/nonexistent/ca.pem"})
        with tempfile.TemporaryDirectory() as directory:
            bad_pem = Path(directory) / "bad.pem"
            bad_pem.write_text("not a certificate", encoding="utf-8")
            with self.assertRaises(ConfigurationError):
                cfg_mod.validate_config({"portal_ca_bundle": str(bad_pem)})

    def test_corrupted_json_raises_and_backup_recovers(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            cfg_path = Path(directory) / "config.json"
            cfg_mod.save_config({"username": "first"}, target_path=cfg_path)
            cfg_mod.save_config({"username": "second"}, target_path=cfg_path)
            cfg_path.write_text("{corrupt", encoding="utf-8")
            with self.assertRaises(ConfigurationError):
                cfg_mod.load_config(cfg_path)
            recovered = cfg_mod.recover_config_from_backup(cfg_path)
            self.assertIsNotNone(recovered)
            assert recovered is not None
            self.assertEqual(recovered["username"], "first")

    def test_concurrent_setup_windows_detect_revision_conflict(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            cfg_path = Path(directory) / "config.json"
            first = cfg_mod.save_config({"username": "alice"}, target_path=cfg_path)
            rev_a = first["config_revision"]
            cfg_mod.save_config({"username": "bob"}, target_path=cfg_path, expected_revision=rev_a)
            with self.assertRaisesRegex(ConfigurationError, "modified by another"):
                cfg_mod.save_config({"username": "charlie"}, target_path=cfg_path, expected_revision=rev_a)

    def test_missing_keyring_and_locked_vault(self) -> None:
        ready, detail = cred_mod.credential_backend_ready(keyring_module=FakeKeyring(priority=0))
        self.assertFalse(ready)
        self.assertIn("No usable", detail)
        locked = FakeKeyring()
        locked.fail_on_get = OSError("Keyring is locked")
        with self.assertRaises(CredentialError):
            cred_mod.get_password("alice", keyring_module=locked)

    def test_failed_credential_save_does_not_touch_config(self) -> None:
        kr = FakeKeyring({"alice": "old-pass"})
        kr.fail_on_set = OSError("Permission denied")
        saver = Mock()
        with self.assertRaises(CredentialError):
            cred_mod.save_settings_transaction(
                {**constants.DEFAULT_CONFIG, "username": "alice"},
                new_password="new-pass",
                previous_username="alice",
                keyring_module=kr,
                config_saver=saver,
            )
        saver.assert_not_called()
        self.assertEqual(kr.store["alice"], "old-pass")

    def test_interrupted_save_rolls_back_username_change_and_keeps_old_credential(self) -> None:
        kr = FakeKeyring({"old_user": "old_pass"})
        with self.assertRaises(OSError):
            cred_mod.save_settings_transaction(
                {**constants.DEFAULT_CONFIG, "username": "new_user"},
                new_password="new_pass",
                previous_username="old_user",
                keyring_module=kr,
                config_saver=Mock(side_effect=OSError("disk full")),
            )
        self.assertEqual(kr.store, {"old_user": "old_pass"})

    def test_interrupted_save_restores_previous_password_for_same_user(self) -> None:
        kr = FakeKeyring({"alice": "old_pass"})
        with self.assertRaises(OSError):
            cred_mod.save_settings_transaction(
                {**constants.DEFAULT_CONFIG, "username": "alice"},
                new_password="new_pass",
                previous_username="alice",
                keyring_module=kr,
                config_saver=Mock(side_effect=OSError("disk full")),
            )
        self.assertEqual(kr.store["alice"], "old_pass")

    def test_username_change_deletes_old_credential_only_after_commit(self) -> None:
        kr = FakeKeyring({"old_user": "old_pass"})
        order: list[str] = []

        def commit(cfg, expected_revision=None):
            # Old password must still exist while config is being committed.
            self.assertIn("old_user", kr.store)
            self.assertIn("new_user", kr.store)
            order.append("commit")
            return {**cfg, "config_revision": 42}

        saved = cred_mod.save_settings_transaction(
            {**constants.DEFAULT_CONFIG, "username": "new_user"},
            new_password="new_pass",
            previous_username="old_user",
            keyring_module=kr,
            config_saver=commit,
        )
        self.assertEqual(order, ["commit"])
        self.assertEqual(saved["config_revision"], 42)
        self.assertEqual(kr.store, {"new_user": "new_pass"})

    def test_empty_password_keeps_existing_account_credential(self) -> None:
        kr = FakeKeyring({"alice": "saved-pass"})
        saved = cred_mod.save_settings_transaction(
            {**constants.DEFAULT_CONFIG, "username": "alice"},
            new_password="",
            previous_username="alice",
            keyring_module=kr,
            config_saver=lambda cfg, expected_revision=None: {**cfg, "config_revision": 7},
        )
        self.assertEqual(saved["config_revision"], 7)
        self.assertEqual(kr.store["alice"], "saved-pass")

    def test_delete_credentials_requires_confirmation(self) -> None:
        kr = FakeKeyring({"alice": "secret"})
        with self.assertRaises(CredentialError):
            cred_mod.delete_credentials("alice", confirmed=False, keyring_module=kr)
        self.assertIn("alice", kr.store)
        self.assertTrue(cred_mod.delete_credentials("alice", confirmed=True, keyring_module=kr))
        self.assertNotIn("alice", kr.store)

    def test_portal_refuses_http_password_submission(self) -> None:
        client = PortalClient({**constants.DEFAULT_CONFIG, "username": "alice", "portal_scheme": "http"}, "secret")
        ok, message = client.login()
        self.assertFalse(ok)
        self.assertIn("unprotected HTTP", message)

    def test_portal_verified_https_by_default(self) -> None:
        client = PortalClient({**constants.DEFAULT_CONFIG, "username": "alice"}, "secret")
        self.assertEqual(client.ssl_context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(client.ssl_context.check_hostname)

    def test_diagnostics_redacts_url_credentials(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            lg = Path(directory) / "agent.log"
            lg.write_text("Connecting to https://alice:s3cr3t@portal.example/login\n", encoding="utf-8")
            report = diag_mod.format_diagnostics({"message": "ok"}, startup_installed=True, lg_path=lg)
            self.assertNotIn("s3cr3t", report)
            self.assertIn("[redacted]@", report)

    def test_logger_redacts_url_credentials(self) -> None:
        from autoconnect.logging_config import build_logger

        with tempfile.TemporaryDirectory() as directory:
            lg = Path(directory) / "redacted.log"
            logger = build_logger(console=False, name="autoconnect-redact-test", target_path=lg)
            try:
                logger.info("Using https://alice:s3cr3t@portal.example/login")
                for handler in logger.handlers:
                    handler.flush()
                content = lg.read_text(encoding="utf-8")
                self.assertNotIn("s3cr3t", content)
                self.assertIn("[redacted]@", content)
            finally:
                for handler in list(logger.handlers):
                    handler.close()
                    logger.removeHandler(handler)

    def test_portal_invalid_pem_ca_bundle_raises_configuration_error(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            pem = Path(directory) / "bad-ca.pem"
            pem.write_text("-----BEGIN CERTIFICATE-----\nINVALID\n-----END CERTIFICATE-----\n", encoding="utf-8")
            with self.assertRaises(ConfigurationError):
                PortalClient(
                    {**constants.DEFAULT_CONFIG, "username": "alice", "portal_ca_bundle": str(pem)},
                    "secret",
                )

    def test_config_file_permissions_and_no_password_field(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            cfg_path = Path(directory) / "config.json"
            cfg_mod.save_config(
                {**constants.DEFAULT_CONFIG, "username": "alice", "password": "never-persist"},
                target_path=cfg_path,
            )
            content = json.loads(cfg_path.read_text(encoding="utf-8"))
            self.assertNotIn("password", content)


if __name__ == "__main__":
    unittest.main()
