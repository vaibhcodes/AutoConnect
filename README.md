# AutoConnect

**Reliable Ethernet connectivity monitoring and authorized captive portal session management.**

AutoConnect is a cross-platform desktop utility for wired networks protected by a Sophos or Cyberoam captive portal. It monitors physical Ethernet availability, portal reachability, authorized session status, and internet connectivity as independent signals, and re-authenticates only when required.

## Downloads

| Platform | Architecture | Source |
|---|---|---|
| Windows | x64 | [Releases](https://github.com/vaibhcodes/AutoConnect/releases) (`AutoConnect-Setup.exe`) |
| macOS | Apple Silicon (`arm64`) | [Releases](https://github.com/vaibhcodes/AutoConnect/releases) (`AutoConnect-macOS-arm64.pkg` / `.dmg`) |
| macOS | Intel (`x86_64`) | [Releases](https://github.com/vaibhcodes/AutoConnect/releases) (`AutoConnect-macOS-x86_64.pkg` / `.dmg`) |
| Linux | Source / CLI | See [Source Installation](#source-installation) |

> Native installers are not currently signed with a Windows Authenticode certificate or Apple Developer ID. See [docs/release-policy.md](docs/release-policy.md).

## Key Capabilities

- **Explicit 14-state monitoring engine** separating Ethernet link, configured adapter, portal reachability, authorized session state, internet connectivity, and agent health.
- **Verified HTTPS by default** (`schema_version = 2`) with explicit PEM CA bundle support and refusal to submit passwords over unprotected `http://`.
- **Recoverable credential transactions** backed by the OS credential vault (`keyring`) with rollback on failed configuration writes.
- **Bounded background `TaskManager`** keeping the Tkinter UI responsive with operation-specific loading states and clean shutdown.
- **Light, Dark, and System themes** with verified WCAG AA contrast ratios and a clean left navigation sidebar.
- **Guided 3-step onboarding** decoupling account setup from optional login-time startup.
- **Accurate on-demand speed test** measuring 1-byte HTTP time-to-first-byte (TTFB) separately from post-TTFB download throughput, with cooperative cancellation and enforced byte limits.
- **Structured diagnostics** with bounded EOF log tailing, search/severity filtering, contextual troubleshooting, and centralized secret/path redaction.
- **Verified in-app updates** restricted to trusted GitHub HTTPS URLs/redirects with pre-execution SHA-256 re-verification.

## Supported Platforms

See the full evidence-based [docs/compatibility-matrix.md](docs/compatibility-matrix.md).

- **Windows 10/11 (x64):** Dashboard, Task Scheduler startup, Credential Manager, Per-Monitor v2 DPI awareness, notification-area tray icon.
- **macOS (arm64 / x86_64):** Dashboard, LaunchAgent startup, Keychain, menu-bar icon, native shortcuts (`Cmd-S`, `Cmd-W`, `Cmd-,`).
- **Linux:** Source installation, CLI-only operation, `systemd --user` service, Secret Service keyring. Desktop tray and binary auto-updates are **not** supported on Linux.

## Quick Start

1. Install AutoConnect from a native installer or run from source (`./install.sh` or `.\install.ps1`).
2. Follow the 3-step **Welcome → Connection → Verify & Finish** onboarding flow.
3. Configure your portal hostname, port, HTTPS certificate settings, and credentials.
4. Optionally enable automatic start at login.

## Application Architecture

Editable Mermaid sources live under [`docs/architecture/`](docs/architecture/).

```mermaid
flowchart TB
    UI["Desktop UI & Tray (autoconnect/ui)"] --> Tasks["Bounded TaskManager"]
    Tasks --> Core["Core Services (config, credentials, speedtest, diagnostics, updater)"]
    Tray["System Tray / Menu Bar"] --> Monitor["AgentMonitor (14-state machine)"]
    Monitor --> Portal["Sophos/Cyberoam Client"]
    Monitor --> State["Atomic State Snapshots"]
    Core --> Platform["Platform Services (Windows / macOS / Linux)"]
```

See:
- [docs/architecture/system-architecture.mmd](docs/architecture/system-architecture.mmd)
- [docs/architecture/connection-state-flow.mmd](docs/architecture/connection-state-flow.mmd)
- [docs/architecture/lifecycle.mmd](docs/architecture/lifecycle.mmd)

## Speed Test Methodology

- User-initiated only (never runs in the background).
- Reads 1 initial byte to measure **HTTP time-to-first-byte (TTFB)** — explicitly not ICMP ping.
- Computes download throughput (Mbps) strictly over bytes transferred after TTFB.
- Enforces configurable sample sizes (`5 MB`, `10 MB`, `25 MB`), connection timeout, overall deadline, and cooperative cancellation.
- Rejects HTML captive-portal redirects, empty responses, and truncated transfers.

## Privacy & Credential Handling

See [docs/security.md](docs/security.md) for full details.

- Passwords are stored only in the OS credential vault under the preserved service identifier `WiFi Agent`.
- Persisted app data remains under `WiFiAgent` for seamless upgrade compatibility.
- Centralized redaction strips passwords, Bearer tokens, URL credentials, sensitive query parameters, and home-directory usernames from logs and diagnostics exports.

## CLI Reference

Invoke via `python -m autoconnect <command>` (or `./install.sh <command>` / `install.cmd <command>`):

| Command | Description |
|---|---|
| `setup [--pane <name>] [--preview]` | Open dashboard (`overview`, `connection`, `speedtest`, `diagnostics`, `preferences`) or fixture preview mode |
| `run [--once]` | Run background monitor interactively or for a single cycle |
| `tray` | Run the Windows notification-area or macOS menu-bar manager |
| `check` | Request an immediate connectivity check from the running agent |
| `install` / `uninstall` | Install or remove the per-user login startup service |
| `status [--json] [--logs N]` | Display effective state, freshness, and recent log entries |
| `doctor` | Validate config, credential vault, startup, and interfaces |
| `open-logs` | Open the log file location |

## Source Installation & Development Setup

Requires Python **3.10+**.

```bash
# macOS / Linux
./install.sh

# Windows PowerShell
.\install.ps1
```

Install optional runtime/dev tools for local development:

```bash
python -m pip install -r requirements.txt -r packaging/requirements-build.txt
```

## Testing

```bash
# Run full unit, integration, and headless UI smoke suite
python -m unittest discover -s tests -v

# Run repeatable mocked performance benchmark
python scripts/benchmark.py
```

Linting and coverage configuration are centralized in [pyproject.toml](pyproject.toml).

## Troubleshooting

- **Stale status shown:** Open **Diagnostics** or run `python -m autoconnect doctor`.
- **Certificate verification error:** Obtain your administrator's PEM CA certificate and set **Connection → Certificate trust → CA bundle (PEM)**.
- **Portal reachable but internet inconclusive:** The portal session is authenticated; public connectivity probes may be blocked on your network.
- **Missing startup registration:** Toggle **Start AutoConnect automatically at login** in **Preferences**, or click **Start / repair agent** on **Overview**.

## Known Limitations

- Native Windows/macOS code signing and notarization certificates are not currently configured.
- Linux desktop tray and automatic binary updates are not implemented.
- Screenshots and demo video assets are documented in [docs/assets/README.md](docs/assets/README.md) and pending capture on an interactive desktop with capture tooling.

## Contributing

1. Inspect existing implementations and documentation under `docs/`.
2. Preserve backward compatibility with `WiFiAgent` data directories and `WiFi Agent` keyring entries.
3. Add regression tests for every bug fix or behavior change.
4. Ensure `python -m unittest discover -s tests` passes before opening a pull request.

## License

No license file is currently present in this repository.
