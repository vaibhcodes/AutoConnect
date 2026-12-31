# AutoConnect Release Policy & Version Lineage

## Canonical Version
- **Current application version:** `1.0.0` (defined in `autoconnect/constants.py`, mirrored in `pyproject.toml` and `packaging/windows/WiFiAgent.iss`).
- **Historical release notes:** `.github/release-notes/v1.2.0.md` and `v1.3.0.md` are retained as historical archive records from the upstream **WiFi Agent** project prior to its rename to **AutoConnect v1.0.0**. They are not AutoConnect releases.

## Stable Release Requirements
A stable release may be published via `.github/workflows/release.yml` only when **all** of the following succeed:
1. Automated test suite passes across supported platforms.
2. Strict Ruff lint check passes (zero `|| true` suppression).
3. Packaged application `self-test` passes on every target OS.
4. All advertised platform installers exist (Windows x64 `.exe`, macOS ARM64 `.pkg`/`.dmg`, macOS Intel `.pkg`/`.dmg`).
5. Valid semantic version (`MAJOR.MINOR.PATCH`).
6. `SHA256SUMS.txt` checksums generated and published alongside assets.
7. Matching `.github/release-notes/v<VERSION>.md` exists.
8. Explicit authorization (new tag push or manual `workflow_dispatch`; existing releases cannot be overwritten unless `allow_overwrite=true`).

## Permissions & Signing Status
- Workflows use least-privilege permissions (`contents: read` globally, `contents: write` scoped only to the final `release` job).
- Windows Authenticode and Apple Developer ID / notarization hooks are implemented in packaging scripts, but no signing certificates are configured in this repository yet. Installers must **not** be described as officially signed or notarized until signing succeeds in CI.
