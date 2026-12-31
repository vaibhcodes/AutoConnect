"""Main Tkinter dashboard application with left navigation sidebar and design system."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import sys
import time
from typing import Any

from autoconnect.config import load_config, save_config, validate_config
from autoconnect.connectivity import active_interfaces, internet_available, portal_port_open, wired_interfaces
from autoconnect.constants import APP_DISPLAY_NAME, APP_VERSION, DEFAULT_CONFIG, log_path
from autoconnect.credentials import (
    KeyringError,
    credential_backend_ready,
    delete_credentials,
    ensure_dependencies,
    save_settings_transaction,
)
from autoconnect.diagnostics import build_diagnostics_bundle, format_diagnostics
from autoconnect.overview_model import (
    ActivityEvent,
    build_overview_model,
    parse_recent_activity,
)
from autoconnect.platform_services import (
    SingleInstance,
    UI_MUTEX_NAME,
    consume_ui_focus_request,
    initial_setup_complete,
    install_startup,
    open_log_location,
    request_ui_focus,
    startup_is_installed,
    ui_lock_path,
    uninstall_startup,
)
from autoconnect.exceptions import SingleInstanceError
from autoconnect.platform_services.windows import enable_dpi_awareness
from autoconnect.speedtest import (
    DEFAULT_TRANSFER_MB,
    append_speedtest_history,
    format_bytes_human,
    load_speedtest_history,
    run_speed_test as execute_speed_test,
)
from autoconnect.state import (
    load_ui_state,
    read_status,
    request_agent_control,
    request_external_check,
    save_ui_state,
    snapshot_process_running,
)
from autoconnect.tasks import TaskManager
from autoconnect.ui.components import NavItem, create_notification_banner
from autoconnect.ui.diagnostics import build_diagnostics_tab
from autoconnect.ui.icons import draw_icon
from autoconnect.ui.onboarding import header_subtitle_text, password_hint_text, startup_description
from autoconnect.ui.overview import build_overview_tab
from autoconnect.ui.preferences import build_preferences_tab
from autoconnect.ui.settings import build_settings_tab
from autoconnect.ui.speedtest import build_speedtest_tab
from autoconnect.ui.theme import (
    THEME_MODES,
    build_palette,
    configure_styles,
    initial_window_geometry,
)
from autoconnect.updater import UpdateInfo, check_for_update, download_update, install_downloaded_update

VALID_PANES = ("overview", "connection", "speedtest", "diagnostics", "preferences")
PANE_ALIASES = {
    "general": "overview",
    "overview": "overview",
    "settings": "connection",
    "connection": "connection",
    "speedtest": "speedtest",
    "diagnostics": "diagnostics",
    "preferences": "preferences",
}
PANE_TITLES = {
    "overview": "Overview",
    "connection": "Connection",
    "speedtest": "Speed Test",
    "diagnostics": "Diagnostics",
    "preferences": "Preferences",
}


def normalize_pane_name(value: str | None) -> str:
    """Normalize a stored or CLI pane identifier to one of ``VALID_PANES``."""
    return PANE_ALIASES.get(str(value or "").strip().casefold(), "overview")


def preview_fixture_snapshot() -> dict[str, Any]:
    """Local-only fixture snapshot used by ``--preview`` mode (no network/credentials)."""
    return {
        "state": "INTERNET_AVAILABLE",
        "phase": "online",
        "message": "Preview mode — Portal session connected; internet available",
        "ethernet_connected": True,
        "interfaces": ["Ethernet"],
        "configured_interface": "auto",
        "portal_port_open": True,
        "portal_authenticated": True,
        "internet_available": True,
        "last_check_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "process_id": 0,
    }


def show_setup_ui(
    initial_pane: str | None = None,
    *,
    check_updates_on_open: bool = False,
    preview_mode: bool = False,
    theme_override: str | None = None,
) -> int:
    if not preview_mode:
        ensure_dependencies()
    ui_lock: SingleInstance | None = None
    if not preview_mode:
        candidate_lock = SingleInstance(target_lock_path=ui_lock_path(), mutex_name=UI_MUTEX_NAME)
        try:
            candidate_lock.__enter__()
            ui_lock = candidate_lock
        except SingleInstanceError:
            request_ui_focus(initial_pane, check_updates=check_updates_on_open)
            return 0
    try:
        import tkinter as tk
        from tkinter import messagebox, ttk
    except ImportError:
        print("Tkinter is not installed. On Debian/Ubuntu, install python3-tk, then retry.", file=sys.stderr)
        return 2

    if sys.platform == "win32":
        enable_dpi_awareness()

    ui_state = {} if preview_mode else load_ui_state()
    stored_theme = theme_override or str(ui_state.get("theme_mode", "system"))
    if stored_theme not in THEME_MODES:
        stored_theme = "system"

    configuration_warning = ""
    if preview_mode:
        config = validate_config({**DEFAULT_CONFIG, "username": "preview-user"})
        startup_detected = True
        setup_required = {"value": False}
    else:
        try:
            config = load_config()
        except (OSError, RuntimeError, ValueError) as exc:
            config = validate_config(DEFAULT_CONFIG)
            configuration_warning = f"The saved configuration could not be loaded and must be repaired: {exc}"
        startup_detected = startup_is_installed()
        setup_required = {"value": not initial_setup_complete(config, startup_detected)}

    root = tk.Tk()
    is_macos = sys.platform == "darwin"
    width, height, min_w, min_h = initial_window_geometry(root.winfo_screenwidth(), root.winfo_screenheight())
    root.title(f"{APP_DISPLAY_NAME} (Preview)" if preview_mode else ("AutoConnect Settings" if is_macos else APP_DISPLAY_NAME))
    root.geometry(f"{width}x{height}")
    root.minsize(min_w, min_h)
    root.resizable(True, True)

    colors = build_palette(root, is_macos=is_macos, theme_mode=stored_theme)
    configure_styles(root, colors, is_macos=is_macos)

    if not is_macos:
        icon = tk.PhotoImage(width=32, height=32)
        icon.put(colors["primary"], to=(3, 3, 29, 29))
        icon.put("#ffffff", to=(9, 10, 23, 13))
        icon.put("#ffffff", to=(12, 16, 20, 19))
        icon.put("#ffffff", to=(15, 22, 18, 25))
        root.iconphoto(True, icon)

    tasks = TaskManager(max_workers=4)
    lifecycle = {"closing": False}
    after_ids: dict[str, str] = {}
    current_pane = {"value": "overview"}

    def widget_alive() -> bool:
        if lifecycle["closing"]:
            return False
        try:
            return bool(root.winfo_exists())
        except tk.TclError:
            return False

    def schedule_after(name: str, delay_ms: int, callback) -> None:
        if not widget_alive():
            return
        previous = after_ids.pop(name, None)
        if previous is not None:
            try:
                root.after_cancel(previous)
            except tk.TclError:
                pass

        def wrapper() -> None:
            after_ids.pop(name, None)
            if widget_alive():
                callback()

        after_ids[name] = root.after(delay_ms, wrapper)

    def on_close() -> None:
        lifecycle["closing"] = True
        for timer_id in list(after_ids.values()):
            try:
                root.after_cancel(timer_id)
            except tk.TclError:
                pass
        after_ids.clear()
        tasks.shutdown(wait=False)
        try:
            root.destroy()
        except tk.TclError:
            pass

    root.protocol("WM_DELETE_WINDOW", on_close)

    speedtest_progress_slot: dict[str, Any] = {"stage": "", "bytes": 0, "total": 0, "dirty": False}

    def pump_events() -> None:
        tasks.drain_events(widget_alive=widget_alive)
        if speedtest_progress_slot["dirty"] and widget_alive():
            speedtest_progress_slot["dirty"] = False
            stage = speedtest_progress_slot["stage"]
            got = int(speedtest_progress_slot["bytes"])
            total = max(1, int(speedtest_progress_slot["total"]))
            pct = min(100.0, (got / total) * 100.0)
            speedtest_status.set(stage)
            transferred_value.set(format_bytes_human(got))
            speedtest_refs["progress"].configure(value=pct)
        if not preview_mode:
            focus_req = consume_ui_focus_request()
            if focus_req is not None and widget_alive():
                try:
                    root.deiconify()
                    root.lift()
                    root.focus_force()
                except tk.TclError:
                    pass
                requested = str(focus_req.get("pane") or "").strip()
                if requested:
                    select_pane(requested)
                if focus_req.get("check_updates"):
                    schedule_after("update_check_focus", 150, check_updates)
        if widget_alive():
            schedule_after("event_pump", 50, pump_events)

    def persist_ui_state(updates: dict[str, Any]) -> None:
        if preview_mode:
            return
        ui_state.update(updates)
        snapshot_state = dict(ui_state)
        tasks.submit(
            "save-ui-state",
            lambda st=snapshot_state: save_ui_state(st),
            show_errors=False,
            allow_duplicate=True,
            timeout_seconds=5.0,
        )

    # Root shell: left sidebar | 1px border | scrollable/adaptive content column
    shell = ttk.Frame(root, style="App.TFrame")
    shell.pack(fill="both", expand=True)

    sidebar = tk.Frame(shell, background=colors["sidebar"], width=220, padx=12, pady=18)
    sidebar.pack(side="left", fill="y")
    sidebar.pack_propagate(False)

    tk.Frame(shell, background=colors["border"], width=1).pack(side="left", fill="y")

    content_outer = ttk.Frame(shell, style="App.TFrame", padding=(24, 20, 24, 20))
    content_outer.pack(side="left", fill="both", expand=True)

    # Brand header inside sidebar
    brand = tk.Frame(sidebar, background=colors["sidebar"], padx=6, pady=4)
    brand.pack(fill="x", pady=(0, 18))
    logo_canvas = tk.Canvas(brand, width=26, height=26, highlightthickness=0, background=colors["sidebar"])
    logo_canvas.pack(side="left", padx=(0, 10))
    draw_icon(logo_canvas, "logo", colors["primary"], size=26)
    tk.Label(
        brand,
        text=APP_DISPLAY_NAME,
        background=colors["sidebar"],
        foreground=colors["text"],
        font=("Segoe UI" if sys.platform == "win32" else "Helvetica", 13, "bold"),
    ).pack(side="left")

    nav_container = tk.Frame(sidebar, background=colors["sidebar"])
    nav_container.pack(fill="x")

    # Bottom sidebar area: version, update indicator, help
    sidebar_footer = tk.Frame(sidebar, background=colors["sidebar"], padx=6)
    sidebar_footer.pack(side="bottom", fill="x")
    tk.Frame(sidebar_footer, background=colors["border"], height=1).pack(fill="x", pady=(0, 10))
    version_label = tk.Label(
        sidebar_footer,
        text=f"Version {APP_VERSION}",
        background=colors["sidebar"],
        foreground=colors["muted"],
        font=("Segoe UI" if sys.platform == "win32" else "Helvetica", 9),
        anchor="w",
    )
    version_label.pack(fill="x", pady=(0, 4))
    update_meta_var = tk.StringVar(value="Preview fixtures active" if preview_mode else "Up to date")
    tk.Label(
        sidebar_footer,
        textvariable=update_meta_var,
        background=colors["sidebar"],
        foreground=colors["muted"],
        font=("Segoe UI" if sys.platform == "win32" else "Helvetica", 9),
        anchor="w",
    ).pack(fill="x", pady=(0, 8))

    # Content header with contextual refresh action on the right
    header = ttk.Frame(content_outer, style="App.TFrame")
    header.pack(fill="x", pady=(0, 16))
    header_copy = ttk.Frame(header, style="App.TFrame")
    header_copy.pack(side="left", fill="x", expand=True)
    page_heading = tk.StringVar(value="Overview")
    ttk.Label(header_copy, textvariable=page_heading, style="Header.TLabel").pack(anchor="w")
    header_subtitle = tk.StringVar(
        value="UI preview mode using local fixture data (no credentials or network accessed)"
        if preview_mode
        else header_subtitle_text(setup_required=setup_required["value"])
    )
    ttk.Label(header_copy, textvariable=header_subtitle, style="Subtitle.TLabel").pack(anchor="w", pady=(2, 0))
    header_refresh_btn = ttk.Button(
        header,
        text="Refresh",
        style="Action.TButton",
        command=lambda: refresh_status() if current_pane["value"] == "overview" else refresh_diagnostics() if current_pane["value"] == "diagnostics" else refresh_interfaces(),
    )
    header_refresh_btn.pack(side="right", anchor="center")

    if preview_mode:
        preview_var = tk.StringVar(value="Preview Mode: Showing simulated connectivity data. Changes are not persisted.")
        banner, _ = create_notification_banner(content_outer, preview_var, colors=colors, tone="info")
        banner.pack(fill="x", pady=(0, 12))

    pages_host = ttk.Frame(content_outer, style="App.TFrame")
    pages_host.pack(fill="both", expand=True)

    overview_tab = ttk.Frame(pages_host, style="App.TFrame")
    settings_tab = ttk.Frame(pages_host, style="App.TFrame")
    speedtest_tab = ttk.Frame(pages_host, style="App.TFrame")
    diagnostics_tab = ttk.Frame(pages_host, style="App.TFrame")
    preferences_tab = ttk.Frame(pages_host, style="App.TFrame")
    page_frames = {
        "overview": overview_tab,
        "connection": settings_tab,
        "speedtest": speedtest_tab,
        "diagnostics": diagnostics_tab,
        "preferences": preferences_tab,
    }

    username = tk.StringVar(value=str(config["username"]))
    password = tk.StringVar()
    scheme = tk.StringVar(value=str(config.get("portal_scheme", "https")))
    host = tk.StringVar(value=str(config["portal_host"]))
    port = tk.StringVar(value=str(config["portal_port"]))
    interval = tk.StringVar(value=str(config["check_interval_seconds"]))
    max_backoff = tk.StringVar(value=str(config["login_backoff_max_seconds"]))
    interface = tk.StringVar(value=str(config.get("network_interface", "auto")))
    insecure = tk.BooleanVar(value=bool(config.get("allow_self_signed_portal", False)))
    ca_bundle = tk.StringVar(value=str(config.get("portal_ca_bundle", "")))
    show_password = tk.BooleanVar(value=False)
    theme_mode_var = tk.StringVar(value=stored_theme)
    start_at_login_var = tk.BooleanVar(value=startup_detected)
    notifications_var = tk.BooleanVar(value=bool(ui_state.get("notifications_enabled", True)))
    close_behavior_var = tk.StringVar(value=str(ui_state.get("close_behavior", "keep_monitoring")))
    auto_update_var = tk.BooleanVar(value=bool(ui_state.get("auto_update_check", True)))
    log_level_var = tk.StringVar(value=str(ui_state.get("log_level", "INFO")))
    password_hint = tk.StringVar(value=password_hint_text(setup_required=setup_required["value"]))
    status_title = tk.StringVar(value="Loading agent status…")
    status_detail = tk.StringVar(value="Waiting for the first status snapshot")
    runtime_value = tk.StringVar(value="Checking…")
    startup_value = tk.StringVar(value="Checking…")
    ethernet_value = tk.StringVar(value="Not checked")
    portal_value = tk.StringVar(value="Not checked")
    internet_value = tk.StringVar(value="Not checked")
    last_check_value = tk.StringVar(value="Never")
    feedback_value = tk.StringVar(value="Settings are stored locally; the password remains in the OS credential vault.")
    speedtest_status = tk.StringVar(value="Idle")
    download_value = tk.StringVar(value="—")
    latency_value = tk.StringVar(value="—")
    tested_at_value = tk.StringVar(value="Never")
    transfer_size_var = tk.StringVar(value=f"{DEFAULT_TRANSFER_MB} MB")
    transferred_value = tk.StringVar(value="—")
    duration_value = tk.StringVar(value="")
    speedtest_detail_var = tk.StringVar(value="Select sample size and click Start test. Tests only run when you start them.")
    feedback_override_until = {"value": 0.0}
    startup_installed = {"value": startup_detected}
    agent_running = {"value": preview_mode}

    nav_items: dict[str, NavItem] = {}

    def select_pane(pane: str) -> None:
        normalized = normalize_pane_name(pane)
        if setup_required["value"] and normalized not in {"connection", "preferences"}:
            normalized = "connection"
        current_pane["value"] = normalized
        for frame in page_frames.values():
            frame.pack_forget()
        page_frames[normalized].pack(fill="both", expand=True)
        for key, item in nav_items.items():
            item.set_active(key == normalized)
        page_heading.set("Initial Setup" if (setup_required["value"] and normalized == "connection") else PANE_TITLES[normalized])
        root.title(f"{APP_DISPLAY_NAME} — {PANE_TITLES[normalized]}")
        persist_ui_state({"last_pane": normalized})
        if normalized == "diagnostics":
            refresh_diagnostics()

    for key, label, icon_name in (
        ("overview", "Overview", "overview"),
        ("connection", "Connection", "connection"),
        ("speedtest", "Speed Test", "speedtest"),
        ("diagnostics", "Diagnostics", "diagnostics"),
        ("preferences", "Preferences", "preferences"),
    ):
        item = NavItem(
            nav_container,
            label=label,
            icon_name=icon_name,
            colors=colors,
            on_click=lambda target=key: select_pane(target),
        )
        item.frame.pack(fill="x", pady=2)
        nav_items[key] = item

    def show_help() -> None:
        messagebox.showinfo(
            "Help & Support",
            "AutoConnect monitors your Ethernet connection and Sophos/Cyberoam portal session.\n\n"
            "• Use Connection to configure portal HTTPS/CA settings.\n"
            "• Use Diagnostics to copy sanitized logs without passwords.",
        )

    help_nav = NavItem(
        sidebar_footer,
        label="Help & support",
        icon_name="help",
        colors=colors,
        on_click=show_help,
    )
    help_nav.frame.pack(fill="x")

    def handle_overview_action(action_key: str) -> None:
        if action_key == "check":
            check_now()
        elif action_key == "refresh":
            refresh_status()
        elif action_key == "settings":
            select_pane("connection")
        elif action_key == "speedtest":
            select_pane("speedtest")
        elif action_key == "install":
            install()
        elif action_key in {"pause", "resume"}:
            if preview_mode:
                set_feedback(f"Preview mode: simulated {action_key}.")
                return
            tasks.submit(
                "agent-control",
                lambda cmd=action_key: request_agent_control(cmd),
                on_success=lambda _r, cmd=action_key: set_feedback(
                    "Monitoring paused." if cmd == "pause" else "Monitoring resumed."
                ),
                on_error=lambda msg: messagebox.showerror("Control failed", msg),
                title="Agent control failed",
                timeout_seconds=5.0,
            )

    overview_refs = build_overview_tab(
        overview_tab,
        colors=colors,
        on_action=handle_overview_action,
    )
    def cancel_speed_test_action() -> None:
        if tasks.cancel("speedtest"):
            speedtest_status.set("Cancelled")
            speedtest_detail_var.set("Speed test cancelled. Previous completed result preserved.")
            speedtest_refs["progress"].configure(value=0)
            set_button_state(speedtest_button, True)
            set_button_state(speedtest_cancel_button, False)

    speedtest_refs = build_speedtest_tab(
        speedtest_tab,
        speedtest_status=speedtest_status,
        download_value=download_value,
        latency_value=latency_value,
        tested_at_value=tested_at_value,
        transfer_size_var=transfer_size_var,
        transferred_value=transferred_value,
        duration_value=duration_value,
        detail_message_var=speedtest_detail_var,
        on_cancel=cancel_speed_test_action,
    )
    speedtest_cancel_button = speedtest_refs["cancel_button"]
    if not preview_mode:
        speedtest_refs["render_history"](load_speedtest_history())

    def refresh_interfaces() -> None:
        if preview_mode:
            settings_refs["interface_box"].configure(values=["auto", "Ethernet", "Wi-Fi"])
            return

        def on_loaded(interfaces_list: list[str]) -> None:
            choices = ["auto"] + interfaces_list
            if interface.get() not in choices:
                choices.append(interface.get())
            settings_refs["interface_box"].configure(values=choices)

        tasks.submit(
            "refresh-interfaces",
            active_interfaces,
            on_success=on_loaded,
            on_error=lambda msg: messagebox.showerror("Could not list interfaces", msg),
            title="Could not list interfaces",
            timeout_seconds=12.0,
        )

    def on_remove_credential() -> None:
        if preview_mode:
            set_feedback("Preview mode: credential removal is disabled.")
            return
        target_user = str(config.get("username", "")).strip()
        if not target_user:
            messagebox.showinfo("No saved credential", "No username is currently saved.")
            return
        if not messagebox.askyesno(
            "Remove saved password",
            f"Remove the saved password for '{target_user}' from the OS credential vault?",
        ):
            return
        tasks.submit(
            "delete-credential",
            lambda: delete_credentials(target_user, confirmed=True),
            on_success=lambda removed: set_feedback(
                "Saved password removed." if removed else "No saved password was found."
            ),
            on_error=lambda msg: messagebox.showerror("Could not remove password", msg),
            title="Could not remove password",
            timeout_seconds=10.0,
        )

    settings_refs = build_settings_tab(
        root,
        None,
        settings_tab,
        colors=colors,
        username=username,
        password=password,
        scheme=scheme,
        host=host,
        port=port,
        interval=interval,
        max_backoff=max_backoff,
        interface=interface,
        insecure=insecure,
        ca_bundle=ca_bundle,
        show_password=show_password,
        password_hint=password_hint,
        feedback_value=feedback_value,
        on_refresh_interfaces=refresh_interfaces,
        on_remove_credential=on_remove_credential,
        is_visible=lambda: current_pane["value"] == "connection",
    )

    diag_auto_refresh_var = tk.BooleanVar(value=False)

    def _build_export_text() -> str:
        snap = preview_fixture_snapshot() if preview_mode else read_status()
        return format_diagnostics(snap, startup_installed=startup_installed["value"])

    def preview_and_copy_diagnostics() -> None:
        report = _build_export_text()
        if messagebox.askyesno(
            "Copy sanitized diagnostics",
            "AutoConnect Diagnostics removes passwords, tokens, URL secrets, and home-directory usernames.\n\nCopy report to clipboard now?",
        ):
            root.clipboard_clear()
            root.clipboard_append(report)
            set_feedback("Sanitized diagnostics copied to clipboard.")

    def export_diagnostics_file() -> None:
        from tkinter import filedialog

        target = filedialog.asksaveasfilename(
            title="Export sanitized diagnostics",
            defaultextension=".txt",
            initialfile="autoconnect-diagnostics.txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
        )
        if not target:
            return
        try:
            Path(target).write_text(_build_export_text(), encoding="utf-8")
            set_feedback("Sanitized diagnostics exported.")
        except OSError as exc:
            messagebox.showerror("Export failed", str(exc))

    diagnostic_refs = build_diagnostics_tab(
        diagnostics_tab,
        colors=colors,
        is_macos=is_macos,
        on_refresh=lambda: refresh_diagnostics(),
        on_open_logs=lambda: safe_open_logs(),
        on_preview_copy=preview_and_copy_diagnostics,
        on_export=export_diagnostics_file,
        auto_refresh_var=diag_auto_refresh_var,
    )

    def on_theme_change() -> None:
        selected = theme_mode_var.get()
        persist_ui_state({"theme_mode": selected})
        set_feedback(f"Theme set to '{selected}'. Reopen AutoConnect to apply across all surfaces.", seconds=6)

    def safe_open_logs() -> None:
        if preview_mode:
            messagebox.showinfo("Preview mode", "Logs are disabled in UI preview mode.")
            return
        try:
            open_log_location()
        except OSError as exc:
            messagebox.showerror("Could not open logs", str(exc))

    def check_updates(interactive: bool = True) -> None:
        if preview_mode:
            if interactive:
                messagebox.showinfo("Preview mode", "Update checks are disabled in UI preview mode.")
            return
        if sys.platform not in {"win32", "darwin"}:
            if interactive:
                messagebox.showinfo(
                    "Updates",
                    "Automatic updates are available in the native Windows and macOS installations.",
                )
            return

        if interactive:
            set_button_state(update_button, False)

        def checked(update: UpdateInfo | None) -> None:
            if update is None:
                update_meta_var.set("Up to date")
                if interactive:
                    messagebox.showinfo("No updates", f"AutoConnect {APP_VERSION} is the latest version.")
                return
            update_meta_var.set(f"Update {update.version} available")
            should_install = messagebox.askyesno(
                "Update available",
                f"AutoConnect {update.version} is available.\n\n"
                "Download, verify, and install it now? Your credentials and settings will be kept.",
            )
            if not should_install:
                return

            set_button_state(update_button, False)

            def downloaded(installer: Path) -> None:
                if sys.platform == "win32":
                    messagebox.showinfo(
                        "Installing update",
                        "AutoConnect will close while the verified update installs, then restart in the notification area.",
                    )
                    install_downloaded_update(installer)
                    on_close()
                    return
                tasks.submit(
                    "update-install",
                    lambda: install_downloaded_update(installer),
                    on_success=lambda _r: on_close(),
                    on_error=lambda msg: messagebox.showerror("Update installation failed", msg),
                    on_finally=lambda: set_button_state(update_button, True),
                    title="Update installation failed",
                    timeout_seconds=120.0,
                )

            tasks.submit(
                "update-download",
                lambda: download_update(update),
                on_success=downloaded,
                on_error=lambda msg: messagebox.showerror("Update download failed", msg),
                on_finally=lambda: set_button_state(update_button, True),
                title="Update download failed",
                timeout_seconds=180.0,
            )

        def on_check_error(msg: str) -> None:
            if interactive:
                messagebox.showerror("Update check failed", msg)

        tasks.submit(
            "update-check",
            check_for_update,
            on_success=checked,
            on_error=on_check_error,
            on_finally=lambda: set_button_state(update_button, True) if not tasks.is_running("update-download") else None,
            title="Update check failed",
            show_errors=interactive,
            timeout_seconds=25.0,
        )

    def on_preference_change() -> None:
        persist_ui_state({
            "notifications_enabled": bool(notifications_var.get()),
            "close_behavior": close_behavior_var.get(),
            "auto_update_check": bool(auto_update_var.get()),
            "log_level": log_level_var.get(),
        })

    def on_startup_toggle() -> None:
        if start_at_login_var.get():
            install()
        else:
            uninstall()

    build_preferences_tab(
        preferences_tab,
        colors=colors,
        theme_mode_var=theme_mode_var,
        app_version=APP_VERSION,
        on_theme_change=on_theme_change,
        on_open_logs=safe_open_logs,
        on_check_updates=check_updates,
        start_at_login_var=start_at_login_var,
        on_startup_toggle=on_startup_toggle,
        notifications_var=notifications_var,
        close_behavior_var=close_behavior_var,
        auto_update_var=auto_update_var,
        log_level_var=log_level_var,
        on_preference_change=on_preference_change,
    )

    apply_overview_model = overview_refs["apply_model"]
    overview_action_buttons = overview_refs["action_buttons"]
    install_button = overview_action_buttons["install"]
    remove_button = ttk.Button(
        overview_tab,
        text="Remove from Login" if is_macos else "Remove",
        command=uninstall,
        style="Danger.TButton",
    )
    update_button = ttk.Button(
        preferences_tab,
        text="Check for Updates…" if is_macos else "Check for updates",
        command=check_updates,
        style="Action.TButton",
    )
    speedtest_button = speedtest_refs["speedtest_button"]
    password_entry = settings_refs["password_entry"]
    settings_actions = settings_refs["settings_actions"]
    diagnostic_text = diagnostic_refs["diagnostic_text"]
    diagnostic_actions = diagnostic_refs["diagnostic_actions"]

    def set_button_state(button, enabled: bool) -> None:
        if not widget_alive():
            return
        try:
            button.configure(state="normal" if enabled else "disabled")
        except tk.TclError:
            pass

    def candidate_config() -> dict[str, Any]:
        return validate_config(
            {
                **config,
                "username": username.get(),
                "portal_scheme": scheme.get(),
                "portal_host": host.get(),
                "portal_port": port.get(),
                "check_interval_seconds": interval.get(),
                "login_backoff_max_seconds": max_backoff.get(),
                "network_interface": interface.get(),
                "allow_self_signed_portal": insecure.get(),
                "portal_ca_bundle": ca_bundle.get(),
            },
            require_username=True,
        )

    def set_feedback(message: str, *, seconds: int = 5) -> None:
        feedback_value.set(message)
        feedback_override_until["value"] = time.monotonic() + seconds

    def save(*, on_done=None) -> None:
        if preview_mode:
            set_feedback("Preview mode: settings are not written to disk.")
            return
        new_password = password.get()
        previous_username = str(config.get("username", ""))
        expected_revision = int(config.get("config_revision", 0) or 0)
        try:
            normalized = candidate_config()
        except (OSError, ValueError, RuntimeError, KeyringError) as exc:
            messagebox.showerror("Could not save", str(exc))
            return

        set_button_state(save_button, False)
        set_button_state(save_install_button, False)
        set_feedback("Saving settings securely…", seconds=15)

        def work() -> dict[str, Any]:
            previous_portal = (
                f"{config.get('portal_scheme', 'https')}://{config.get('portal_host', '')}:{config.get('portal_port', 8090)}"
                if config.get("portal_host")
                else ""
            )
            return save_settings_transaction(
                normalized,
                new_password=new_password,
                previous_username=previous_username,
                previous_portal=previous_portal,
                expected_revision=expected_revision,
                config_saver=lambda cfg, expected_revision=None: save_config(
                    cfg, expected_revision=expected_revision
                ),
            )

        def on_saved(saved: dict[str, Any]) -> None:
            config.clear()
            config.update(saved)
            password.set("")
            request_external_check()
            set_feedback("Settings saved securely. The running agent has been asked to reload them.")
            if on_done is not None:
                on_done()

        def on_error(message: str) -> None:
            messagebox.showerror("Could not save", message)
            set_feedback(f"Save failed: {message}", seconds=8)

        def on_finally() -> None:
            if not tasks.is_running("install"):
                set_button_state(save_button, True)
                set_button_state(save_install_button, True)

        tasks.submit(
            "save",
            work,
            on_success=on_saved,
            on_error=on_error,
            on_finally=on_finally,
            title="Could not save",
            timeout_seconds=20.0,
        )

    def install() -> None:
        if preview_mode:
            set_feedback("Preview mode: startup installation is disabled.")
            return

        def start_install_task() -> None:
            set_button_state(install_button, False)
            set_button_state(save_install_button, False)
            set_button_state(remove_button, False)

            def installed(message: str) -> None:
                startup_installed["value"] = True
                startup_value.set(startup_description(True, is_macos=is_macos))
                set_feedback(message, seconds=8)
                if setup_required["value"]:
                    setup_required["value"] = False
                    password_hint.set(password_hint_text(setup_required=False))
                    header_subtitle.set(header_subtitle_text(setup_required=False))
                    select_pane("overview")
                messagebox.showinfo("Service installed", message)

            def cleanup() -> None:
                set_button_state(install_button, True)
                set_button_state(save_install_button, True)
                set_button_state(remove_button, True)
                set_button_state(save_button, True)

            tasks.submit(
                "install",
                install_startup,
                on_success=installed,
                on_error=lambda msg: messagebox.showerror("Installation failed", msg),
                on_finally=cleanup,
                title="Installation failed",
                timeout_seconds=30.0,
            )

        save(on_done=start_install_task)

    def uninstall() -> None:
        if preview_mode:
            set_feedback("Preview mode: startup removal is disabled.")
            return
        if not messagebox.askyesno(
            "Remove startup service",
            "Stop AutoConnect and remove it from startup? Saved settings and credentials will be kept.",
        ):
            return
        set_button_state(remove_button, False)
        set_button_state(install_button, False)

        def uninstalled(message: str) -> None:
            startup_installed["value"] = False
            startup_value.set(startup_description(False, is_macos=is_macos))
            set_feedback(message, seconds=8)
            messagebox.showinfo("Service removed", message)

        def cleanup() -> None:
            set_button_state(remove_button, True)
            set_button_state(install_button, True)

        tasks.submit(
            "uninstall",
            uninstall_startup,
            on_success=uninstalled,
            on_error=lambda msg: messagebox.showerror("Removal failed", msg),
            on_finally=cleanup,
            title="Removal failed",
            timeout_seconds=30.0,
        )

    def test_now() -> None:
        if preview_mode:
            set_feedback("Preview mode: simulated test — Ethernet connected, portal reachable, internet available.")
            return
        try:
            normalized = candidate_config()
        except (ValueError, RuntimeError) as exc:
            messagebox.showerror("Cannot test these settings", str(exc))
            return
        set_button_state(test_button, False)
        set_feedback("Testing the selected interface, portal port, and internet access…", seconds=20)

        def work() -> tuple[list[str], bool | None, bool | None]:
            wired = wired_interfaces(str(normalized["network_interface"]))
            open_ = portal_port_open(str(normalized["portal_host"]), int(normalized["portal_port"])) if wired else None
            online = internet_available() if wired else None
            return wired, open_, online

        def tested(result: tuple[list[str], bool | None, bool | None]) -> None:
            wired, open_, online = result
            ethernet_value.set("Connected" if wired else "Disconnected")
            portal_value.set("Reachable" if open_ is True else "Unreachable" if open_ is False else "Not checked")
            internet_value.set("Available" if online is True else "Unavailable" if online is False else "Not checked")
            set_feedback(
                f"Test complete — interface: {', '.join(wired) if wired else 'none'}; "
                f"portal: {portal_value.get().lower()}; internet: {internet_value.get().lower()}.",
                seconds=10,
            )

        tasks.submit(
            "test-connection",
            work,
            on_success=tested,
            on_error=lambda msg: messagebox.showerror("Connection test failed", msg),
            on_finally=lambda: set_button_state(test_button, True),
            title="Connection test failed",
            timeout_seconds=25.0,
        )

    def check_now() -> None:
        if preview_mode:
            set_feedback("Preview mode: simulated check completed.")
            return
        if not agent_running["value"]:
            messagebox.showwarning("Agent is not running", "Install or start AutoConnect before requesting an immediate check.")
            return
        tasks.submit(
            "request-check",
            request_external_check,
            on_success=lambda _res: set_feedback("Immediate check requested. Live status will update when the agent finishes."),
            on_error=lambda msg: messagebox.showerror("Check request failed", msg),
            title="Check request failed",
            timeout_seconds=5.0,
        )

    def refresh_diagnostics() -> None:
        def work():
            snap = preview_fixture_snapshot() if preview_mode else read_status()
            running = True if preview_mode else (snapshot_process_running(snap) if snap else False)
            vault_ok, vault_name = (True, "Preview fixture") if preview_mode else credential_backend_ready()
            vault_status = vault_name if vault_ok else f"Unavailable: {vault_name}"
            if preview_mode:
                adapter_status = "Ethernet (preview)"
            else:
                try:
                    ifaces = active_interfaces()
                    adapter_status = ", ".join(ifaces) if ifaces else "None active"
                except Exception:
                    adapter_status = "Unavailable"
            return build_diagnostics_bundle(
                snap,
                startup_installed=startup_installed["value"],
                running=running,
                vault_status=vault_status,
                config_valid=not bool(configuration_warning),
                adapter_status=adapter_status,
            )

        tasks.submit(
            "refresh-diagnostics",
            work,
            on_success=diagnostic_refs["apply_bundle"],
            title="Diagnostics refresh failed",
            show_errors=False,
            timeout_seconds=10.0,
        )

    test_button = ttk.Button(
        settings_actions,
        text="Test Connection" if is_macos else "Test connection",
        command=test_now,
        style="Action.TButton",
    )
    test_button.pack(side="left")
    save_install_button = ttk.Button(
        settings_actions,
        text="Save & Install at Login" if is_macos else "Save & install",
        command=install,
        style="Accent.TButton",
    )
    save_install_button.pack(side="right")
    save_button = ttk.Button(
        settings_actions,
        text="Save" if is_macos else "Save settings",
        command=save,
        style="Action.TButton",
    )
    save_button.pack(side="right", padx=(0, 8))

    def run_speed_test_action() -> None:
        if preview_mode:
            download_value.set("94.2")
            latency_value.set("18 ms")
            transferred_value.set("10.00 MB")
            duration_value.set("Duration: 0.9s")
            tested_at_value.set(datetime.now().strftime("%H:%M:%S"))
            speedtest_status.set("Completed (preview)")
            speedtest_refs["progress"].configure(value=100)
            return
        if tasks.is_running("speedtest"):
            return
        try:
            mb = int(transfer_size_var.get().split()[0])
        except (ValueError, IndexError):
            mb = DEFAULT_TRANSFER_MB
        max_bytes = mb * 1024 * 1024

        set_button_state(speedtest_button, False)
        set_button_state(speedtest_cancel_button, True)
        speedtest_status.set("Connecting")
        speedtest_detail_var.set(f"Estimated transfer: up to {mb} MB. Click Cancel to stop.")
        speedtest_refs["progress"].configure(value=0)

        def on_progress(stage: str, got: int, total: int) -> None:
            speedtest_progress_slot["stage"] = stage
            speedtest_progress_slot["bytes"] = got
            speedtest_progress_slot["total"] = total
            speedtest_progress_slot["dirty"] = True

        def work(cancel_event):
            return execute_speed_test(
                max_bytes=max_bytes,
                cancel_event=cancel_event,
                on_progress=on_progress,
            )

        def finished(result) -> None:
            download_value.set(f"{result.mbps:.1f}")
            latency_value.set(f"{result.ttfb_ms:.0f} ms")
            transferred_value.set(format_bytes_human(result.bytes_received))
            duration_value.set(f"Duration: {result.duration_seconds:.1f}s")
            tested_at_value.set(datetime.now().strftime("%H:%M:%S"))
            speedtest_status.set("Completed")
            speedtest_detail_var.set("HTTP time-to-first-byte measures response start (not ICMP ping).")
            speedtest_refs["progress"].configure(value=100)
            try:
                history = append_speedtest_history(result)
                speedtest_refs["render_history"](history)
            except OSError:
                pass
            set_feedback(
                f"Speed test: {result.mbps:.1f} Mbps down, {result.ttfb_ms:.0f} ms HTTP TTFB.",
                seconds=8,
            )

        def failed(message: str) -> None:
            if "cancelled" in message.casefold():
                speedtest_status.set("Cancelled")
                speedtest_detail_var.set("Speed test cancelled. Previous completed result preserved.")
            else:
                speedtest_status.set("Failed")
                speedtest_detail_var.set(f"{message} Previous completed result preserved.")
                set_feedback(f"Speed test failed: {message}", seconds=8)
                messagebox.showerror("Speed test failed", message)
            speedtest_refs["progress"].configure(value=0)

        def cleanup() -> None:
            set_button_state(speedtest_button, True)
            set_button_state(speedtest_cancel_button, False)

        tasks.submit(
            "speedtest",
            work,
            on_success=finished,
            on_error=failed,
            on_finally=cleanup,
            title="Speed test failed",
            timeout_seconds=35.0,
            pass_cancel_event=True,
        )

    speedtest_button.configure(command=run_speed_test_action)

    remembered_pane = str(ui_state.get("last_pane", ""))
    requested_pane = normalize_pane_name(initial_pane or remembered_pane)
    if setup_required["value"]:
        select_pane("connection")
        schedule_after("focus_password", 100, password_entry.focus_set)
    else:
        select_pane(requested_pane)

    if is_macos:
        root.bind_all("<Command-s>", lambda event: (save(), "break")[1])
        root.bind_all("<Command-w>", lambda event: (on_close(), "break")[1])
        root.bind_all("<Command-comma>", lambda event: (select_pane("connection"), "break")[1])

        def show_preferences() -> None:
            root.deiconify()
            root.lift()
            select_pane("preferences")

        root.createcommand("tk::mac::ShowPreferences", show_preferences)
    else:
        root.bind_all("<Control-s>", lambda event: (save(), "break")[1])

    def preview_activity_events() -> list[ActivityEvent]:
        return [
            ActivityEvent("Just now", "Preview", "Internet check completed."),
            ActivityEvent("1m ago", "Preview", "Portal session confirmed."),
            ActivityEvent("2m ago", "Preview", "Ethernet connected."),
            ActivityEvent("10m ago", "Preview", "Configuration updated."),
            ActivityEvent("1h ago", "Preview", "Background monitoring started."),
        ]

    def apply_status(result: tuple[dict[str, Any] | None, bool, list[ActivityEvent]]) -> None:
        snapshot, running, events = result
        model = build_overview_model(
            snapshot,
            running=running,
            startup_installed=startup_installed["value"],
            setup_required=setup_required["value"],
            loading=False,
        )
        agent_running["value"] = running and bool(snapshot)
        apply_overview_model(model, events)
        if current_pane["value"] == "overview":
            header_subtitle.set(model.header_subtitle)
        if snapshot and time.monotonic() >= feedback_override_until["value"]:
            feedback_value.set(model.primary_explanation)

    def refresh_status() -> None:
        if preview_mode:
            apply_status((preview_fixture_snapshot(), True, preview_activity_events()))
            return

        def work() -> tuple[dict[str, Any] | None, bool, list[ActivityEvent]]:
            snapshot = read_status()
            running = snapshot_process_running(snapshot) if snapshot else False
            events = parse_recent_activity(log_path(), limit=5)
            return snapshot, running, events

        tasks.submit(
            "refresh-status",
            work,
            on_success=apply_status,
            show_errors=False,
            timeout_seconds=5.0,
        )
        schedule_after("status_poll", 2000, refresh_status)

    schedule_after("event_pump", 50, pump_events)
    refresh_interfaces()
    refresh_status()
    refresh_diagnostics()
    if check_updates_on_open and not setup_required["value"] and not preview_mode:
        schedule_after("update_check_open", 500, check_updates)
    elif getattr(sys, "frozen", False) and sys.platform in {"win32", "darwin"} and not setup_required["value"] and not preview_mode:
        schedule_after("update_check_quiet", 2500, lambda: check_updates(False))
    if configuration_warning:
        schedule_after("config_warning", 100, lambda: messagebox.showwarning("Configuration needs repair", configuration_warning))

    try:
        root.mainloop()
    finally:
        if not lifecycle["closing"]:
            lifecycle["closing"] = True
            tasks.shutdown(wait=False)
        if ui_lock is not None:
            ui_lock.__exit__(None, None, None)
    return 0
