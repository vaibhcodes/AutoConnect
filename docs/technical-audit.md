# AutoConnect — Technical and Architectural Audit (Phase 01 Baseline)

- **Repository:** `https://github.com/vaibhcodes/AutoConnect`
- **Commit audited:** `e1d4c2e` (`Fix macOS runners and allow partial platform releases`)
- **Audit date:** 2026-12-31
- **Audit environment:** Windows (PowerShell 5.1), Python 3.11.9 (stdlib + `pip 24.0` + `setuptools 65.5.0` only; `keyring`, `psutil`, `pystray`, `Pillow`, and `ruff` not installed globally)
- **Scope:** Read-only audit of all source, installer, packaging, CI, test, and documentation files. No application functionality was modified. No real credentials or real captive portals were used.

---

## 1. Repository Inventory & Monolith Overview

| File | Lines / Bytes | Role |
|---|---:|---|
| `wifi_agent.py` | 2,380 lines (106,059 B) | Monolithic application: config, keyring, networking, Sophos/Cyberoam client, monitor loop, single-instance lock, updater, startup registration, Tkinter GUI, tray/menu-bar, CLI |
| `install.py` | 61 lines | Private venv bootstrapper and command dispatcher |
| `install.cmd` | 4 lines | Windows cmd wrapper (`py -3 install.py %*`) |
| `install.ps1` | 13 lines | Windows PowerShell wrapper |
| `install.sh` | 4 lines | POSIX shell wrapper (`python3 install.py "$@"`) |
| `requirements.txt` | 4 lines | Runtime dependencies (`keyring`, `psutil`, `pystray`, `Pillow`) |
| `packaging/requirements-build.txt` | 2 lines | Build dependencies (`PyInstaller==6.22.2`, `Pillow>=10,<13`) |
| `packaging/generate_assets.py` | 109 lines | Generates `.ico`, `.icns`, Windows version info, `wifi_agent_build.py` |
| `packaging/windows/build-installer.ps1` | 100 lines | PyInstaller + self-test + Inno Setup + optional signing |
| `packaging/windows/WiFiAgent.iss` | 74 lines | Inno Setup 6/7 installer definition |
| `packaging/macos/build-installer.sh` | 104 lines | PyInstaller + ad-hoc/ID signing + self-test + `.pkg` + `.dmg` + optional notarization |
| `packaging/macos/scripts/preinstall` | 17 lines | Boots out existing `com.local.wifi-agent` LaunchAgent |
| `packaging/macos/scripts/postinstall` | 22 lines | Re-bootstraps LaunchAgent and opens `/Applications/AutoConnect.app --args setup` |
| `tests/test_wifi_agent.py` | 468 lines | 35 unit tests across Config, Update, Portal, Monitor, and Startup |
| `.github/workflows/build-installers.yml` | 316 lines | CI test + lint + Windows/macOS installer build + GitHub Release publish |
| `README.md` | 325 lines | User documentation and download links |
| `CHANGELOG.md` | 90 lines | Version history across WiFi Agent 1.0–1.3 and AutoConnect 1.0.0 |
| `.github/release-notes/v1.0.0.md` | 35 lines | AutoConnect 1.0.0 release notes |
| `.github/release-notes/v1.2.0.md` | 45 lines | WiFi Agent 1.2.0 release notes |
| `.github/release-notes/v1.3.0.md` | 36 lines | WiFi Agent 1.3.0 release notes |

---

## 2. Baseline Verification Results

### 2.1 Automated Unit Tests
Command executed:
```powershell
python -m unittest discover -s tests -v
```
Result: **`Ran 35 tests in 0.200s — FAILED (failures=1, errors=2, skipped=1)`** on Windows.

- `FAIL`: `StartupTests.test_frozen_application_commands_do_not_reference_source_script` — `Path("/Applications/WiFi Agent.app/Contents/MacOS/WiFi Agent")` resolves to `D:\Applications\...` on Windows (`wifi_agent.py:1141` / `tests/test_wifi_agent.py:397`).
- `ERROR`: `StartupTests.test_macos_install_at_login_rejects_app_running_from_disk_image` — `Path("/Volumes/...").resolve()` prepends `D:\` on Windows so `.startswith("/Volumes/")` is `False`; execution falls through to `get_password()` which raises `SystemExit` because `keyring` is absent (`wifi_agent.py:1224-1235`).
- `ERROR`: `StartupTests.test_macos_launch_agent_runs_menu_bar_and_stays_quit_after_clean_exit` — `os.getuid()` raises `AttributeError` on Windows (`wifi_agent.py:1299`).
- `SKIP`: `StartupTests.test_single_instance_lock_rejects_duplicate_monitor` — skipped on `win32`; Windows mutex path has zero automated test coverage.

### 2.2 Static Compilation & Linting
- `python -m py_compile wifi_agent.py install.py packaging/generate_assets.py tests/test_wifi_agent.py` — **exit code 0** (syntax valid).
- `ruff` — **not installed** in the local environment (`CommandNotFoundException`). CI runs `ruff check ... || true` (`.github/workflows/build-installers.yml:41-42`), so lint failures never fail builds.
- `flake8`, `mypy`, `pytest` — **not installed** in the local environment.

### 2.3 Isolated Reproductions Executed
All reproductions used `tempfile.TemporaryDirectory`, mocked `keyring`/`save_config`, and never contacted real networks or stored real credentials.

| Reproduction | Result | Confirmed? |
|---|---|---|
| Stale status after `AgentMonitor.run()` exits | `status.json` remained `online | Portal session connected; internet available` after `monitor.stop()` and `monitor.run()` returned. | **YES** |
| Concurrent `save_config()` writes | 4 threads x 40 writes produced **3 `PermissionError` failures** (`[WinError 32]` / `[Errno 13]`) due to shared `config.tmp` filename. | **YES** |
| Credential update followed by `save_config()` failure | `store_credentials("new_user", "new_pass", "old_user")` deleted `old_user` before `save_config()` raised `OSError("disk full")`; vault ended with `{'new_user': 'new_pass'}` orphaned and `old_user` permanently lost. | **YES** |
| `PortalClient._response_summary()` edge cases | Empty `<status>` with `<message>Welcome to Sophos</message>` returned `(True, 'Welcome to Sophos')`. `<status>ACK</status><message>Please login again</message>` returned `(True, 'ACK Please login again')`. | **YES** |
| Fixed `.tmp` suffix across atomic writers | Confirmed `True` in `save_config`, `write_status`, `save_ui_state`, and `request_external_check`. | **YES** |
| `APP_VERSION` vs `WiFiAgent.iss` default | `APP_VERSION = "1.0.0"` vs `WiFiAgent.iss` default `#define AppVersion "1.3.0"`. | **YES** |

---

## 3. Baseline Quality Scorecard

| Category | Score (0–5) | Evidence |
|---|---:|---|
| Architecture & Modularity | 1 / 5 | Single 2,380-line `wifi_agent.py` combines 10+ responsibilities; `show_setup_ui()` alone is ~920 lines (lines 1365–2282). |
| Configuration & Data Safety | 2 / 5 | Atomic rename exists and passwords are never written to JSON, but shared `.tmp` filenames cause concurrent write races and credential updates are non-transactional. |
| Security & Credential Handling | 3 / 5 | Uses OS keyring, sanitizes portal messages, rejects captive-portal redirects, validates GitHub HTTPS + SHA-256 on updates. However, `login()`/`keep_alive()` return raw `str(exc)` on failure, XML parser uses stdlib `ElementTree`, and self-signed TLS bypass is default `True`. |
| Monitoring & State Accuracy | 2 / 5 | Core decision chain is sound, but status stays stale after exit, `_response_summary()` has false-positive branches, and `online`-without-portal-session is indistinguishable from generic offline in some paths. |
| GUI Responsiveness & UX | 2 / 5 | Background worker helper exists (`run_background`), but `startup_is_installed()`, `refresh_interfaces()`, `save()`/`get_password()`, `refresh_diagnostics()`, `load_config()`, and `psutil.pid_exists()` run on the Tk main thread. Speed test hangs in `"Testing…"` on failure. Speed Test tab is not persisted. |
| Cross-Platform Reliability | 2 / 5 | 3 of 35 unit tests fail/error on Windows; macOS window is fixed-size non-resizable (`730x650`); `SetProcessDpiAwareness(1)` is system-aware only (not per-monitor v2); Linux has no tray and no auto-update. |
| Installer & Release Pipeline | 2 / 5 | Self-test and SHA-256 verification exist, but CI suppresses Ruff failures (`|| true`), publishes partial platform releases, lacks signing secrets, and `APP_VERSION` (`1.0.0`) conflicts with updater semantics against prior `v1.2.0`/`v1.3.0` tags. |
| Automated Test Coverage | 2 / 5 | 35 good unit tests cover happy paths and key invariants, but zero tests cover GUI logic, speed test, diagnostics, `save_config` concurrency, credential rollback, stale status on shutdown, Windows mutex, or `install.py`. |
| **Overall Baseline** | **2.0 / 5.0** | Solid foundation and clear security instincts, held back by monolithic structure, concurrency/state bugs, UI edge cases, and CI/test gaps. |

---

## 4. Audit of All 20 Technical Areas

| # | Area | Summary | Key Findings |
|---:|---|---|---|
| 1 | Application startup | `main()` dispatches CLI commands cleanly; frozen vs source command detection works except Windows path tests. `spawn_setup_window()` launches unbounded duplicate UI processes. | F-007, F-015, F-021 |
| 2 | Initial setup | `initial_setup_complete()` requires valid config, startup entry, and saved password. In `show_setup_ui()`, `install()` calls `save()` synchronously before `run_background(install_startup)`. | F-003, F-006, F-013 |
| 3 | Configuration loading | `load_config()` and `validate_config()` validate types, ranges, hostnames/IPs, and strip unknown keys including `password`. Corrupt JSON raises cleanly to UI repair dialog. | F-002, F-016 |
| 4 | OS credential storage | Uses `keyring` (`KEYRING_SERVICE = "WiFi Agent"`). `store_credentials()` writes new password and deletes old username **before** `save_config()` succeeds, risking permanent credential loss on failure. | F-003, F-014 |
| 5 | Network interface detection | `active_interfaces()` uses `psutil` with OS-specific fallbacks (`/sys/class/net`, `ifconfig`, `Get-NetIPConfiguration`). `refresh_interfaces()` runs on the Tk main thread. | F-006, F-020 |
| 6 | Connection monitoring | `AgentMonitor.check_once()` separates Ethernet, portal port, keep-alive, and internet probes. `internet_available()` runs sequentially across 3 probes (up to 15s worst case) even when a portal session is already known. | F-001, F-005, F-012 |
| 7 | Existing portal authentication | Preserves legitimate Sophos/Cyberoam `/login.xml` (`mode=191`) and `/live` (`mode=192`) endpoints with redaction helper `_safe_message()`. | F-011, F-014 |
| 8 | Session status interpretation | `_response_summary()` treats empty `<status>` with any non-bad-word `<message>` as success, and treats `<status>ACK</status>` with `"Please login again"` as success. | F-005 |
| 9 | Retry scheduling | Exponential backoff with jitter (`0.9..1.1`), bounded by `login_backoff_max_seconds` and reset when port is unreachable or Ethernet disconnects. `_load_client()` resets backoff on config change. | F-017 |
| 10 | Background worker lifecycle | `AgentMonitor.run()` loops cleanly with `stop_event`/`wake_event` and `WAKE_PATH` polling every 1s. However, `finally:` logs stop without updating `status.json`. `run_background()` in UI discards exceptions when `show_errors=False` and does not track cancellation/window destruction. | F-001, F-004, F-018 |
| 11 | System tray integration | `pystray` integration supports Windows and macOS with dynamic status label, pause/resume, check now, updates, diagnostics, logs, quit. `open_settings`/`open_diagnostics`/`open_updates` spawn a new process every click. | F-007, F-018 |
| 12 | Tkinter UI responsiveness | `startup_is_installed()`, `refresh_interfaces()`, `save()`, `refresh_diagnostics()`, and `load_config()` execute synchronously on the main thread. `run_background()` uses global `busy_buttons` lock so one slow speed test disables Save/Check/Remove. | F-006, F-009, F-010, F-018 |
| 13 | Speed test calculations | Measures TTFB latency and bytes/duration Mbps against `speed.cloudflare.com/__down?bytes=10000000`. Fails silently in `"Testing…"` state on error; tab selection is not remembered; missing `try`/`finally` state reset; default opener follows redirects with no custom TLS context check. | F-004, F-008, F-019 |
| 14 | Diagnostics generation | Includes sanitized status snapshot and last 80 log lines. Reads entire `agent.log` synchronously on the UI thread into memory (`read_text().splitlines()[-80:]`). | F-006, F-022 |
| 15 | Update verification | Strong design: GitHub HTTPS hostname check, `MAX_UPDATE_SIZE` cap, SHA-256 verification before `replace()`, `.part` cleanup on error, private `updates/` dir. Note `APP_VERSION` (`1.0.0`) conflicts with updater tag comparison if repo has `v1.2.0`/`v1.3.0` tags. | F-015, F-023 |
| 16 | Native installers | Inno Setup (`WiFiAgent.iss`) and macOS `pkgbuild`/`productbuild`/`hdiutil` include self-tests and pre/postinstall hooks. Default `AppVersion` in `WiFiAgent.iss` is stale (`1.3.0`). No code-signing secrets configured. | F-015, F-024 |
| 17 | Application shutdown | `AgentMonitor.run()` logs `"Agent monitor stopped"` in `finally:` but never writes a `"stopped"` status snapshot to `status.json`. `root.destroy()` while background threads are running can trigger `TclError` via `root.after(0, ...)`. | F-001, F-018 |
| 18 | Configuration migration | `validate_config()` overlays saved keys onto `DEFAULT_CONFIG`, preserving backward compatibility for missing keys. No explicit `schema_version` field exists; `config_revision` is overwritten with `time.time_ns()` without optimistic concurrency check. | F-002, F-016 |
| 19 | Cross-platform compatibility | 3 unit tests fail/error on Windows. macOS uses fixed non-resizable `730x650` window with potential clipping. Windows uses `SetProcessDpiAwareness(1)` instead of per-monitor v2. Linux lacks native installers and tray support. | F-009, F-010, F-020 |
| 20 | Automated test coverage | 35 unit tests run in 0.2s, but CI runs only on `ubuntu-latest`. Missing coverage for Windows mutex, concurrency, rollback, stale status, speed test, UI state persistence, and installer scripts. | F-012, F-020, F-025 |

---

## 5. Classified Findings

### P0 — Critical

#### F-001: Stale `status.json` remains after the agent terminates
- **File & function:** `wifi_agent.py` — `AgentMonitor.run()` (lines 972–998), `run_tray()` (lines 1183–1220), `run_agent()` (lines 1001–1019)
- **Existing behavior:** When `AgentMonitor.run()` exits normally or via signal, the `finally:` block only calls `self.logger.info("Agent monitor stopped")`. `status.json` continues reporting the last active state (e.g. `online`, `Portal session connected; internet available`).
- **Expected behavior:** On clean shutdown, the agent should publish a terminal `stopped` snapshot (e.g. `phase="stopped"`, `message="Agent is not running"`, `stopped_at=...`, preserving `last_check_at`/`last_login_at`). Consumers (`refresh_status()`, `print_status()`) should also treat stale/dead PIDs as clearly stopped/stale rather than displaying a green/live message as current.
- **Root cause:** No shutdown state transition is written in `AgentMonitor.run()`'s `finally:` block.
- **Proposed correction:** Publish a `stopped` snapshot in `AgentMonitor.run()`'s `finally:` block (guarding against exceptions), and have UI/CLI clearly mark stale snapshots when `snapshot_process_running()` is `False`.
- **Regression test:** Start `AgentMonitor`, publish `online`, call `stop()` and `run(once=False)`, assert `status.json` has `phase == "stopped"` and non-empty `stopped_at`.
- **Verification status:** **Reproduced** in Phase 01 isolated script.

#### F-002: Shared `.tmp` filenames cause concurrent write failures
- **File & function:** `wifi_agent.py` — `save_config()` (lines 346–354), `write_status()` (lines 357–363), `save_ui_state()` (lines 389–395), `request_external_check()` (lines 398–402)
- **Existing behavior:** All four atomic writers use a hardcoded sibling path via `.with_suffix(".tmp")` (e.g., `config.tmp`). Concurrent writers (e.g., two settings windows, CLI + UI, or rapid tab switches) collide on the same temp file.
- **Expected behavior:** Every atomic write uses a unique temporary file in the target directory (e.g., `tempfile.NamedTemporaryFile(dir=..., prefix=..., suffix=".tmp", delete=False)`), flushes/fsyncs, sets `0o600` on POSIX, and atomically replaces the target with cleanup on error.
- **Root cause:** Hardcoded `.tmp` filename instead of unique per-call temp file + optional inter-process lock / optimistic revision check for `config.json`.
- **Proposed correction:** Introduce a shared `_atomic_write_text(path, content, mode=0o600)` helper using `tempfile.NamedTemporaryFile` and replace all four writers. Add `config_revision` conflict detection for `save_config()`.
- **Regression test:** Spawn 4 threads writing `save_config()` and `save_ui_state()` 40 times each in a temp dir; assert zero exceptions and valid JSON after completion.
- **Verification status:** **Reproduced** in Phase 01 (3 `PermissionError` failures across 4 threads x 40 writes on Windows).

#### F-003: Non-transactional credential update loses old password if `save_config()` fails
- **File & function:** `wifi_agent.py` — `store_credentials()` (lines 418–433), `show_setup_ui().save()` (lines 1808–1824)
- **Existing behavior:** `save()` calls `store_credentials(new_username, new_password, old_username)` which writes `new_username`'s password and **immediately deletes `old_username`'s password**. If the subsequent `save_config(normalized)` fails (disk full, permission error, lock), `config.json` still references `old_username`, whose password is now gone from the OS keyring.
- **Expected behavior:** Never delete the old credential until `save_config()` has succeeded. If `save_config()` fails after storing a new password, roll back the new credential (or restore the previous one if updating the same username).
- **Root cause:** Credential mutation and deletion happen before config persistence with no rollback path.
- **Proposed correction:** Split `store_credentials()` from `delete_credentials()`, save `previous_password` if overwriting the same username, write `new_username` password, call `save_config()`, roll back on config write failure, and only then delete `old_username` if the username changed.
- **Regression test:** Mock keyring and force `save_config()` to raise `OSError`; assert `old_user` still has `old_pass` and `new_user` was rolled back.
- **Verification status:** **Reproduced** in Phase 01 isolated script (`Vault state after failed save_config: {'new_user': 'new_pass'}`).

---

### P1 — High

#### F-004: Failed speed tests leave the UI stuck in `"Testing…"`
- **File & function:** `wifi_agent.py` — `show_setup_ui().run_speed_test()` (lines 2046–2079), `run_background()` (lines 1834–1847)
- **Existing behavior:** `speedtest_status.set("Testing…")` is called before `run_background(work, finished, "Speed test failed")`. `run_background()` accepts no `on_error` callback; when `work()` raises a network or timeout error, `messagebox.showerror` appears, `set_busy(False)` runs, and `speedtest_status` stays `"Testing…"` indefinitely.
- **Expected behavior:** On failure, `speedtest_status` updates to `"Speed test failed"` (with a concise reason or feedback banner) and the user can retry cleanly.
- **Root cause:** `run_background()` lacks an `on_error` callback, and `run_speed_test()` only updates status in the success callback.
- **Proposed correction:** Add optional `on_error: Callable[[str], None] | None = None` to `run_background()` and pass an error handler from `run_speed_test()`.
- **Regression test:** Invoke speed test handler with a failing opener; assert `speedtest_status` transitions to `"Speed test failed"` and button returns to enabled state.
- **Verification status:** **Confirmed by code inspection** (lines 1834–1847, 2046–2079).

#### F-005: `PortalClient._response_summary()` produces false positives on portal responses
- **File & function:** `wifi_agent.py` — `PortalClient._response_summary()` (lines 572–594)
- **Existing behavior:**
  1. If `<status>` is absent and `<message>` is non-empty without a keyword from `bad_words`, returns `success = True` (e.g., `<r><message>Welcome to Sophos</message></r>` -> `True`).
  2. `<status>ACK</status><message>Please login again</message>` returns `True` because `"please login"` is not in `bad_words`.
  3. Non-XML HTML captive-portal responses with no `<status>` return `(False, "HTTP response received")`, which is safe, but XML responses with arbitrary status tags or empty status are over-permissive.
- **Expected behavior:** Require an explicit positive status (`ACK`, `LIVE`, `OK`, `SUCCESS`) **and** absence of rejection/unauthenticated phrases (including `"please login"`, `"sign in"`, `"unauthenticated"`, `"limit"`), defaulting to `False` when `<status>` is missing.
- **Root cause:** Fallback `if not status and message ... success = True` assumes unknown XML messages imply authentication success.
- **Proposed correction:** Remove the empty-status success fallback (unless explicitly matched to a verified Sophos/Cyberoam response format), expand rejection phrases carefully, and preserve all existing legitimate protocol handling.
- **Regression test:** Assert empty `<status>` with `<message>Welcome to Sophos</message>` and `<status>ACK</status><message>Please login again</message>` return `False`.
- **Verification status:** **Reproduced** in Phase 01 isolated script.

#### F-006: Blocking I/O and OS calls run on the Tkinter main thread
- **File & function:** `wifi_agent.py` — `show_setup_ui()` (lines 1383–1388, 1705–1712, 1808–1824, 1957–1986, 2113–2156)
- **Existing behavior:** The following run synchronously on the Tk main thread:
  - Startup: `load_config()`, `startup_is_installed()` (`schtasks /Query`), `initial_setup_complete()` (`get_password()`).
  - Settings: `refresh_interfaces()` (`psutil` + PowerShell fallback up to 8s timeout), `save()` (`get_password()`, `store_credentials()`, `save_config()`, `request_external_check()`).
  - Diagnostics: `refresh_diagnostics()` reads the entire `agent.log` synchronously on every tab switch.
  - Polling: `refresh_status()` reads `status.json` and calls `psutil.pid_exists()` every 2 seconds on the UI thread.
- **Expected behavior:** Keep the UI thread strictly for widget updates; offload subprocess/keyring/filesystem/network queries to worker threads with safe `root.after` marshaling and widget-alive checks.
- **Root cause:** Helper functions were called directly inside Tkinter event handlers without async dispatch.
- **Proposed correction:** Move `refresh_interfaces()`, `refresh_diagnostics()` log tailing, `startup_is_installed()`, and `save()` I/O off the main thread in Phase 08/09, and implement bounded tail reading for logs.
- **Regression test:** Verify long-running mocked `active_interfaces()` / `save_config()` does not block the Tk event loop beyond threshold.
- **Verification status:** **Confirmed by code inspection**.

#### F-007: No single-instance guard for the Settings/Setup window
- **File & function:** `wifi_agent.py` — `spawn_setup_window()` (lines 1043–1053), `show_setup_ui()` (lines 1365–2282)
- **Existing behavior:** Every click on "Open AutoConnect", "View Diagnostics…", or "Check for Updates…" in the tray spawns a fresh `setup` subprocess. Multiple Settings windows can coexist, race on `config.json` and `ui-state.json`, and confuse users.
- **Expected behavior:** Only one Settings window should be open at a time; launching `setup` while one is already open should focus/raise the existing window (and optionally switch to the requested pane).
- **Root cause:** `SingleInstance` only protects the monitor (`run`/`tray`), not `setup`.
- **Proposed correction:** Add a UI-scoped single-instance lock (e.g., Windows mutex `Local\WiFiAgent.UI` / POSIX `ui.lock`) or local IPC command to raise the existing window and switch panes.
- **Regression test:** Acquire UI lock in a test and assert a second launch exits cleanly without opening a duplicate window.
- **Verification status:** **Confirmed by code inspection**.

#### F-008: Speed Test tab selection is not remembered and breaks macOS window title
- **File & function:** `wifi_agent.py` — `show_setup_ui().on_tab_changed()` (lines 1992–2008), tab restoration (lines 2081–2090), CLI `--pane` choices (line 2324)
- **Existing behavior:** `pane_by_widget` only maps `overview_tab`, `settings_tab`, and `diagnostics_tab`. It omits `speedtest_tab`, so selecting Speed Test saves `"overview"`/`"general"` instead of `"speedtest"`. On macOS, `pane_title` also omits `"speedtest"`. On startup, `requested_pane` never selects `speedtest_tab`. CLI `--pane` choices also omit `"speedtest"`.
- **Expected behavior:** Selecting Speed Test saves `last_pane = "speedtest"`, updates the macOS window title to `"AutoConnect Settings — Speed Test"`, restores the Speed Test tab on next launch, and supports `setup --pane speedtest`.
- **Root cause:** When the Speed Test tab was added in AutoConnect 1.0.0, `pane_by_widget`, `pane_title`, `requested_pane`, and `--pane` choices were not updated.
- **Proposed correction:** Add `"speedtest"` / `speedtest_tab` consistently across `pane_by_widget`, `pane_title`, restoration logic, and CLI `choices`.
- **Regression test:** Unit test pane mapping helper for all 4 tabs and CLI `--pane speedtest`.
- **Verification status:** **Confirmed by code inspection** (lines 1992–2008, 2081–2090, 2324).

#### F-009: Fixed-size window on macOS and tight minimum size risk clipping
- **File & function:** `wifi_agent.py` — `show_setup_ui()` (lines 1390–1396, 1522–1523, 1564–1566, 1609–1614, 1742)
- **Existing behavior:** On macOS, `root.geometry("730x650")` and `root.resizable(False, False)`. Fixed `wraplength=610`/`650`/`590` values do not adapt to font scaling, DPI, or the vertical sidebar (`tabposition="wn"` consuming horizontal width).
- **Expected behavior:** Windows should be resizable with sensible minimum dimensions and scrollable content where needed, with dynamic `wraplength` bound to container `<Configure>` events.
- **Root cause:** Hardcoded geometry, `resizable(False, False)` on macOS, and static pixel `wraplength` values.
- **Proposed correction:** Allow vertical/horizontal resizing or ensure macOS/Windows layouts fit with headroom; bind `wraplength` dynamically to parent width.
- **Regression test:** Smoke test Tk layout at minimum size and verify action buttons remain within visible bounds.
- **Verification status:** **Confirmed by code inspection** (visual screenshot verification pending macOS/GUI session).

#### F-010: High-DPI rendering limitations on Windows
- **File & function:** `wifi_agent.py` — `show_setup_ui()` (lines 1373–1378)
- **Existing behavior:** Calls `ctypes.windll.shcore.SetProcessDpiAwareness(1)` (system-DPI-aware only, not Per-Monitor DPI Aware v2) and uses hardcoded pixel dimensions (`780x700`, `wraplength=610`, canvas `22x22`, `32x32` icon).
- **Expected behavior:** Use Per-Monitor DPI Aware v2 (`SetProcessDpiAwarenessContext(-4)`) with fallback to `SetProcessDpiAwareness(2)` / `(1)` and scale layout metrics relative to `tk scaling` / DPI factor.
- **Root cause:** Legacy awareness level `1` does not rescale cleanly across mixed-DPI monitors and hardcoded pixel sizes ignore scaling.
- **Proposed correction:** Prefer `SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2)` on Windows 10+, with graceful fallback, and compute scaled sizes via a small DPI helper.
- **Regression test:** Unit test DPI helper fallback logic and verify non-Windows platforms remain unaffected.
- **Verification status:** **Confirmed by code inspection**.

#### F-011: `PortalClient.login()` and `keep_alive()` return unredacted exception text
- **File & function:** `wifi_agent.py` — `PortalClient.login()` (line 614), `PortalClient.keep_alive()` (line 623)
- **Existing behavior:** Both catch `(HTTPError, URLError, OSError, TimeoutError, ssl.SSLError)` and return `False, str(exc)` directly without passing `str(exc)` through `self._safe_message(...)`.
- **Expected behavior:** Pass exception messages through `self._safe_message(str(exc))` so any echoed credential or control characters are always redacted and truncated.
- **Root cause:** Oversight in exception handler paths.
- **Proposed correction:** Return `False, self._safe_message(str(exc))` in both `login()` and `keep_alive()`.
- **Regression test:** Simulate exception containing the test password; assert returned error string contains `[redacted]` and not the password.
- **Verification status:** **Confirmed by code inspection** (lines 614, 623).

#### F-012: CI ignores Ruff lint failures and tests only on Linux
- **File & function:** `.github/workflows/build-installers.yml` (lines 18–43)
- **Existing behavior:**
  - `test` job runs only on `ubuntu-latest`.
  - Lint step executes `ruff check ... || true`, silently ignoring all lint errors.
  - Note: commit `87c647a` explicitly added `|| true`.
- **Expected behavior:** CI should enforce Ruff without `|| true`, and run the unit test suite across Linux, Windows, and macOS.
- **Root cause:** Workaround committed to keep release pipeline green while lint warnings existed.
- **Proposed correction:** Resolve all Ruff violations and remove `|| true`; add a test matrix for `ubuntu-latest`, `windows-latest`, and `macos-15`.
- **Regression test:** Validate workflow YAML parses cleanly and Ruff exits 0 locally and in CI.
- **Verification status:** **Confirmed by code inspection** (`.github/workflows/build-installers.yml:41-42`).

#### F-013: Partial platform releases published as complete releases
- **File & function:** `.github/workflows/build-installers.yml` (lines 184–220)
- **Existing behavior:** The `release` job uses `if: always() && (needs.windows.result == 'success' || needs.macos.result == 'success')` and sets `continue-on-error: true` on macOS artifact downloads. A release can be published with missing Windows or macOS installers, causing `README.md` download links and in-app auto-updater checks to 404 or fail for users on the missing platform.
- **Expected behavior:** Require all target platform artifacts before publishing a stable release (or clearly mark incomplete runs as prerelease/draft with explicit release notes).
- **Root cause:** Commit `e1d4c2e` enabled partial platform releases to unblock publishing when one runner failed.
- **Proposed correction:** Remove `continue-on-error: true`, require both `windows` and `macos` success for stable releases, and verify all expected assets + SHA-256 digests before publishing.
- **Regression test:** Workflow policy validation test / dry-run check in Phase 17.
- **Verification status:** **Confirmed by code inspection** (`.github/workflows/build-installers.yml:190-217`).

---

### P2 — Medium

#### F-014: Self-signed TLS verification disabled by default for portal requests
- **File & function:** `wifi_agent.py` — `DEFAULT_CONFIG` (line 69), `PortalClient.__init__()` (lines 555–558)
- **Existing behavior:** `allow_self_signed_portal` defaults to `True`, disabling `check_hostname` and setting `CERT_NONE`. While Sophos/Cyberoam campus portals commonly use self-signed certs, it's important this stays strictly scoped to the configured portal and clearly labeled.
- **Expected behavior:** Keep scoped solely to `PortalClient` (never global / connectivity probes / updater) and clearly disclose the trade-off in the UI.
- **Root cause:** Pragmatic default for campus portals.
- **Proposed correction:** Keep default backward-compatible for existing installs, consider optional cert pinning / CA bundle support in a future enhancement, and clarify warning label in Settings.
- **Regression test:** Assert `internet_available()` and `check_for_update()` never inherit `CERT_NONE`.
- **Verification status:** **Confirmed by code inspection**.

#### F-015: Version mismatch between `wifi_agent.py`, `WiFiAgent.iss`, and release tags
- **File & function:** `wifi_agent.py` (line 48), `packaging/windows/WiFiAgent.iss` (line 2), `.github/release-notes/` (`v1.0.0.md`, `v1.2.0.md`, `v1.3.0.md`)
- **Existing behavior:** `APP_VERSION` in `wifi_agent.py` is `"1.0.0"`, `WiFiAgent.iss` defaults to `"1.3.0"`, and `.github/release-notes/` contains `v1.2.0.md` and `v1.3.0.md` (from upstream WiFi Agent) alongside `v1.0.0.md` (AutoConnect). GitHub's `releases/latest` uses the newest non-prerelease tag; if `v1.3.0` is ever compared against `1.0.0`, updater version ordering becomes confusing.
- **Expected behavior:** Maintain a single canonical version source across code, packaging, CI, and release notes.
- **Root cause:** Project rename reset `APP_VERSION` to `1.0.0` while retaining historical files and stale `.iss` default.
- **Proposed correction:** Align default version metadata in Phase 16/17 without breaking existing release history.
- **Regression test:** Assert installer default version matches `APP_VERSION`.
- **Verification status:** **Reproduced** in Phase 01 (`APP_VERSION: 1.0.0` vs `WiFiAgent.iss: 1.3.0`).

#### F-016: `config.json` has no `schema_version` field and no optimistic conflict check
- **File & function:** `wifi_agent.py` — `DEFAULT_CONFIG` (lines 60–71), `save_config()` (lines 346–354)
- **Existing behavior:** `config_revision` is always overwritten with `time.time_ns()` without checking whether the file on disk has a newer revision than the one loaded in memory. No explicit `schema_version` exists for future migrations.
- **Expected behavior:** Detect stale in-memory writes (warn/merge rather than silently clobbering concurrent changes) and add optional `schema_version` with migration support defaulting cleanly for legacy configs.
- **Root cause:** Last-writer-wins semantics.
- **Proposed correction:** Check disk revision before overwriting in `save_config()` and add backward-compatible `migrate_config()` helper.
- **Regression test:** Load config A and B; save B; attempt to save A and verify conflict detection or safe merge.
- **Verification status:** **Confirmed by code inspection**.

#### F-017: `AgentMonitor.check_once()` runs `internet_available()` before checking `keep_alive()`
- **File & function:** `wifi_agent.py` — `AgentMonitor.check_once()` (lines 873–878)
- **Existing behavior:** Always calls `internet_available()` (up to 3 sequential probes × 5s timeout = 15s) even when the portal port is open and `keep_alive()` could immediately clarify session state. Also `self._config` can be `None` when `check_once()` returns early due to pause before `_load_client()`.
- **Expected behavior:** Keep probes accurate and fast without unnecessary timeouts blocking the monitor cycle.
- **Root cause:** Unconditional sequential probing.
- **Proposed correction:** Evaluate probe ordering carefully while preserving the documented conservative decision chain and test coverage.
- **Regression test:** Assert probe call counts and timeouts in mocked offline/online scenarios.
- **Verification status:** **Confirmed by code inspection**.

#### F-018: `run_background()` lacks window-lifecycle safety and global `busy_buttons` locks unrelated controls
- **File & function:** `wifi_agent.py` — `run_background()` (lines 1826–1847), `busy_buttons` (line 2042)
- **Existing behavior:** Closing the Tkinter window while a worker thread is running still schedules `root.after(0, ...)` on a destroyed root, which can raise `RuntimeError`/`TclError`. `busy_buttons` disables all 8 action buttons globally even during a read-only speed test or update check.
- **Expected behavior:** Guard UI callbacks against destroyed window (`root.winfo_exists()`), track active operations cleanly, and disable only relevant controls per action.
- **Root cause:** Single global `set_busy(bool)` toggle and no lifecycle guard.
- **Proposed correction:** Add `is_closing` flag / `winfo_exists()` guard and scoped button-state management.
- **Regression test:** Unit test background runner helper with simulated close event.
- **Verification status:** **Confirmed by code inspection**.

#### F-019: Speed test uses bare `build_opener()` without explicit TLS context or cancellation
- **File & function:** `wifi_agent.py` — `show_setup_ui().run_speed_test()` (lines 2046–2070)
- **Existing behavior:** Downloads up to 10 MB from `https://speed.cloudflare.com/__down?bytes=10000000` with no byte cap enforcement, no explicit `HTTPSHandler(context=ssl.create_default_context())`, and no cancellation support. Also `duration = max(finished - (first_byte_at or start), 0.001)` divides total bytes by post-first-byte duration, which inflates Mbps slightly if the entire response arrives in a single buffered read.
- **Expected behavior:** Enforce explicit TLS context, cap bytes read, handle empty/zero-byte responses gracefully (`0.0 Mbps` or explicit error), and measure duration accurately.
- **Root cause:** Inline quick implementation inside `show_setup_ui()`.
- **Proposed correction:** Extract `run_speed_test_measurement()` into a testable service function with explicit TLS context, byte cap, error handling, and clean metrics.
- **Regression test:** Unit test with mocked streaming response, zero-byte response, and timeout error.
- **Verification status:** **Confirmed by code inspection**.

#### F-020: Three unit tests fail/error on Windows
- **File & function:** `tests/test_wifi_agent.py` — lines 391–464; `wifi_agent.py` — lines 1224, 1299
- **Existing behavior:** On Windows:
  1. `test_frozen_application_commands_do_not_reference_source_script` fails (`D:\Applications\...` vs `\Applications\...`).
  2. `test_macos_install_at_login_rejects_app_running_from_disk_image` errors (`SystemExit` for missing `keyring` because `Path("/Volumes/...").resolve()` prepends `D:\`).
  3. `test_macos_launch_agent_runs_menu_bar_and_stays_quit_after_clean_exit` errors (`os.getuid` missing on Windows).
- **Expected behavior:** Platform-specific unit tests should use `PurePosixPath` / mocks (`os.getuid`, `load_config`, `get_password`) or `@unittest.skipUnless(sys.platform == "darwin", ...)` so the suite passes cleanly on all platforms.
- **Root cause:** CI only executes tests on `ubuntu-latest`, masking Windows path/API differences.
- **Proposed correction:** Fix tests and cross-platform mocks in Phase 02/18; add Windows and macOS to CI test matrix.
- **Regression test:** Run full suite on Windows, Linux, and macOS.
- **Verification status:** **Reproduced** in Phase 01 (`FAILED (failures=1, errors=2, skipped=1)`).

---

### P3 — Cosmetic / Minor

#### F-021: Unused imports and minor style hygiene in `wifi_agent.py`
- **File & function:** `wifi_agent.py` — line 328 (`ensure_dependencies`), lines 1398–1435 (`colors` dictionary duplication for macOS vs non-macOS)
- **Existing behavior:** Several dictionary entries are duplicated between branches; `show_setup_ui()` mixes styling, layout, business logic, and event wiring in a single 920-line function.
- **Expected behavior:** Clean, modular UI modules and shared theme definitions (without altering behavior in Phase 01).
- **Root cause:** Organic feature growth in a single file.
- **Proposed correction:** Refactor incrementally across later phases.
- **Regression test:** Ruff + unit test suite.
- **Verification status:** **Confirmed by code inspection**.

#### F-022: Diagnostics reads entire `agent.log` into memory on each refresh
- **File & function:** `wifi_agent.py` — `show_setup_ui().refresh_diagnostics()` (lines 1974–1977)
- **Existing behavior:** Calls `LOG_PATH.read_text(...).splitlines()[-80:]` (reads up to 1 MB rotating log into memory every time the tab opens).
- **Expected behavior:** Read only the trailing bytes needed using `collections.deque` or seeking from EOF.
- **Root cause:** Simplicity shortcut.
- **Proposed correction:** Implement bounded tail-reader helper.
- **Regression test:** Unit test tail reader on file larger than buffer window.
- **Verification status:** **Confirmed by code inspection**.

#### F-023: Update check does not notify user on silent failure vs intentional no-update
- **File & function:** `wifi_agent.py` — `show_setup_ui().check_updates()` (lines 1911–1951)
- **Existing behavior:** Quiet startup check passes `show_errors=False`, which logs nothing to `agent.log`.
- **Expected behavior:** Log update-check errors at `DEBUG`/`WARNING` level so diagnostics can explain why an update wasn't discovered.
- **Root cause:** `run_background()` drops exceptions silently when `show_errors=False`.
- **Proposed correction:** Log swallowed errors to logger in `run_background()`.
- **Regression test:** Assert logger receives entry when background check raises.
- **Verification status:** **Confirmed by code inspection**.

#### F-024: `install.py` does not verify Python dependency installation errors cleanly or support uninstall/repair docs
- **File & function:** `install.py` (lines 27–57)
- **Existing behavior:** Cleanly creates `.venv`, hashes `requirements.txt`, and dispatches commands, but copies only `wifi_agent.py` and `requirements.txt`. Once `wifi_agent.py` is modularized into a package, `install.py` must be updated to copy the package directory cleanly while preserving backward compatibility.
- **Expected behavior:** Keep source-run installer synchronized with package layout.
- **Root cause:** Currently tailored to single-file architecture.
- **Proposed correction:** Update `install.py` only when modularization occurs in future phases.
- **Regression test:** Add isolated test for `install.py` runtime staging.
- **Verification status:** **Confirmed by code inspection**.

#### F-025: Release notes & README minor inconsistencies
- **File & function:** `README.md` (line 13), `CHANGELOG.md` (lines 1–90), `.github/release-notes/v1.0.0.md`
- **Existing behavior:** `CHANGELOG.md` lists `1.0.0 — 2026-08-23` above `1.3.0 — 2026-08-22` due to the rename reset; `README.md` links to `AutoConnect-Setup.exe` stable alias which depends on the release job completing Windows builds.
- **Expected behavior:** Clear documentation matching actual release artifacts and versions.
- **Root cause:** Rename transition from WiFi Agent to AutoConnect.
- **Proposed correction:** Document version lineage clearly and keep download links verified against published assets.
- **Regression test:** Manual documentation review during Phase 17/19.
- **Verification status:** **Confirmed by code inspection**.

---

## 6. Architectural Target Recommendation (For Subsequent Phases)

Without altering functionality in Phase 01, the recommended target structure for future phases splits `wifi_agent.py`'s responsibilities cleanly while preserving `wifi_agent.py` as a thin backward-compatible entry point:

- `config` & `state` (atomic writes, schema migration, optimistic revision check)
- `credentials` (transactional OS keyring wrapper)
- `network` (interface detection, connectivity probes, Sophos/Cyberoam client)
- `monitor` (state machine, backoff scheduler, lifecycle & clean shutdown status)
- `updates` (GitHub release verification & SHA-256 download)
- `platform` (Windows/macOS/Linux startup registration & single-instance locks)
- `diagnostics` (tail-read log viewer & sanitized report builder)
- `speedtest` (standalone bounded measurement module)
- `ui` (Tkinter views, DPI scaling, async controller, tray integration)
- `cli` (argument parsing & command handlers)

---

*End of Phase 01 Technical Audit.*
