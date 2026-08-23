<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:2563EB,100:16181D&height=200&section=header&text=AutoConnect&fontSize=60&fontColor=ffffff&animation=fadeIn&fontAlignY=38&desc=Set%20it%20once.%20Never%20touch%20the%20captive%20portal%20again.&descAlignY=58&descSize=18" width="100%"/>

<a href="https://github.com/vaibhcodes/AutoConnect/releases">
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&size=20&duration=2500&pause=900&color=2563EB&center=true&vCenter=true&width=600&lines=Detects+the+Ethernet+link...;Checks+the+Sophos%2FCyberoam+portal...;Logs+in+automatically...;Confirms+real+internet+access...;You+never+open+a+login+page+again." alt="Typing SVG" />
</a>

<br/>

[![Repository](https://img.shields.io/badge/repo-vaibhcodes%2FAutoConnect-2563EB?style=for-the-badge&logo=github&logoColor=white&labelColor=16181D)](https://github.com/vaibhcodes/AutoConnect)
[![Release](https://img.shields.io/badge/release-v1.0.0-2563EB?style=for-the-badge&labelColor=16181D)](https://github.com/vaibhcodes/AutoConnect/releases)
[![Python](https://img.shields.io/badge/python-3.10%2B-2563EB?style=for-the-badge&logo=python&logoColor=white&labelColor=16181D)](#-run-from-source)
<br/>
[![Platforms](https://img.shields.io/badge/platforms-windows%20%7C%20macos%20%7C%20linux-16181D?style=for-the-badge&labelColor=16181D)](#-downloads)
[![License](https://img.shields.io/badge/license-see%20repo-98A2B3?style=for-the-badge&labelColor=16181D)](#)

<p>
📂 <a href="https://github.com/vaibhcodes/AutoConnect"><b>github.com/vaibhcodes/AutoConnect</b></a>
&nbsp;·&nbsp;
🏷️ Current release: <a href="https://github.com/vaibhcodes/AutoConnect/releases"><b>v1.0.0</b></a>
</p>

</div>

<br/>

> **AutoConnect** is a small background agent for networks stuck behind a Sophos or
> Cyberoam captive portal. It watches your Ethernet link, tells the difference
> between *"portal reachable"*, *"portal session alive"*, and *"internet actually
> works"* — then logs you back in the moment it's needed, without you lifting a
> finger.

<br/>

<div align="center">
<img src="https://capsule-render.vercel.app/api?type=rect&color=0:16181D,100:16181D&height=3&width=1000" width="100%"/>
</div>

## 🧭 Jump to

<div align="center">

[`Why`](#-why-autoconnect) · [`Downloads`](#-downloads) · [`Quick start`](#-quick-start) · [`How it thinks`](#-how-it-thinks) · [`Dashboard`](#-dashboard--tray) · [`Speed test`](#-built-in-speed-test) · [`CLI`](#-command-line) · [`Security`](#-security-model) · [`Dev`](#-run-from-source) · [`Troubleshooting`](#-troubleshooting)

</div>

<br/>

## 💡 Why AutoConnect

Most captive-portal networks share the same annoyance: the session silently
expires, and you don't find out until a page fails to load. AutoConnect closes
that gap.

<table>
<tr>
<td width="33%" valign="top">

### 🔌 Notices instantly
Watches the physical Ethernet link and the portal's reachability separately —
no guesswork about *what* actually broke.

</td>
<td width="33%" valign="top">

### 🔐 Logs back in for you
Restores the authenticated session and sends portal keep-alives, only when a
login is actually required.

</td>
<td width="33%" valign="top">

### 🚦 Tells you the truth
A live dashboard, tray/menu-bar icon, and CLI all report the *same* atomic
status — Ethernet, portal, and internet, reported separately.

</td>
</tr>
</table>

<br/>

## 📦 Downloads

<div align="center">

| Platform | Architecture | Get it |
|:--:|:--:|:--:|
| 🪟 Windows | x86-64 | [**Download AutoConnect for Windows**](https://github.com/vaibhcodes/AutoConnect/releases/latest/download/AutoConnect-Setup.exe) |
| 🍎 macOS | Apple silicon | [**Download AutoConnect for macOS ARM64**](https://github.com/vaibhcodes/AutoConnect/releases/latest/download/AutoConnect-macOS-arm64.pkg) |
| 🍎 macOS | Intel | [**Download AutoConnect for macOS Intel**](https://github.com/vaibhcodes/AutoConnect/releases/latest/download/AutoConnect-macOS-x86_64.pkg) |
| 🐧 Linux | Any | [Run from source](#-run-from-source) |

</div>

> [!IMPORTANT]
> Installers built from this repository aren't signed with a Windows or Apple
> Developer ID yet. Windows may flag an unknown publisher, and macOS will ask
> you to approve the app once under **System Settings → Privacy & Security →
> Open Anyway**. Every in-app update is still SHA-256 verified before it runs.

<br/>

## ⚡ Quick start

```
1. Download the installer for your OS
2. Run it
3. Enter your portal username/roll number + password
4. Confirm the portal address (auto-detected in most cases)
5. Click "Test Connection"
6. Save & install — AutoConnect now starts quietly at every login
```

That's it. The dashboard only shows the setup screen once; after that, it
opens straight to live status.

<br/>

## 🧠 How it thinks

AutoConnect never logs in blindly — every cycle runs the same conservative
decision chain before touching the portal:

```
   Ethernet up? ──no──▶ report "disconnected", wait
       │ yes
       ▼
   Portal reachable? ──no──▶ report "portal unreachable", wait
       │ yes
       ▼
   Session already valid OR internet already works? ──yes──▶ stay idle
       │ no
       ▼
   Log in, then verify — publish one atomic status snapshot
```

A confirmed portal session is always shown as **Connected**, even if a public
probe is blocked or inconclusive — so a working background login never *looks*
broken.

<br/>

## 🖥️ Dashboard & tray

<table>
<tr><td width="50%" valign="top">

**Overview** — live Ethernet / portal / internet status, agent + startup
health, one-click *Check now*.

**Settings** — credentials, portal address, interface override, check
interval, retry backoff.

**Speed Test** — see below ↓

**Diagnostics** — sanitized status snapshot and recent logs, ready to paste
into a bug report. Never includes your password.

</td><td width="50%" valign="top">

From the **Windows tray** or **macOS menu bar**:

- ✅ current status at a glance
- 🔁 check & log in now
- ⏸️ pause / resume monitoring
- ⬆️ check for updates
- ⚙️ settings & diagnostics
- 📄 open logs
- 🚪 quit until next login

</td></tr>
</table>

<br/>

## 📶 Built-in speed test

AutoConnect can tell you the portal is *connected* — but "connected" and
"fast" aren't the same thing. The **Speed Test** tab downloads a short sample
and reports:

- **Download speed** (Mbps)
- **Latency** (time to first byte, ms)
- **Last tested** time

No separate site, no browser tab — one click, right next to the rest of your
connection status.

<br/>

## ⌨️ Command line

<details>
<summary><b>Expand for the full CLI reference</b></summary>

<br/>

POSIX: `./install.sh <command>` · Windows: `install.cmd <command>`

| Command | What it does |
|---|---|
| `setup` | Open credentials and connection settings |
| `run` | Run the monitor interactively |
| `run --once` | Perform one connection-and-login cycle |
| `check` | Ask the running agent to check immediately |
| `status` | Show live state and recent logs |
| `doctor` | Validate config, credential vault, startup, and interfaces |
| `open-logs` | Open the log location |
| `install` | Install or repair login-time monitoring |
| `uninstall` | Remove login-time monitoring — settings and credentials stay |

```sh
./install.sh doctor
./install.sh status
```

</details>

<br/>

## 🔒 Security model

<details>
<summary><b>Expand for storage and verification details</b></summary>

<br/>

| Data | Where it lives |
|---|---|
| Password | OS credential vault (Credential Manager / Keychain / Secret Service) |
| Username & connection settings | Per-user `WiFiAgent/config.json` |
| Runtime status | Per-user `WiFiAgent/status.json` |
| Logs | Per-user `WiFiAgent/agent.log`, rotated |
| Verified update installers | Per-user `WiFiAgent/updates/` |

> The on-disk folder is still named `WiFiAgent` for compatibility with
> existing installs — only the app's display name changed to **AutoConnect**.

- Passwords are **never** written to config, status, diagnostics, or logs.
- Portal responses are sanitized before logging.
- Public connectivity checks reject captive-portal redirects and keep normal
  TLS verification; relaxed TLS applies **only** to the configured portal,
  and only if you enable it.
- Updates must come from a trusted GitHub HTTPS URL and match a published
  SHA-256 digest before the installer ever runs. Partial/failed downloads are
  deleted, never executed.
- AutoConnect starts **after** login, not at pre-login boot — OS credential
  vaults usually aren't unlocked that early anyway.

</details>

<br/>

## 🛠️ Run from source

<details>
<summary><b>Expand for setup, tests, and build instructions</b></summary>

<br/>

**Requirements:** Python 3.10+, an unlocked OS credential vault, and
`python3-tk` on Linux distros that split Tk out separately.

```sh
# macOS / Linux
./install.sh

# Windows
.\install.ps1
```

**Run tests** (no runtime deps needed):

```sh
python -m unittest discover -s tests -v
```

**Lint** (same version as CI):

```sh
python -m pip install ruff==0.15.17
ruff check wifi_agent.py install.py packaging/generate_assets.py tests/test_wifi_agent.py
```

**Build native installers** (must run on the target OS — no cross-compiling):

```sh
python -m pip install -r requirements.txt -r packaging/requirements-build.txt

# Windows (needs Inno Setup 6/7)
.\packaging\windows\build-installer.ps1

# macOS
./packaging/macos/build-installer.sh
```

Outputs land in `build/windows/installer` and `build/macos/installer`. Every
native build runs the frozen app's runtime self-test before packaging.

</details>

<br/>

## 🧩 Troubleshooting

| Symptom | Try this |
|---|---|
| macOS blocks the app | **System Settings → Privacy & Security → Open Anyway**, then relaunch |
| Windows flags "unknown publisher" | Confirm the download came from this repo's Releases page |
| No Ethernet interface detected | Plug in, hit **Refresh**, or pick the adapter manually in Settings |
| Portal reachable but not connected | Re-enter credentials → **Save** → **Check Now** |
| Portal connected, internet unavailable | Session is valid — check **Diagnostics** for upstream/probe issues |
| Update verification fails | Retry; the rejected file is never executed and is cleaned up |
| Agent not running | **Install / repair**, or run `doctor` from the CLI |

<br/>

<div align="center">
<img src="https://capsule-render.vercel.app/api?type=waving&color=0:16181D,100:2563EB&height=120&section=footer" width="100%"/>

Built for wired networks that just want to work. ⭐ if it saved you a login screen.

</div>
