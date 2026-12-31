# Security Policy

## Credential & Data Protection

- Portal passwords are stored exclusively in the operating-system credential vault via `keyring` (Windows Credential Manager, macOS Keychain, or Linux Secret Service) under the preserved service identifier `WiFi Agent`.
- Passwords are never written to `config.json`, `status.json`, `ui-state.json`, logs, diagnostics exports, or temporary files.
- New configurations (`schema_version = 2`) default to **verified HTTPS** (`allow_self_signed_portal = false`) with optional PEM CA bundle support.
- `PortalClient.login()` refuses to submit credentials over unprotected `http://`.
- Update downloads are restricted to trusted GitHub HTTPS URLs/redirects and require SHA-256 verification before execution.
- See [docs/security.md](docs/security.md) for full details and CA certificate migration guidance.

## Reporting a Vulnerability

Do **not** open a public GitHub issue containing real credentials, tokens, or sensitive network details.

Instead, use GitHub's **Private Vulnerability Reporting** feature on this repository or contact the repository maintainer directly with:
- A concise description of the issue and affected component.
- Steps to reproduce using non-sensitive test data.
- Suggested remediation if known.

## Signing Status

Windows Authenticode and Apple Developer ID signing certificates are not currently configured in this repository. Do not treat installer hashes alone as publisher identity verification.
