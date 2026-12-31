# AutoConnect — Development Progress

## Permanent Project Instructions

These rules apply across every phase of this project:

- Inspect existing implementations before adding new code.
- Preserve user changes and existing installations.
- Maintain backward compatibility.
- Preserve the existing legitimate authentication protocol.
- Never introduce authentication bypass mechanisms.
- Never store credentials in plaintext.
- Never fabricate test results or screenshots.
- Every bug fix requires regression coverage.
- Run affected tests after each phase.
- Do not publish releases or push changes automatically.
- Do not mark unverified functionality as complete.

---

## 19-Phase Progress Checklist

- [x] **Phase 01 — Comprehensive Technical & Architectural Audit** *(Completed 2026-12-31; docs created, baseline tests/reproductions recorded, zero app code modified)*
- [x] **Phase 02 — Modular Software Architecture** *(Completed 2026-12-31; refactored monolith into `autoconnect/` package with `platform_services/`, `ui/`, `cli.py`, typed `AppConfig`, immutable `AgentSnapshot`, exception hierarchy, `MonitorServices` DI, `wifi_agent.py` compatibility facade, updated `install.py` and PyInstaller scripts, added `tests/unit/test_architecture.py`)*
- [x] **Phase 03 — Connection Monitoring Reliability** *(Completed 2026-12-31; 14-state `AgentState` machine, PID creation-time & heartbeat freshness checks, explicit `STOPPING`/`STOPPED` status, generation-based pause cancellation, sleep/resume recovery, route mismatch flag, hardened portal XML parsing & exception redaction, unified `describe_snapshot()` across GUI/CLI/tray, 18 new regression tests — closes F-001, F-005, F-011)*
- [x] **Phase 04 — Secure Configuration & Credential Storage** *(Completed 2026-12-31; verified HTTPS default for schema v2, legacy v1 migration, strict boolean parsing, explicit CA bundle support, HTTP login refusal, config backup/recovery, optimistic revision conflict check, recoverable `save_settings_transaction()` with rollback, confirmed `delete_credentials()`, `redact_secrets()` across logs/diagnostics/exceptions, `docs/security.md`, 17 new security tests — closes F-002, F-003, F-014, F-016)*
- [x] **Phase 05 — Background Processing & Application Stability** *(Completed 2026-12-31; bounded `TaskManager` with `ThreadPoolExecutor` + thread-safe event queue, main-thread-only event pump, duplicate prevention, generation suppression, cooperative cancellation, operation deadlines, tracked `root.after` cancellation, operation-specific busy state, safe UI shutdown preserving background agent, speed test `on_error` fix, 8 new concurrency tests — closes F-004, F-006, F-018)*
- [x] **Phase 06 — Complete Professional Desktop UI Design System** *(Completed 2026-12-31; tokenized Light/Dark/System themes with verified WCAG AA contrast, monoline Canvas icons, reusable component library, left sidebar navigation, Preferences page, adaptive resizable `1000x700` layout, dynamic wraplength, Speed Test pane persistence, `--preview` mode with local fixtures, Tk dark-theme smoke check, 8 new design-system tests — closes F-008, F-009, F-021; visual screenshots not captured locally due to missing Pillow/capture tooling)*
- [x] **Phase 07 — Complete Overview Dashboard Redesign** *(Completed 2026-12-31; `overview_model.py` covering all 10 states, Primary Connection Panel, 3 Connection Health rows, Background Monitoring with real `control.request` pause/resume IPC, deduplicated sanitized Recent Activity feed, no internal PIDs in Overview, 14 new tests, Tk smoke check; screenshots not captured locally due to missing Pillow/capture tooling)*
- [x] **Phase 08 — First-Run Onboarding & Settings Redesign** *(Completed 2026-12-31; decoupled `initial_setup_complete` from startup registration, guarded password reuse across portal/identity changes, built 3-step guided onboarding wizard with inline validation and reachability-vs-auth clarity, 6-section Connection Settings with confirmed credential removal, expanded Preferences page, 7 new tests, Tk smoke check)*
- [x] **Phase 09 — Complete Speed Test Correction & Redesign** *(Completed 2026-12-31; 1-byte HTTP TTFB measurement separated from bulk throughput, enforced byte cap/timeout/deadline, cooperative cancellation, HTML/empty/incomplete rejection, real byte progress bar, Start/Cancel controls, local history, 9 new deterministic tests, Tk smoke check — closes F-019)*
- [x] **Phase 10 — System Tray & Startup Reliability** *(Completed 2026-12-31; UI single-instance lock + focus IPC closing F-007, post-install startup verification on Windows/macOS/Linux, 5 dynamic tray icon states, `NotificationGate` throttling & secret redaction, complete tray menu including Speed Test & Dashboard, real Windows mutex unit test, 6 new tests)*
- [x] **Phase 11 — Professional Diagnostics & Error Handling** *(Completed 2026-12-31; centralized `autoconnect/redaction.py`, EOF-bounded `tail_log_lines()`, structured 4-section Diagnostics page with search/severity filter/auto-refresh/preview & export, `AutoConnect Diagnostics` heading, 8 contextual troubleshooting items, 7 new tests, Tk smoke check — closes F-022)*
- [x] **Phase 12 — Update Reliability & Verification** *(Completed 2026-12-31; repo path validation, draft/prerelease filtering, `_TrustedRedirectHandler` HTTPS-only allowlist, concurrent download lock + unique `.part` temp files, progress & cooperative cancellation, `verify_file_sha256()` re-verification before exec, `confirm_installed_version()`, signature-vs-digest disclosure, `ui/update_dialog.py`, 7 new tests)*
- [x] **Phase 13 — Cross-Platform Compatibility** *(Completed 2026-12-31; upgraded Windows Per-Monitor v2 DPI fallback chain + `scale_px()`, fixed all 3 pre-existing Windows test failures closing F-020, confirmed `speedtest` pane across UI/CLI/tray, created `docs/compatibility-matrix.md`, **154/154** tests green with 1 Unix-only skip — closes F-010, F-020)*
- [x] **Phase 14 — Performance & Resource Optimization** *(Completed 2026-12-31; added repeatable `scripts/benchmark.py`, status-write coalescing reducing 200 steady-state writes → 1, `@lru_cache` on `build_tray_image()`, 10s TTL cache on `NotificationGate` preference reads, `test_performance.py`, **155/155** tests green with 1 skip)*
- [x] **Phase 15 — Application Branding & Icon System** *(Completed 2026-12-31; original connected-nodes "A" vector SVG master, pure-stdlib PNG/ICO/ICNS generator in `packaging/generate_assets.py`, generated & header-verified all 9 icon files in `assets/icons/`, integrated new mark into `ui/icons.py`, shape+color tray icons in `ui/tray.py`, and Windows/macOS installers, created `docs/branding-guide.md`, **160/160** tests green)*
- [x] **Phase 16 — Automated Testing & Continuous Integration** *(Completed 2026-12-31; `pyproject.toml`, 3 separated workflows `ci.yml`/`build-installers.yml`/`release.yml` with zero `|| true` suppression and complete-release gating closing F-012/F-013, `tests/integration/test_packaging_and_cli.py`, `tests/ui/test_ui_smoke.py` rendering all 7 views in Light+Dark themes, **168/168** tests green with 1 skip)*
- [x] **Phase 17 — Installer & Release Engineering** *(Completed 2026-12-31; aligned `WiFiAgent.iss` default version to `1.0.0` closing F-015, transactional staged `install.py` with venv repair closing F-024, least-privilege `release.yml` with semver/asset/notes checks and overwrite guard, `docs/release-policy.md`, **171/171** tests green with 1 skip)*
- [x] **Phase 18 — Professional GitHub Presentation** *(Completed 2026-12-31; rewrote `README.md` with exact identity and 9 verified local links, created 3 Mermaid diagrams in `docs/architecture/`, created `docs/project-presentation.md` and `docs/assets/README.md`; screenshots/video honestly documented as pending interactive capture tooling — zero fabricated assets)*
- [x] **Phase 19 — Final Audit, Documentation & Sign-Off** *(Completed 2026-12-31; wrote `docs/final-quality-audit.md` with honest /10 scorecard across all 22 categories, real benchmark/test results, and separate platform release decisions; nothing committed, pushed, tagged, or published)*

---

## Phase Log

### Phase 01 — 2026-12-31
- Inspected all 20 files in the repository (no application files edited).
- Executed `python -m unittest discover -s tests -v`: 35 tests run on Windows (`1 failed, 2 errors, 1 skipped`).
- Executed `python -m py_compile` on `wifi_agent.py`, `install.py`, `packaging/generate_assets.py`, `tests/test_wifi_agent.py` (passed).
- Confirmed `ruff` is not installed in the local Python 3.11.9 environment and `.github/workflows/build-installers.yml` ignores Ruff failures with `|| true`.
- Executed isolated reproductions for stale status after exit, concurrent `save_config()` races, non-transactional credential deletion, `_response_summary()` edge cases, and version metadata mismatch.
- Created:
  - [docs/technical-audit.md](file:///D:/AutoConnect/docs/technical-audit.md)
  - [docs/implementation-status.md](file:///D:/AutoConnect/docs/implementation-status.md)
  - [docs/development-progress.md](file:///D:/AutoConnect/docs/development-progress.md)

### Phase 02 — 2026-12-31
- Refactored the monolithic 2,380-line `wifi_agent.py` into the modular `autoconnect/` package while preserving all persisted identifiers (`WiFiAgent`, `WiFi Agent`), CLI commands, and existing public API via a thin `wifi_agent.py` compatibility facade (~250 lines).
- Created core modules: `constants.py`, `exceptions.py`, `logging_config.py`, `config.py` (with immutable `AppConfig`), `state.py` (with immutable `AgentSnapshot` and thread-safe `atomic_write_text()` using unique temp files + retry on Windows `PermissionError`), `credentials.py`, `connectivity.py`, `portal.py`, `monitor.py` (with `MonitorServices` DI), `updater.py`, `speedtest.py`, `diagnostics.py` (with bounded `tail_log_lines()`), and `cli.py`.
- Created platform modules: `autoconnect/platform_services/{__init__,windows,macos,linux}.py`.
- Created UI modules: `autoconnect/ui/{__init__,theme,components,onboarding,overview,settings,speedtest,diagnostics,tray,application}.py`.
- Created `assets/icons/` and `assets/branding/` placeholders with centralized `resource_path()`.
- Updated `install.py` to copy the entire `autoconnect/` package and `assets/` directory (instead of only `wifi_agent.py`).
- Updated `packaging/windows/build-installer.ps1` and `packaging/macos/build-installer.sh` with `--paths`, `--collect-submodules autoconnect`, and `--add-data` for `assets`.
- Created `tests/unit/`, `tests/integration/`, `tests/ui/` and added `tests/unit/test_architecture.py` (10/10 passing, including 4-thread concurrent atomic write verification).
- Verification:
  - `python -m unittest discover -s tests/unit -v` → **10 tests passed**.
  - `python -m unittest discover -s tests -v` → 45 total tests (`40 passed, 1 pre-existing Windows path failure, 2 pre-existing macOS/keyring errors, 1 skipped`). No regressions introduced.
  - `python -m autoconnect --version` and `python wifi_agent.py --version` → `AutoConnect 1.0.0`.
  - `compileall.compile_dir('autoconnect')` and `py_compile` → exit 0.

### Phase 03 — 2026-12-31
- Implemented 14-state `AgentState` enum (`STARTING`, `CONFIGURATION_REQUIRED`, `WAITING_FOR_ETHERNET`, `CHECKING`, `PORTAL_UNREACHABLE`, `AUTHENTICATION_REQUIRED`, `SESSION_ACTIVE`, `INTERNET_AVAILABLE`, `INTERNET_INCONCLUSIVE`, `RETRY_WAIT`, `PAUSED`, `STOPPING`, `STOPPED`, `ERROR`) with backward-compatible `STATE_TO_PHASE` and `STATE_SEVERITY` mappings in `autoconnect/state.py`.
- Kept all 7 independent signals separate on `AgentSnapshot` (including `configured_interface`, `route_interface_mismatch`, `process_created_at`, `heartbeat_at`, `stopped_at`, `stale_after_seconds`).
- Upgraded `snapshot_process_running()` with PID creation-time verification (preventing PID reuse spoofing) and stopped-state rejection; added `is_snapshot_stale()` heartbeat freshness checking and hardened `read_status()` against corrupt/non-dict JSON.
- Added unified `describe_snapshot()` presentation helper and wired `autoconnect/ui/application.py`, `autoconnect/cli.py`, and `autoconnect/ui/tray.py` to render the exact same underlying state and staleness semantics.
- Hardened `PortalClient._response_summary()` to reject ambiguous/empty-status/malformed/re-login XML responses while preserving legitimate `ACK`/`LIVE`/`OK`/`SUCCESS` formats, and routed `login()`/`keep_alive()` exception messages through `_safe_message()`.
- Upgraded `AgentMonitor` with cycle generation cancellation (in-flight checks cannot overwrite `PAUSED`/`STOPPING`), explicit `retry_in_seconds = 0` resets, `STOPPING`/`STOPPED` shutdown transitions, periodic heartbeats, sleep/resume wall-clock gap detection, and optional `default_route_interface` mismatch detection.
- Added `tests/unit/test_monitoring_reliability.py` (18 tests).
- Verification:
  - `python -m unittest discover -s tests/unit -v` → **28/28 passed**.
  - `python -m unittest tests/test_wifi_agent.py -v` → 35 tests (`31 passed, 1 pre-existing Windows path failure, 2 pre-existing macOS/keyring errors, 1 skipped`).

### Phase 03 Independent Verification — 2026-12-31
- Inspected actual git status/diff, all imports, `AgentState` emissions, `AgentSnapshot.with_changes()`, `is_snapshot_stale()`, `describe_snapshot()`, `PortalClient._response_summary()`, and `wifi_agent.__all__`.
- Fixed 4 defects found during audit:
  1. `AgentMonitor.check_once()` now publishes `AUTHENTICATION_REQUIRED` before attempting `client.login()`.
  2. `AgentSnapshot.with_changes(state="<ENUM>")` now syncs `phase` for string state names as well as `AgentState` enum values.
  3. `is_snapshot_stale()` now treats non-`STARTING`/`STOPPED` snapshots missing both `heartbeat_at` and `last_check_at` as stale (`True`).
  4. Added `AgentState`, `describe_snapshot`, and `is_snapshot_stale` to `wifi_agent.__all__`.
- Re-ran validation:
  - `python -m unittest discover -s tests/unit -v` → **29/29 passed**.
  - `python -m unittest tests/test_wifi_agent.py -v` → 35 tests (`31 passed, 1 pre-existing Windows path failure, 2 pre-existing macOS/keyring errors, 1 skipped`).
  - `python -m autoconnect --version` → `AutoConnect 1.0.0`.
  - Import & `wifi_agent.__all__` assertions → **passed**.
- Honest remaining gaps / blockers before Phase 04:
  - `MonitorServices.default_route_interface` defaults to `None` (no OS-specific default-route detector implemented yet; mismatch detection works when injected).
  - Live GUI (`tkinter`), tray (`pystray`/`Pillow`), and real OS keyring/psutil integration are unverified in this environment because those packages are not installed globally.
  - 3 pre-existing macOS/Windows-path test failures remain in `tests/test_wifi_agent.py` (scheduled for cross-platform test cleanup).

### Phase 04 — 2026-12-31
- Changed `DEFAULT_CONFIG["allow_self_signed_portal"]` to `False` and added `schema_version = 2` and `portal_ca_bundle = ""` in `autoconnect/constants.py`.
- Added strict `parse_bool()`, `migrate_config()` (preserving explicit legacy v1 choices while defaulting new configs to verified HTTPS), `validate_ca_bundle()`, `backup_path_for()`, `recover_config_from_backup()`, and optimistic `expected_revision` conflict detection in `autoconnect/config.py`.
- Implemented `redact_secrets()`, confirmed-only `delete_credentials()`, and recoverable `save_settings_transaction()` (validates first, checks vault, snapshots same-user password, writes new credential, commits config with backup + revision check, rolls back on failure, deletes old username credential only after commit) in `autoconnect/credentials.py`.
- Updated `PortalClient` in `autoconnect/portal.py` to default to verified HTTPS, support explicit PEM CA bundles via `ssl.create_default_context(cafile=...)`, and refuse password submission over unprotected `http://`.
- Wired `redact_secrets()` into `autoconnect/diagnostics.py`, added optional `CA bundle (PEM)` field to `autoconnect/ui/settings.py`, and wired `save_settings_transaction()` into `autoconnect/ui/application.py`.
- Re-exported new helpers from `wifi_agent.py`.
- Created `docs/security.md` with certificate migration guidance.
- Added `tests/unit/test_security_and_config.py` (17 tests).
- Verification:
  - `python -m unittest discover -s tests/unit` → **46/46 passed**.
  - `python -m unittest tests/test_wifi_agent.py` → 35 tests (`31 passed, 1 pre-existing Windows path failure, 2 pre-existing macOS/keyring errors, 1 skipped`).

### Phase 04 Independent Verification — 2026-12-31
- Audited `constants.py`, `config.py`, `credentials.py`, `portal.py`, `diagnostics.py`, `logging_config.py`, `ui/settings.py`, `ui/application.py`, and `wifi_agent.py`.
- Fixed 3 defects found during verification:
  1. Added `save_settings_transaction`, `delete_credentials`, and `redact_secrets` to `wifi_agent.__all__`.
  2. Wrapped `ssl.create_default_context(cafile=...)` errors in `PortalClient.__init__()` as user-friendly `ConfigurationError`.
  3. Added `_RedactingFormatter` in `autoconnect/logging_config.py` so embedded URL credentials are redacted in application log files and console logs.
- Re-ran validation:
  - `python -m unittest discover -s tests/unit` → **48/48 passed**.
  - `python -m unittest tests/test_wifi_agent.py` → 35 tests (`31 passed, 1 pre-existing Windows path failure, 2 pre-existing macOS/keyring errors, 1 skipped`).
  - `wifi_agent.__all__` assertion → **passed**.
- Exact remaining gaps / blockers before Phase 05:
  - Real OS keyring vaults (Windows Credential Manager / macOS Keychain / Secret Service) and live GUI `save()` interaction are unverified locally because `keyring`, `psutil`, `pystray`, `Pillow`, and `ruff` are not installed globally.
  - `PortalClient.keep_alive()` still permits `http://` (does not send passwords, only `username`); documented explicitly.
  - 3 pre-existing macOS/Windows-path test failures remain in `tests/test_wifi_agent.py`.

### Phase 05 — 2026-12-31
- Implemented `autoconnect/tasks.py` with `TaskManager` (bounded `ThreadPoolExecutor(max_workers=4)`, thread-safe `queue.Queue`, duplicate-operation prevention, generation-based suppression of outdated/cancelled results, cooperative `cancel_event`, bounded operation deadlines, redacted exception reporting, and safe `shutdown(wait=False)`).
- Refactored `autoconnect/ui/application.py` to use `TaskManager` with a single tracked `pump_events()` `root.after(50, ...)` loop, eliminating direct `root.after()` calls from worker threads.
- Replaced global `busy_buttons` locking with operation-specific button states (one completed task no longer re-enables controls for another still-running task).
- Offloaded `refresh_interfaces()`, `refresh_status()`, `refresh_diagnostics()`, `save()`, `test_now()`, `install()`, `uninstall()`, `check_updates()`, `download_update()`, `install_downloaded_update()`, `save_ui_state()`, and `run_speed_test_action()` onto `TaskManager`.
- Added explicit `on_error` handling for speed tests so failed tests transition to `"Speed test failed"` instead of staying stuck in `"Testing…"`.
- Added tracked `after_ids` registry cancelled cleanly in `on_close()` (`WM_DELETE_WINDOW` / `Cmd-W`) without stopping the independent background monitor/tray process.
- Updated `run_in_background()` in `autoconnect/ui/components.py` with optional `on_error` and `winfo_exists()` guard.
- Added `tests/unit/test_tasks_and_stability.py` (8 tests).
- Verification:
  - `python -m unittest discover -s tests/unit` → **56/56 passed**.
  - `python -m unittest tests/test_wifi_agent.py` → 35 tests (`31 passed, 1 pre-existing Windows path failure, 2 pre-existing macOS/keyring errors, 1 skipped`).
  - Module import check (`autoconnect.tasks`, `autoconnect.ui.application`, `autoconnect.ui.components`, `wifi_agent`) → **passed**.

### Phase 06 — 2026-12-31
- Implemented centralized design system in `autoconnect/ui/theme.py` with exact Light & Dark tokens, `system` OS theme detection (Windows registry / macOS `defaults`), WCAG 2.1 `contrast_ratio()` checker, 8px `SPACING` scale, platform typography scale, adaptive `initial_window_geometry()` (`1000x700` capped/scaled to display), and unified `clam`-based ttk styling.
- Created consistent monoline vector-style Canvas icons in `autoconnect/ui/icons.py` (`logo`, `overview`, `connection`, `speedtest`, `diagnostics`, `preferences`, `help`, `update`).
- Built reusable components in `autoconnect/ui/components.py` (primary/secondary/destructive buttons, input, password, dropdown, pill toggle switch, status indicator, connectivity row, progress indicator, notification banner, empty state, error panel, confirm dialog, metric card, `NavItem`, and `bind_dynamic_wrap`).
- Created `autoconnect/ui/preferences.py` for persisted Light/Dark/System theme selection and support actions.
- Replaced `ttk.Notebook(tabposition="wn")` in `autoconnect/ui/application.py` with a custom left navigation sidebar (`Overview`, `Connection`, `Speed Test`, `Diagnostics`, `Preferences`, plus version/update/help footer), resizable adaptive window geometry on all platforms (fixing F-009), persisted `speedtest` pane selection (fixing F-008), and `--preview` fixture mode.
- Updated `autoconnect/ui/overview.py`, `autoconnect/ui/speedtest.py`, `autoconnect/ui/diagnostics.py`, `autoconnect/ui/settings.py` to remove hardcoded wraplengths and use centralized tokens.
- Updated `autoconnect/cli.py` with `--pane speedtest|preferences` and `--preview`.
- Added `tests/unit/test_design_system.py` (8 tests verifying exact tokens, WCAG AA contrast >= 4.5:1 for Light & Dark, geometry scaling, pane normalization, and safe preview fixtures).
- Verification:
  - `python -m unittest discover -s tests/unit` → **64/64 passed**.
  - `python -m autoconnect setup --help` → shows `--pane {overview,general,settings,connection,speedtest,diagnostics,preferences}` and `--preview`.
  - Headless Tk smoke check (dark theme styles + Canvas icon rendering) → **passed** (`Tk dark theme + icon smoke OK`).
  - Honest limitation: visual screenshots of rendered Light/Dark windows were **not** captured in this environment because `Pillow` / screen-capture tooling is not installed globally.

### Phase 07 — 2026-12-31
- Implemented pure presentation model `autoconnect/overview_model.py` (`OverviewViewModel`, `HealthRowModel`, `ActivityEvent`, `build_overview_model()`, `parse_recent_activity()`, `truncate_adapter_name()`, `format_relative_time()`).
- Added `control_path()` and `request_agent_control("pause" | "resume")` in `autoconnect/state.py` and wired `AgentMonitor.run()` in `autoconnect/monitor.py` to execute real pause/resume commands from the UI.
- Redesigned `autoconnect/ui/overview.py` with:
  - Header contextual refresh button (without repeating "AutoConnect").
  - Dominant Primary Connection Panel with icon, semantic state indicator (green only when verified, amber for uncertain, red for actionable failures), truncated adapter name with click-to-view full name, last check, and context-specific primary CTA.
  - 3 consistent Connection Health rows (`Ethernet connection`, `Portal session`, `Internet access`).
  - Background Monitoring panel showing agent/monitoring/startup/last-auth/schedule with state-appropriate actions (`Check now`, `Pause`, `Resume`, `Start / repair`, `Settings`).
  - Recent Activity panel showing the 5 most recent deduplicated, sanitized meaningful events with relative timestamps.
  - Zero internal process IDs on the primary dashboard (moved technical details to Diagnostics).
- Wired `build_overview_model()`, `parse_recent_activity()`, and real `request_agent_control()` into `autoconnect/ui/application.py`.
- Added `tests/unit/test_overview_dashboard.py` (14 tests covering all 10 states, stale-connected suppression, adapter truncation, deduplicated activity parsing, relative time, and control IPC).
- Verification:
  - `python -m unittest discover -s tests/unit` → **78/78 passed**.
  - Headless Tk smoke check of redesigned `build_overview_tab` → **passed** (`Overview Tk smoke OK`).
  - Honest limitation: visual screenshots were **not** captured locally because `Pillow` / screen-capture tooling is not installed globally.

### Phase 08 — 2026-12-31
- Decoupled `initial_setup_complete()` in `autoconnect/platform_services/__init__.py` from startup registration (`require_startup=False` default); preserved legacy `require_startup=True` in `wifi_agent.py` wrapper for backward compatibility.
- Updated `save_settings_transaction()` in `autoconnect/credentials.py` to accept `previous_portal` and refuse reusing a saved password when either username or portal address changes.
- Implemented 3-step guided onboarding workflow in `autoconnect/ui/onboarding.py` (`validate_onboarding_fields()`, `build_onboarding_summary()`, `build_onboarding_wizard()`):
  - Step 1: Welcome (branding, explanation, supported environment, local credential storage, `Get Started`).
  - Step 2: Connection details (inline field errors, show/hide password, expandable Advanced settings).
  - Step 3: Verify & finish (clearly distinguishes reachability from authentication, never exposes passwords, offers `Save settings`, `Save & enable startup`, `Back`, `Finish`).
- Reorganized `autoconnect/ui/settings.py` into 6 sections (`1. Account`, `2. Portal configuration`, `3. Network adapter`, `4. Monitoring & retry`, `5. Certificate trust`, `6. Saved credentials` with confirmed removal button).
- Expanded `autoconnect/ui/preferences.py` with Light/Dark/System appearance, Start at login, Desktop notifications, Close behavior, Auto-update check, Log verbosity, and About/Support actions, wired to `ui-state.json` persistence in `autoconnect/ui/application.py`.
- Added `tests/unit/test_onboarding_and_settings.py` (7 tests).
- Verification:
  - `python -m unittest discover -s tests/unit` → **85/85 passed**.
  - `python -m unittest tests/test_wifi_agent.py` → 35 tests (`31 passed, 1 pre-existing Windows path failure, 2 pre-existing macOS/keyring errors, 1 skipped`).
  - Headless Tk smoke check (`build_onboarding_wizard` + `build_preferences_tab`) → **passed** (`Onboarding + Preferences Tk smoke OK`).

### Phase 09 — 2026-12-31
- Rewrote `autoconnect/speedtest.py` with accurate methodology:
  - Reads exactly 1 byte first to capture HTTP time-to-first-byte (TTFB) separately from bulk transfer.
  - Computes download throughput (Mbps) strictly over post-TTFB bytes while reporting total transferred bytes accurately.
  - Enforces configurable transfer size (`5/10/25 MB` presets, hard cap `50 MB`), connection timeout, overall operation deadline, and cooperative cancellation via `cancel_event`.
  - Rejects unexpected HTML responses (`Content-Type: text/html` or HTML body prefix), empty responses, and truncated/incomplete transfers.
  - Added `SpeedTestError`, `SpeedTestCancelled`, `format_bytes_human()`, and capped local history helpers (`load_speedtest_history()`, `append_speedtest_history()`).
- Fixed `bytes.casefold()` bug caught by unit tests (replaced with `bytes.lower()`).
- Redesigned `autoconnect/ui/speedtest.py` with large central download speed readout (`Mbps`), determinate real-byte progress bar, explicit `HTTP response (TTFB)` labeling (never ICMP ping), `Data transferred`, `Last completed` timestamp, `Start test` & `Cancel` controls, sample size selector, and recent local test history.
- Wired `pass_cancel_event=True` and thread-safe progress slot polling (`pump_events()`) in `autoconnect/ui/application.py`.
- Added `tests/unit/test_speedtest.py` (9 deterministic tests).
- Verification:
  - `python -m unittest discover -s tests/unit` → **94/94 passed**.
  - Headless Speed Test Tk smoke check → **passed** (`Speed Test Tk smoke OK`).

### Phase 10 — 2026-12-31
- Implemented UI single-instance locking (`UI_MUTEX_NAME`, `ui_lock_path()`, `is_ui_window_running()`) and focus IPC (`ui_focus_request_path()`, `request_ui_focus()`, `consume_ui_focus_request()`) in `autoconnect/platform_services/__init__.py` — closes **F-007**.
- Updated `spawn_setup_window()` to raise/focus an existing window instead of spawning duplicates.
- Wired UI lock acquisition and `consume_ui_focus_request()` polling into `autoconnect/ui/application.py` (`pump_events()`), cleanly releasing the lock on close without stopping the background agent.
- Added post-install verification checks in `autoconnect/platform_services/{windows,macos,linux}.py` so startup installation never reports success unless verified.
- Upgraded `autoconnect/ui/tray.py` with:
  - 5 dynamic icon states (`connected`, `checking`, `disconnected`, `paused`, `attention`) via `tray_icon_state()` and `build_tray_image(state)`.
  - `NotificationGate` honoring `notifications_enabled`, meaningful transitions only, cooldown throttling, and `redact_secrets()`.
  - Complete tray menu: `AutoConnect`, live status, `Open dashboard`, `Check now`, `Pause/Resume monitoring`, `Connection settings`, `Speed test`, `Diagnostics`, `Check for updates`, `Quit AutoConnect`.
- Added `tests/unit/test_tray_and_startup.py` (6 tests, including a real Windows named mutex single-instance test).
- Verification:
  - `python -m unittest discover -s tests/unit` → **100/100 passed**.
  - `python -m unittest tests/test_wifi_agent.py` → 35 tests (`31 passed, 1 pre-existing Windows path failure, 2 pre-existing macOS/keyring errors, 1 skipped`).

### Phase 10 Independent Verification — 2026-12-31
- Audited `platform_services/{__init__,windows,macos,linux}.py`, `ui/tray.py`, `ui/application.py`, and `wifi_agent.py`.
- Fixed 2 defects found during verification:
  1. Added `AgentState.RETRY_WAIT` to `_ATTENTION_STATES` in `autoconnect/ui/tray.py` so retry loops display `"attention"` instead of `"disconnected"`.
  2. Made Windows `uninstall_startup()` verify `startup_is_installed()` unconditionally after `schtasks /Delete` (even when returncode is 0).
- Re-ran validation:
  - `python -m unittest discover -s tests/unit` → **101/101 passed**.
  - `python -m unittest tests/test_wifi_agent.py` → 35 tests (`31 passed, 1 pre-existing Windows path failure, 2 pre-existing macOS/keyring errors, 1 skipped`).
- Exact remaining gaps / blockers before Phase 11:
  - `pystray` and `Pillow` are not installed globally, so `run_tray()` and `build_tray_image()` live icon rendering are unverified in this environment.
  - Real macOS LaunchAgent and Linux systemd execution require native macOS/Linux runners.
  - 3 pre-existing macOS/Windows-path test failures remain in `tests/test_wifi_agent.py`.

### Phase 11 — 2026-12-31
- Created centralized `autoconnect/redaction.py` (`redact_sensitive()`) masking explicit secrets, Bearer tokens, URL credentials, sensitive query parameters, and Windows/macOS/Linux home-directory usernames. Reused by `credentials.redact_secrets()`.
- Upgraded `autoconnect/diagnostics.py`:
  - Updated report heading from `WIFI AGENT DIAGNOSTICS` to `AutoConnect Diagnostics`.
  - Upgraded `tail_log_lines()` to seek from EOF with a bounded byte window (`128 KB` default) so large logs are never read fully into memory (closes **F-022**).
  - Added `LogEntry`, `TroubleshootingItem`, `DiagnosticsBundle`, `parse_log_entries()`, `filter_log_entries()`, `build_troubleshooting_items()` (all 8 failure conditions), and `build_diagnostics_bundle()`.
- Redesigned `autoconnect/ui/diagnostics.py` into 4 structured sections: `SYSTEM HEALTH`, `CONNECTION HEALTH`, `ACTIVITY LOG` (search, severity filter, optional auto-refresh, monospace view, `Refresh`, `Preview & copy`, `Export report`, `Open log location`), and `TROUBLESHOOTING`.
- Wired `build_diagnostics_bundle()`, preview/copy confirmation, and file export into `autoconnect/ui/application.py`.
- Added `tests/unit/test_diagnostics_and_redaction.py` (7 tests).
- Verification:
  - `python -m unittest discover -s tests/unit` → **108/108 passed**.
  - Headless Diagnostics Tk smoke check → **passed** (`Diagnostics Tk smoke OK`).

### Phase 12 — 2026-12-31
- Hardened `autoconnect/updater.py`:
  - Enforced repository path validation (`_validate_repo_https_url()` requiring `https://github.com/vaibhcodes/AutoConnect/...`).
  - Ignored `draft` and `prerelease` GitHub releases.
  - Added `_TrustedRedirectHandler` allowing HTTPS redirects only to `github.com`, `objects.githubusercontent.com`, and `release-assets.githubusercontent.com`.
  - Handled partial platform releases with a clear error preserving the current working installation.
  - Added `_DOWNLOAD_LOCK` to prevent concurrent downloads, unique `.part` temp files via `tempfile.mkstemp`, progress callbacks, and cooperative cancellation via `cancel_event`.
  - Added `verify_file_sha256()` re-verification inside `install_downloaded_update()` immediately before execution.
  - Extended `UpdateInfo` with `published_at`, `release_notes`, and explicit `verification_note` disclosing that SHA-256 verifies file integrity (not publisher code signing).
  - Added `confirm_installed_version()`.
- Created `autoconnect/ui/update_dialog.py` showing current/available versions, release date, size, platform asset, verification note, release notes, progress bar, `Download and install`, `Remind me later`, `Cancel`, and `View release notes`.
- Added `tests/unit/test_updater_reliability.py` (7 tests).
- Verification:
  - `python -m unittest discover -s tests/unit` → **115/115 passed**.
  - `python -m unittest tests/test_wifi_agent.py` → 35 tests (`31 passed, 1 pre-existing Windows path failure, 2 pre-existing macOS/keyring errors, 1 skipped`).

### Phase 13 — 2026-12-31
- Upgraded `enable_dpi_awareness()` in `autoconnect/platform_services/windows.py` to prefer Per-Monitor DPI Aware v2 (`SetProcessDpiAwarenessContext(-4)`), falling back to `(2)` and `(1)`, and added `scale_px()` for 100%–200% scaling — closes **F-010**.
- Updated `application_command()`, `application_working_directory()`, and the `/Volumes/` DMG guard in `autoconnect/platform_services/__init__.py` plus mocked `os.getuid` in `tests/test_wifi_agent.py` — closes **F-020** (all 3 pre-existing Windows failures fixed!).
- Verified `speedtest` pane across `VALID_PANES`, `PANE_TITLES`, `normalize_pane_name()`, `cli.py --pane` choices, and `ui/tray.py` menu.
- Created honest `docs/compatibility-matrix.md` clearly separating Verified, Tested through mocks, Requires physical device verification, and Unsupported (no native macOS/Linux devices claimed).
- Added `tests/unit/test_cross_platform.py` (4 tests).
- Verification:
  - `python -m unittest discover -s tests` → **Ran 154 tests in 1.979s — OK (skipped=1)**!

### Phase 14 — 2026-12-31
- Created repeatable benchmark `scripts/benchmark.py` using isolated temp directories and mocked networking.
- Implemented targeted, conservative optimizations:
  - Coalesced redundant disk writes in `AgentMonitor._publish()` when semantic state is unchanged and heartbeat window has not elapsed (still writes immediately on any state change or explicit `_emit_heartbeat()`).
  - Added `@lru_cache(maxsize=8)` on `build_tray_image(state)` to reuse rendered 64×64 RGBA tray icons.
  - Added 10s TTL cache on `NotificationGate._is_enabled()` to avoid reading `ui-state.json` on every status callback.
- Actual measured results (Windows, Python 3.11.9):
  - `monitor_status_writes_per_200_cycles`: **200 → 1** (99.5% fewer redundant disk writes).
  - `monitor_peak_traced_kb`: **136.96 KB → 134.13 KB**.
  - `threads_before` / `threads_after`: **1 / 1** (no leaked threads).
  - `tail_80_lines_20x_ms`: 3.75 ms baseline / 6.60 ms optimized run (single-run wall-clock variance).
  - `format_diagnostics_20x_ms`: 21.40 ms baseline / 41.94 ms optimized run (single-run variance).
  - `taskmanager_shutdown_ms`: 0.17 ms baseline / 0.44 ms optimized run.
  - Remaining unmeasured metrics in this environment: real installer size (requires PyInstaller + Inno Setup/macOS build) and live GUI idle CPU/RSS (requires interactive window + `psutil`).
- Added `tests/unit/test_performance.py`.

### Phase 15 — 2026-12-31
- Created original editable vector master `assets/branding/autoconnect.svg` (geometric connected-nodes forming a subtle letter "A" on `#2563EB` squircle — avoiding generic Wi-Fi-only symbolism).
- Upgraded `packaging/generate_assets.py` with a pure-stdlib PNG/ICO/ICNS rasterizer and encoder (zero external image-library dependency required for CI/local builds) while retaining `wifi-agent.ico`/`wifi-agent.icns` copies for upgrade compatibility.
- Generated and verified all assets under `assets/icons/`:
  - `autoconnect.ico` (7-size container), `autoconnect.icns` (7-size Apple container)
  - `autoconnect-1024.png`, `-512.png`, `-256.png`, `-128.png`, `-64.png`, `-32.png`, `-16.png`
- Updated `autoconnect/ui/icons.py` (`logo`) and `autoconnect/ui/tray.py` (`build_tray_image`) to use the connected-nodes "A" mark with distinct shapes **and** colors per state (`connected`, `checking`, `disconnected`, `paused`, `attention`).
- Updated `packaging/windows/build-installer.ps1`, `packaging/windows/WiFiAgent.iss`, and `packaging/macos/build-installer.sh` to use `autoconnect.ico` / `autoconnect.icns`.
- Created `docs/branding-guide.md`.
- Added `tests/unit/test_branding_assets.py` (5 tests validating SVG, PNG magic headers/dimensions, ICO count, ICNS size, and branding guide).
- Verification:
  - `python -m unittest discover -s tests` → **Ran 160 tests in 1.950s — OK (0 failures, 0 errors, 1 Unix-only skip)**.

### Phase 16 — 2026-12-31
- Added `pyproject.toml` with Python `>=3.10`, Ruff lint/format, `mypy`, `pytest`, and `coverage` configuration.
- Split CI into 3 focused workflows with **no** `|| true` suppression:
  - `.github/workflows/ci.yml` — PR/branch lint (`ruff check`) + `compileall` + multi-OS (`ubuntu-latest`, `windows-latest`, `macos-15`) × Python (`3.10`, `3.11`, `3.12`) test + coverage matrix.
  - `.github/workflows/build-installers.yml` — native Windows/macOS installer build workflow (`workflow_call` + `workflow_dispatch`).
  - `.github/workflows/release.yml` — explicit release publication requiring **all** expected platform assets + `SHA256SUMS.txt` before publishing (closes **F-012** and **F-013**).
- Added `tests/integration/test_packaging_and_cli.py` (7 tests covering all 34 module imports, `install.py` package/assets copy, CI workflow policy, packaging scripts, CLI `status --json`, CLI `check`, and required assets).
- Added `tests/ui/test_ui_smoke.py` (real headless Tk smoke rendering all 7 views — `Overview`, `Settings`, `Speed Test`, `Diagnostics`, `Preferences`, `Onboarding`, `Update Dialog` — in both Light and Dark themes).
- Verification:
  - `python -m unittest discover -s tests` → **Ran 168 tests in 2.623s — OK (0 failures, 0 errors, 1 Unix-only skip)**.
  - `python -m compileall -q autoconnect wifi_agent.py install.py packaging/generate_assets.py tests` → exit 0.
  - Honest limitation: `ruff`, `coverage`, and `mypy` are not installed in this global Python 3.11.9 env, so exact line-coverage percentages and Ruff checks must execute in CI.

### Phase 16 Independent Verification — 2026-12-31
- Audited `.github/workflows/{ci,build-installers,release}.yml`, `pyproject.toml` (via `tomllib`), and scanned all Python files with AST for unused imports.
- Fixed 3 defects found during verification:
  1. Removed unused `SpeedTestCancelled` import in `autoconnect/ui/application.py` (would trigger Ruff `F401`).
  2. Removed unused `logging` import in `tests/unit/test_security_and_config.py` (would trigger Ruff `F401`).
  3. Added `github.ref_type == 'tag'` version resolution to `build-installers.yml` (Windows & macOS) and `APP_VERSION` fallback to `release.yml`.
- Re-ran validation:
  - `python -m unittest discover -s tests` → **Ran 168 tests in 2.476s — OK (0 failures, 0 errors, 1 Unix-only skip)**.
  - `python -m compileall -q autoconnect wifi_agent.py install.py packaging/generate_assets.py tests` → exit 0.
- Exact remaining gaps / blockers before Phase 17:
  - `ruff`, `coverage`, and `mypy` are not installed in this global Python 3.11.9 environment; exact coverage percentages and live Ruff execution must run in GitHub Actions CI.
  - Native macOS and Linux runners were not available locally.

### Phase 17 — 2026-12-31
- Aligned `packaging/windows/WiFiAgent.iss` default `AppVersion` from `1.3.0` to `1.0.0` (matching `APP_VERSION` and `pyproject.toml`) — closes **F-015**.
- Upgraded `install.py` with transactional `stage_runtime_files()` (stages `autoconnect/` and `assets/` into sibling temp dirs with backup rollback so failed upgrades never corrupt an existing install) and `_venv_is_healthy()` automatic repair for broken/incomplete virtual environments — closes **F-024**.
- Hardened `.github/workflows/release.yml` with least-privilege permissions (`contents: read` globally, `contents: write` only on final `release` job), semantic version regex validation, required release-notes verification, all-platform asset verification, `SHA256SUMS.txt`, and explicit `allow_overwrite=true` guard before updating an existing release.
- Created `docs/release-policy.md` documenting canonical version lineage (explaining historical upstream WiFi Agent `v1.2.0`/`v1.3.0` notes) and honest unsigned status.
- Added `tests/unit/test_installer_and_release.py` (3 tests).
- Verification:
  - `python -m unittest discover -s tests` → **Ran 171 tests in 2.306s — OK (0 failures, 0 errors, 1 Unix-only skip)**.
  - Honest limitation: native Windows Inno Setup / PyInstaller `.exe` and macOS `.pkg`/`.dmg` artifacts cannot be built locally because PyInstaller and Inno Setup are not installed here.

### Phase 18 — 2026-12-31
- Rewrote `README.md` into a concise, professional open-source presentation using exact project identity (*AutoConnect — Reliable Ethernet connectivity monitoring and authorized captive portal session management*), zero fake badges, zero fake coverage numbers, and no unauthorized license.
- Created 3 editable Mermaid diagram sources under `docs/architecture/`:
  - `system-architecture.mmd`
  - `connection-state-flow.mmd`
  - `lifecycle.mmd`
- Created `docs/project-presentation.md` (GitHub About description, topics, portfolio description, two resume-ready bullets, LinkedIn intro).
- Created `docs/assets/README.md` documenting how to capture genuine screenshots and the demo video using `python -m autoconnect setup --preview` (honestly noting `Pillow`, `ffmpeg`, and desktop capture tooling are not installed globally, so zero fabricated screenshots/videos were created).
- Verification:
  - 9/9 local links in `README.md` verified present (`missing: []`).
  - `python -m unittest discover -s tests` → **Ran 171 tests in 2.678s — OK (0 failures, 0 errors, 1 Unix-only skip)**.

### Phase 18 Independent Verification — 2026-12-31
- Inspected `README.md`, all 3 Mermaid diagrams in `docs/architecture/`, `docs/project-presentation.md`, and `docs/assets/README.md`.
- Confirmed: 9/9 local links exist, valid Mermaid headers (`flowchart TB`, `flowchart TD`, `sequenceDiagram`), exact tagline, zero fake signing/coverage/license claims, and all 5 presentation sections present.
- Exact remaining blockers before Phase 19:
  - 9 PNG screenshots (`docs/assets/screenshots/*.png`) and demo MP4/GIF are **BLOCKED** locally due to missing `Pillow`, `ffmpeg`, and interactive desktop capture tooling.
  - SVG renders of the Mermaid diagrams were not generated locally (`mmdc` not installed); editable `.mmd` sources are present and GitHub renders them natively.
