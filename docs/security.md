# AutoConnect Security Model & Migration Guide

## Credential Storage
- Passwords are stored exclusively in the operating-system credential vault via `keyring` under the preserved service identifier `WiFi Agent`.
- Passwords are never written to `config.json`, `status.json`, `ui-state.json`, logs, diagnostics exports, temporary files, or clipboard text.
- Saving settings uses a recoverable transaction (`save_settings_transaction`):
  1. Validates all configuration values (including schema, ranges, booleans, and optional CA bundle).
  2. Verifies credential vault availability.
  3. Preserves the previous configuration in `config.json.bak`.
  4. Saves the new password to the vault (never deleting the old username's password beforehand).
  5. Atomically commits `config.json` with an optimistic `config_revision` conflict check.
  6. Rolls back the credential mutation if config persistence fails.
  7. Deletes the obsolete old-username credential only after commit succeeds.
- Standalone credential deletion (`delete_credentials`) requires explicit confirmation (`confirmed=True`).

## HTTPS & Certificate Verification
- **Default for new configurations (schema v2):** `allow_self_signed_portal = false` (full TLS hostname and certificate verification enabled).
- **Unprotected HTTP blocked for logins:** `PortalClient.login()` refuses to submit passwords over `http://`. Switch Portal Protocol to `https` before logging in.
- **Public connectivity probes and updates:** Always enforce standard verified TLS and never inherit portal certificate settings.

### Migration Guidance for Existing / Campus Portals
1. **Recommended (institution-issued CA):** Obtain your network administrator's root/intermediate CA certificate in PEM format (`.pem`/`.crt`), and enter its path in **Settings → Portal → CA bundle (PEM)**. Leave *"Allow self-signed portal certificate"* unchecked. AutoConnect loads that CA strictly for `PortalClient` without modifying system-wide trust stores.
2. **Legacy configurations (schema v1 → v2):** Existing saved configurations that explicitly contain `"allow_self_signed_portal": true` are migrated with that preference preserved so upgrades do not silently break access. New configurations default to `false`.

## File Persistence & Privacy
- Configuration and runtime state files are written atomically using unique sibling temporary files (`tempfile.mkstemp`), `fsync`, per-path thread locking, and POSIX mode `0o600`.
- `config.json.bak` stores the previous valid configuration prior to overwrite for manual or automated recovery (`recover_config_from_backup`).
- Logs, diagnostics exports, and error messages pass through `redact_secrets()` to strip known passwords and embedded URL credentials (`scheme://user:pass@host`).
