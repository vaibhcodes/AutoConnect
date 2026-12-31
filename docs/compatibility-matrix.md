# AutoConnect Cross-Platform Compatibility Matrix

- **Last updated:** 2026-12-31 (Phase 13)
- **Verification environment:** Windows (PowerShell 5.1), Python 3.11.9. No physical macOS or Linux devices were used during this phase.

Legend:
- **Verified** — directly executed and passed in this environment.
- **Tested through mocks** — unit tested with mocked platform commands/APIs.
- **Requires physical device verification** — code implemented; must be verified on real target hardware/OS.
- **Unsupported** — intentionally not supported on this platform.

## Windows (10 / 11, x64)

| Capability | Status | Notes |
|---|---|---|
| Core Python package & CLI (`python -m autoconnect`) | Verified | All subcommands verified locally. |
| Single-instance named mutex (`Local\WiFiAgent.Monitor` / `Local\WiFiAgent.UI`) | Verified | Real Windows mutex test passes. |
| Credential Manager integration (`keyring`) | Tested through mocks | `keyring` package not installed in global baseline Python env. |
| Scheduled Task install/uninstall & post-verification | Tested through mocks | Mocked `schtasks` XML generation and verification checks pass. |
| High-DPI awareness (Per-Monitor v2 fallback chain) | Requires physical device verification | `SetProcessDpiAwarenessContext(-4)` + `(2)`/`(1)` implemented; requires visual check at 100–200%. |
| Notification-area tray icon (`pystray` + `Pillow`) | Requires physical device verification | `pystray`/`Pillow` not installed globally; logic/state mapping unit tested. |
| Paths with spaces & non-ASCII usernames | Tested through mocks | XML escaping and `subprocess.list2cmdline` verified; installer test needs real device. |
| PyInstaller + Inno Setup installer upgrade | Requires physical device verification | Scripts updated for `autoconnect/` + `assets/`; requires CI/Inno Setup build. |

## macOS (Apple Silicon & Intel)

| Capability | Status | Notes |
|---|---|---|
| LaunchAgent plist generation & `/Volumes/` guard | Tested through mocks | Unit tests pass with mocked `os.getuid` and `subprocess.run`. |
| Apple Silicon (`arm64`) & Intel (`x86_64`) asset selection | Tested through mocks | Asset naming & updater tests pass. |
| Keychain integration (`keyring`) | Requires physical device verification | Uses OS Keychain under `WiFi Agent`. |
| Menu-bar application (`pystray`), Retina & shortcuts (`Cmd-S/W/,`) | Requires physical device verification | Must be verified on physical macOS hardware. |
| Resizable window & Light/Dark appearance | Requires physical device verification | Fixed non-resizable macOS window replaced in Phase 06. |
| Code signing & notarization | Requires physical device verification | Optional signing env vars present; no Developer ID secret configured yet. |

## Linux

| Capability | Status | Notes |
|---|---|---|
| CLI-only operation without display | Verified by architecture | `run`, `status`, `check`, `doctor`, `install`, `uninstall` require no display. |
| `systemd --user` service generation & quoting | Tested through mocks | `systemd_quote()` tested; requires Linux runner for `systemctl`. |
| Secret Service keyring integration | Requires physical device verification | Requires unlocked Secret Service daemon on target distro. |
| `/sys/class/net` interface fallback | Requires physical device verification | Implemented in `platform_services/linux.py`. |
| Desktop system tray | Unsupported | Explicitly unsupported on Linux; CLI/dashboard used instead. |
| Automatic binary updates | Unsupported | Native auto-updater is Windows and macOS only. |
