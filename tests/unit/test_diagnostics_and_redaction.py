from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from autoconnect.diagnostics import (
    build_diagnostics_bundle,
    build_troubleshooting_items,
    filter_log_entries,
    format_diagnostics,
    parse_log_entries,
    tail_log_lines,
)
from autoconnect.redaction import redact_sensitive


class DiagnosticsAndRedactionTests(unittest.TestCase):
    def test_redact_sensitive_masks_secrets_tokens_queries_and_usernames(self) -> None:
        raw = (
            "Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.abc.def\n"
            "GET https://alice:mysecret@portal.example/login?password=pw123&token=tok999\n"
            "Path C:\\Users\\alice\\AppData\\Roaming\\WiFiAgent\\config.json\n"
            "Mac /Users/bob/Library/Application Support/WiFiAgent\n"
            "Linux /home/carol/.config/WiFiAgent\n"
        )
        cleaned = redact_sensitive(raw, secrets=("mysecret",))
        for secret in ("eyJhbGciOiJIUzI1NiJ9", "mysecret", "pw123", "tok999", "Users\\alice", "/Users/bob", "/home/carol"):
            self.assertNotIn(secret, cleaned)
        self.assertIn("[redacted]", cleaned)
        self.assertIn("<USER>", cleaned)

    def test_bounded_tail_reads_large_file_from_eof(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            lg = Path(directory) / "big.log"
            # Write ~200 KB log (> 128 KB default tail window)
            lines = [f"2026-12-31 12:00:00 | INFO | entry-{i:05d} " + ("x" * 60) for i in range(2500)]
            lg.write_text("\n".join(lines) + "\n", encoding="utf-8")
            tail = tail_log_lines(lg, max_lines=5, max_bytes=8192)
            self.assertEqual(len(tail), 5)
            self.assertIn("entry-02499", tail[-1])

    def test_tail_log_lines_handles_missing_file(self) -> None:
        self.assertEqual(tail_log_lines(Path("/nonexistent/does-not-exist.log")), [])

    def test_parse_and_filter_log_entries(self) -> None:
        raw = [
            "2026-12-31 12:00:00 | INFO | Portal login accepted: ACK",
            "2026-12-31 12:00:05 | WARNING | Ethernet disconnected",
            "2026-12-31 12:00:10 | ERROR | Configuration/credential problem: missing",
        ]
        entries = parse_log_entries(raw)
        self.assertEqual(len(entries), 3)
        self.assertEqual(entries[0].category, "Portal")
        self.assertEqual(len(filter_log_entries(entries, severity="ERROR")), 1)
        self.assertEqual(len(filter_log_entries(entries, query="ethernet")), 1)

    def test_troubleshooting_items_cover_failure_conditions(self) -> None:
        items = build_troubleshooting_items(
            {
                "ethernet_connected": False,
                "portal_port_open": False,
                "message": "SSL certificate verification failed; update failed",
            },
            startup_installed=False,
            vault_status="Unavailable: locked",
            config_valid=False,
            running=False,
        )
        issues = {i.issue for i in items}
        self.assertIn("Monitoring process unavailable", issues)
        self.assertIn("Startup registration disabled", issues)
        self.assertIn("Missing or invalid credentials", issues)
        self.assertIn("Credential vault locked or unavailable", issues)
        self.assertIn("Ethernet disconnected", issues)
        self.assertIn("Configured portal unreachable", issues)
        self.assertIn("Certificate trust error", issues)
        self.assertIn("Update check or download failed", issues)

    def test_format_diagnostics_uses_autoconnect_heading(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            lg = Path(directory) / "agent.log"
            lg.write_text("2026-12-31 12:00:00 | INFO | Portal ok\n", encoding="utf-8")
            report = format_diagnostics({"state": "INTERNET_AVAILABLE"}, startup_installed=True, lg_path=lg)
            self.assertTrue(report.startswith("AutoConnect Diagnostics"))
            self.assertNotIn("WIFI AGENT DIAGNOSTICS", report)

    def test_build_diagnostics_bundle_handles_malformed_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            lg = Path(directory) / "agent.log"
            bundle = build_diagnostics_bundle(None, startup_installed=False, running=False, lg_path=lg)
            self.assertEqual(bundle.system_health["Agent status"], "Stopped")
            self.assertEqual(bundle.connection_health["Ethernet status"], "Not checked")
            self.assertTrue(bundle.troubleshooting)


if __name__ == "__main__":
    unittest.main()
