# Changelog

## 1.1.7 — 2027-01-01

### Highlights

- Fixed cross-platform CI test execution for Windows Ethernet adapter-name detection on Ubuntu runners.
- Ships all `1.1.6` features: silent 5-minute auto re-login (`relogin_interval_seconds = 300`), dedicated **Save ID & Password** + sticky **Save & Auto-Login** footer, 5-second Windows logon startup delay, and all-port Ethernet auto-detection.

## 1.1.6 — 2027-01-01

### Highlights

- Added configurable automatic portal re-login (`relogin_interval_seconds`, default **5 minutes / 300s**) so authorized sessions refresh proactively before expiring during gaming or normal usage, with safe backoff on failure and immediate re-login on disconnect or sleep/resume.
- Added a dedicated **Account (Save ID & Password)** + **Auto-Login & Schedule** layout with a sticky **Test / Save / Save & Auto-Login** footer in **Connection**, plus a direct **Save ID & Password** CTA on **Home** when unconfigured.
- Added a 5-second logon trigger delay (`<Delay>PT5S</Delay>`) to Windows Scheduled Task startup so Credential Manager and Ethernet drivers are ready immediately after boot.
- Hardened Ethernet auto-detection (`detect_all_ethernet_ports()`) to scan all built-in, USB-C, and dock Ethernet ports while excluding virtual/VPN adapters (`vEthernet`, `Hyper-V`, `VMware`, `VirtualBox`, `ZeroTier`, `WireGuard`, `Npcap`, `Hamachi`, `Radmin`, `Wintun`).

## 1.1.5 — 2026-12-31

### Highlights

- Fixed frozen `keyring` loading by keeping stdlib `tarfile` (imported by `jaraco.context`).
- Reduced packaged app and installer footprint by removing the built-in Speed Test analyzer, excluding unused stdlib/Pillow modules, pruning unused Tcl/Tk data, bundling only the target OS icon, and enabling maximum installer compression (`lzma2/ultra64` on Windows, `zlib-level=9` DMG on macOS).
- Redesigned the desktop UI into a compact `720 × 520` window with a slim `172px` sidebar, 4 nav items (**Home**, **Connection**, **Diagnostics**, **Preferences**), and a clean centered **Home** status view keeping the `#131B2B` / `#2F4A63` / `#5B91A3` / `#CFEAE0` theme.

## 1.1.4 — 2026-12-31

### Highlights

- Restored full `keyring.backends` bundling for reliable Windows/macOS credential vault initialization and fixed Windows `build-installer.ps1` to synchronously verify the `self-test` exit code.
- Reduced packaged app and installer footprint by removing the built-in Speed Test analyzer, excluding unused stdlib/Pillow modules, pruning unused Tcl/Tk data, bundling only the target OS icon, and enabling maximum installer compression (`lzma2/ultra64` on Windows, `zlib-level=9` DMG on macOS).
- Redesigned the desktop UI into a compact `720 × 520` window with a slim `172px` sidebar, 4 nav items (**Home**, **Connection**, **Diagnostics**, **Preferences**), and a clean centered **Home** status view keeping the `#131B2B` / `#2F4A63` / `#5B91A3` / `#CFEAE0` theme.

## 1.1.3 — 2026-12-31

### Highlights

- Reduced packaged app and installer footprint by removing the built-in Speed Test analyzer, scoping keyring bundling to the host OS backend, excluding unused stdlib/Pillow modules, pruning unused Tcl/Tk data, bundling only the target OS icon, and enabling maximum installer compression (`lzma2/ultra64` on Windows, `zlib-level=9` DMG on macOS).
- Redesigned the desktop UI into a compact `720 × 520` window with a slim `172px` sidebar, 4 nav items (**Home**, **Connection**, **Diagnostics**, **Preferences**), and a clean centered **Home** status view keeping the `#131B2B` / `#2F4A63` / `#5B91A3` / `#CFEAE0` theme.
- Added host OS keyring backend verification to the packaged `self-test`.

## 1.0.0 — 2026-08-23

### Highlights

- Renamed the project from WiFi Agent to **AutoConnect**. All user-facing
  text — window titles, tray/menu-bar labels, dialogs, and CLI `--version`
  output — now reads AutoConnect.
- Added a **Speed Test** tab to the dashboard: on-demand download speed and
  latency, measured against a public test endpoint, shown next to the rest
  of the connection status.
- Reskinned the desktop dashboard with a dark vertical navigation rail and a
  blue accent, replacing the previous horizontal-tab light theme.
- Repointed the in-app updater at this repository's GitHub Releases; it
  previously still queried the upstream WiFi Agent repository.
- Native installer output is now named `AutoConnect-<version>-...` instead of
  `WiFiAgent-<version>-...` for both Windows and macOS builds.

### Compatibility notes

- The on-disk data folder (`%APPDATA%\WiFiAgent`, `~/Library/Application
  Support/WiFiAgent`, `~/.config/WiFiAgent`) is unchanged, along with the
  credential-vault entry, scheduled task, and launchd/systemd unit names.
  Existing installs upgrade in place without losing saved credentials.

## 1.3.0 — 2026-08-22

### Highlights

- Added an in-app updater for native Windows and macOS installations.
- Added quiet update checks on dashboard launch plus explicit update actions in
  the dashboard and notification-area/menu-bar menu.
- Selects the correct Windows x64, Apple silicon, or Intel Mac installer from
  the latest stable GitHub Release.
- Restricts release metadata and downloads to trusted GitHub HTTPS URLs, caps
  download size, and requires SHA-256 digest verification before installation.
- Preserves portal credentials, connection settings, and login-time startup
  state during updates.
- Restarts the Windows tray process after a silent update and uses the native
  macOS administrator authorization prompt for package installation.

## 1.2.0 — 2026-08-22

### Highlights

- Added a first-run setup flow that collects portal credentials and completes
  login-time installation before revealing the management dashboard.
- Made the Windows connection settings vertically scrollable so Test
  Connection, Save, and installation controls remain accessible in compact or
  non-maximized windows.
- Added authenticated portal-session tracking. A confirmed Sophos/Cyberoam
  session now remains visibly connected when a public connectivity probe is
  blocked or inconclusive.
- Fixed macOS package post-install launching by opening the installed app bundle
  by filesystem path.
- Added native frozen-application startup self-tests to both Windows and macOS
  builders to prevent broken installers from being published.
- Changed installer automation so manual and tagged builds publish `.exe`,
  `.pkg`, and `.dmg` files as direct GitHub Release downloads.

### Packaging

- Windows: per-user x64 setup executable.
- macOS Apple silicon: PKG and DMG installers.
- macOS Intel: PKG and DMG installers.
- Version metadata updated to 1.2.0 throughout the application and installers.

### Validation

- 25 regression tests pass.
- Ruff, Python compilation, shell syntax, workflow YAML, and Tk interface smoke
  checks pass.

### Signing note

The repository currently has no Apple Developer ID or Windows signing secrets
configured. CI can therefore produce the release installers, but Windows may
show an unknown-publisher warning and macOS may require **Open Anyway** from
Privacy & Security. Configure the secrets documented in the README to enable
trusted signing and Apple notarization on a future rebuild.

## 1.1.0 — 2026-08-21

- Added native Windows and macOS packaging, tray/menu-bar management, signing
  hooks, and automated installer builds.

## 1.0.0 — 2026-08-21

- Initial WiFi Agent release.
