"""Preferences page view builder (appearance, startup, notifications, updates, logging)."""

from __future__ import annotations

from typing import Callable


def build_preferences_tab(
    parent,
    *,
    colors: dict[str, str],
    theme_mode_var,
    app_version: str,
    on_theme_change: Callable[[], None],
    on_open_logs: Callable[[], None],
    on_check_updates: Callable[[], None],
    start_at_login_var=None,
    on_startup_toggle: Callable[[], None] | None = None,
    notifications_var=None,
    close_behavior_var=None,
    auto_update_var=None,
    log_level_var=None,
    on_preference_change: Callable[[], None] | None = None,
) -> dict:
    """Build the Preferences view with persisted desktop utility preferences."""
    from tkinter import ttk

    appearance = ttk.LabelFrame(parent, text=" Appearance ", padding=14)
    appearance.pack(fill="x", pady=(0, 10))
    for value, label in (
        ("system", "Follow system appearance"),
        ("light", "Light"),
        ("dark", "Dark"),
    ):
        ttk.Radiobutton(
            appearance,
            text=label,
            value=value,
            variable=theme_mode_var,
            command=on_theme_change,
        ).pack(anchor="w", pady=2)

    behavior = ttk.LabelFrame(parent, text=" Behavior & Startup ", padding=14)
    behavior.pack(fill="x", pady=(0, 10))
    if start_at_login_var is not None:
        ttk.Checkbutton(
            behavior,
            text="Start AutoConnect automatically at login",
            variable=start_at_login_var,
            command=on_startup_toggle,
        ).pack(anchor="w", pady=2)
    if notifications_var is not None:
        ttk.Checkbutton(
            behavior,
            text="Show desktop notifications for connection issues",
            variable=notifications_var,
            command=on_preference_change,
        ).pack(anchor="w", pady=2)
    if auto_update_var is not None:
        ttk.Checkbutton(
            behavior,
            text="Check for updates automatically on launch",
            variable=auto_update_var,
            command=on_preference_change,
        ).pack(anchor="w", pady=2)
    if close_behavior_var is not None:
        row = ttk.Frame(behavior, style="Card.TFrame")
        row.pack(fill="x", pady=(6, 0))
        ttk.Label(row, text="When closing window", style="Body.TLabel").pack(side="left")
        combo = ttk.Combobox(
            row,
            textvariable=close_behavior_var,
            values=("keep_monitoring", "minimize_only"),
            state="readonly",
            width=18,
        )
        combo.pack(side="right")
        if on_preference_change is not None:
            combo.bind("<<ComboboxSelected>>", lambda _e: on_preference_change())

    logging_box = ttk.LabelFrame(parent, text=" Logging ", padding=14)
    logging_box.pack(fill="x", pady=(0, 10))
    if log_level_var is not None:
        lrow = ttk.Frame(logging_box, style="Card.TFrame")
        lrow.pack(fill="x")
        ttk.Label(lrow, text="Log verbosity", style="Body.TLabel").pack(side="left")
        lcombo = ttk.Combobox(
            lrow,
            textvariable=log_level_var,
            values=("INFO", "DEBUG"),
            state="readonly",
            width=12,
        )
        lcombo.pack(side="right")
        if on_preference_change is not None:
            lcombo.bind("<<ComboboxSelected>>", lambda _e: on_preference_change())

    about = ttk.LabelFrame(parent, text=" About & Support ", padding=14)
    about.pack(fill="x")
    ttk.Label(about, text=f"AutoConnect {app_version}", style="Body.TLabel").pack(anchor="w")
    ttk.Label(
        about,
        text="Cross-platform Sophos/Cyberoam captive-portal automation utility.",
        style="StatusText.TLabel",
    ).pack(anchor="w", pady=(3, 10))
    actions = ttk.Frame(about, style="Card.TFrame")
    actions.pack(anchor="w")
    ttk.Button(actions, text="Check for updates", command=on_check_updates, style="Action.TButton").pack(side="left", padx=(0, 8))
    ttk.Button(actions, text="Open logs", command=on_open_logs, style="Action.TButton").pack(side="left")

    return {"appearance": appearance, "behavior": behavior, "about": about}
