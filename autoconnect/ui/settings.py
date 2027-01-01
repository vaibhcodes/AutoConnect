"""Compact Connection Settings view with sticky Save & Auto-Login actions."""

from __future__ import annotations

from typing import Callable

from autoconnect.ui.components import bind_dynamic_wrap

RELOGIN_CHOICES: tuple[tuple[str, int], ...] = (
    ("Off", 0),
    ("1 min", 60),
    ("2 min", 120),
    ("3 min", 180),
    ("5 min", 300),
    ("10 min", 600),
    ("15 min", 900),
    ("30 min", 1800),
)


def relogin_label_for_seconds(seconds: int) -> str:
    for label, value in RELOGIN_CHOICES:
        if value == seconds:
            return label
    return f"{seconds}s" if seconds > 0 else "Off"


def relogin_seconds_for_label(label: str) -> int:
    cleaned = str(label or "").strip().casefold()
    for choice_label, value in RELOGIN_CHOICES:
        if choice_label.casefold() == cleaned:
            return value
    digits = "".join(ch for ch in cleaned if ch.isdigit())
    if not digits:
        return 300
    num = int(digits)
    if "min" in cleaned:
        return num * 60
    return num


def build_settings_tab(
    root,
    notebook,
    settings_tab,
    *,
    colors: dict[str, str],
    username,
    password,
    scheme,
    host,
    port,
    interval,
    max_backoff,
    interface,
    insecure,
    ca_bundle=None,
    show_password,
    password_hint,
    feedback_value,
    on_refresh_interfaces: Callable[[], None],
    on_remove_credential: Callable[[], None] | None = None,
    is_visible: Callable[[], bool] | None = None,
    relogin_interval_var=None,
    start_at_login_var=None,
) -> dict:
    """Build the compact scrollable Connection view with a sticky Save & Auto-Login bar."""
    import tkinter as tk
    from tkinter import ttk

    # Sticky bottom bar packed first so Save ID/Password & Auto-Login are always visible.
    bottom_area = ttk.Frame(settings_tab, style="App.TFrame")
    bottom_area.pack(side="bottom", fill="x", pady=(6, 0))

    feedback = ttk.Frame(bottom_area, style="Surface.TFrame", padding=(10, 6))
    feedback.pack(fill="x", pady=(0, 6))
    feedback_label = ttk.Label(feedback, textvariable=feedback_value, style="Hint.TLabel")
    feedback_label.pack(anchor="w")
    bind_dynamic_wrap(feedback_label, feedback, padding=24)

    settings_actions = ttk.Frame(bottom_area, style="App.TFrame")
    settings_actions.pack(fill="x")

    scroll_host = ttk.Frame(settings_tab, style="App.TFrame")
    scroll_host.pack(side="top", fill="both", expand=True)

    settings_canvas = tk.Canvas(
        scroll_host,
        background=colors["background"],
        borderwidth=0,
        highlightthickness=0,
    )
    settings_scrollbar = ttk.Scrollbar(scroll_host, orient="vertical", command=settings_canvas.yview)
    settings_canvas.configure(yscrollcommand=settings_scrollbar.set)
    settings_scrollbar.pack(side="right", fill="y")
    settings_canvas.pack(side="left", fill="both", expand=True)
    settings_content = ttk.Frame(settings_canvas, style="App.TFrame")
    settings_window = settings_canvas.create_window((0, 0), window=settings_content, anchor="nw")

    def resize_settings_content(event=None) -> None:
        settings_canvas.configure(scrollregion=settings_canvas.bbox("all"))
        settings_canvas.itemconfigure(settings_window, width=settings_canvas.winfo_width())

    settings_content.bind("<Configure>", resize_settings_content)
    settings_canvas.bind("<Configure>", resize_settings_content)

    def scroll_settings(event) -> str | None:
        if is_visible is not None:
            if not is_visible():
                return None
        elif notebook is not None and notebook.select() != str(settings_tab):
            return None
        if getattr(event, "num", None) == 4:
            units = -3
        elif getattr(event, "num", None) == 5:
            units = 3
        else:
            delta = int(getattr(event, "delta", 0))
            units = -max(-3, min(3, delta // 120 if abs(delta) >= 120 else delta))
        if units:
            settings_canvas.yview_scroll(units, "units")
        return "break"

    root.bind_all("<MouseWheel>", scroll_settings, add="+")
    root.bind_all("<Button-4>", scroll_settings, add="+")
    root.bind_all("<Button-5>", scroll_settings, add="+")

    # 1. Account (Save ID & Password)
    account_group = ttk.LabelFrame(settings_content, text=" Account (Save ID & Password) ", padding=(10, 8))
    account_group.pack(fill="x", pady=(0, 8))
    account_group.columnconfigure(1, weight=1)
    ttk.Label(account_group, text="ID / Username", style="Body.TLabel").grid(row=0, column=0, sticky="w", padx=(0, 10), pady=3)
    username_entry = ttk.Entry(account_group, textvariable=username)
    username_entry.grid(row=0, column=1, columnspan=2, sticky="ew", pady=3)
    ttk.Label(account_group, text="Password", style="Body.TLabel").grid(row=1, column=0, sticky="w", padx=(0, 10), pady=3)
    password_entry = ttk.Entry(account_group, textvariable=password, show="•")
    password_entry.grid(row=1, column=1, sticky="ew", pady=3)
    ttk.Checkbutton(
        account_group,
        text="Show",
        variable=show_password,
        command=lambda: password_entry.configure(show="" if show_password.get() else "•"),
    ).grid(row=1, column=2, padx=(6, 0), pady=3)
    ttk.Label(account_group, textvariable=password_hint, style="Hint.TLabel").grid(row=2, column=1, columnspan=2, sticky="w", pady=(1, 0))

    # 2. Auto-Login & Schedule
    schedule_group = ttk.LabelFrame(settings_content, text=" Auto-Login & Schedule ", padding=(10, 8))
    schedule_group.pack(fill="x", pady=(0, 8))
    schedule_group.columnconfigure(1, weight=1)
    if start_at_login_var is not None:
        ttk.Checkbutton(
            schedule_group,
            text="Auto-login automatically when laptop starts",
            variable=start_at_login_var,
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 4))
    if relogin_interval_var is not None:
        ttk.Label(schedule_group, text="Auto re-login every", style="Body.TLabel").grid(row=1, column=0, sticky="w", padx=(0, 10), pady=3)
        ttk.Combobox(
            schedule_group,
            textvariable=relogin_interval_var,
            values=[label for label, _val in RELOGIN_CHOICES],
            state="readonly",
            width=12,
        ).grid(row=1, column=1, sticky="w", pady=3)
        ttk.Label(
            schedule_group,
            text="Refreshes your portal session proactively (default: 5 min).",
            style="Hint.TLabel",
        ).grid(row=2, column=0, columnspan=2, sticky="w", pady=(2, 0))

    # 3. Ethernet Ports & Portal
    portal_group = ttk.LabelFrame(settings_content, text=" Ethernet Ports & Portal ", padding=(10, 8))
    portal_group.pack(fill="x", pady=(0, 8))
    portal_group.columnconfigure(1, weight=1)
    ttk.Label(portal_group, text="Ethernet port", style="Body.TLabel").grid(row=0, column=0, sticky="w", padx=(0, 10), pady=3)
    interface_box = ttk.Combobox(portal_group, textvariable=interface, state="readonly")
    interface_box.grid(row=0, column=1, sticky="ew", pady=3)
    ttk.Button(portal_group, text="Scan ports", command=on_refresh_interfaces, style="Action.TButton").grid(row=0, column=2, padx=(6, 0), pady=3)
    auto_hint = ttk.Label(
        portal_group,
        text="'auto' scans all built-in, USB-C, and dock Ethernet ports on your laptop.",
        style="Hint.TLabel",
    )
    auto_hint.grid(row=1, column=0, columnspan=3, sticky="w", pady=(0, 4))
    bind_dynamic_wrap(auto_hint, portal_group, padding=24)

    ttk.Label(portal_group, text="Protocol", style="Body.TLabel").grid(row=2, column=0, sticky="w", padx=(0, 10), pady=3)
    ttk.Combobox(portal_group, textvariable=scheme, values=("https", "http"), state="readonly", width=8).grid(row=2, column=1, sticky="w", pady=3)
    ttk.Label(portal_group, text="Host / IP", style="Body.TLabel").grid(row=3, column=0, sticky="w", padx=(0, 10), pady=3)
    ttk.Entry(portal_group, textvariable=host).grid(row=3, column=1, sticky="ew", pady=3)
    port_row = ttk.Frame(portal_group, style="Card.TFrame")
    port_row.grid(row=3, column=2, sticky="w", padx=(6, 0), pady=3)
    ttk.Label(port_row, text="Port", style="Hint.TLabel").pack(side="left", padx=(0, 4))
    ttk.Entry(port_row, textvariable=port, width=6).pack(side="left")

    # 4. Certificate Trust
    cert_group = ttk.LabelFrame(settings_content, text=" Certificate Trust ", padding=(10, 8))
    cert_group.pack(fill="x", pady=(0, 8))
    cert_group.columnconfigure(1, weight=1)
    ttk.Checkbutton(
        cert_group,
        text="Allow self-signed portal certificate (common on campus portals)",
        variable=insecure,
    ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 4))
    if ca_bundle is not None:
        ttk.Label(cert_group, text="CA bundle", style="Body.TLabel").grid(row=1, column=0, sticky="w", padx=(0, 10), pady=2)
        ttk.Entry(cert_group, textvariable=ca_bundle).grid(row=1, column=1, sticky="ew", pady=2)

    # 5. Advanced Timing & Vault
    adv_group = ttk.LabelFrame(settings_content, text=" Advanced ", padding=(10, 8))
    adv_group.pack(fill="x", pady=(0, 4))
    adv_group.columnconfigure(1, weight=1)
    ttk.Label(adv_group, text="Check every (s)", style="Body.TLabel").grid(row=0, column=0, sticky="w", padx=(0, 10), pady=2)
    ttk.Spinbox(adv_group, from_=15, to=3600, increment=15, textvariable=interval, width=8).grid(row=0, column=1, sticky="w", pady=2)
    ttk.Label(adv_group, text="Max retry (s)", style="Body.TLabel").grid(row=1, column=0, sticky="w", padx=(0, 10), pady=2)
    ttk.Spinbox(adv_group, from_=30, to=3600, increment=30, textvariable=max_backoff, width=8).grid(row=1, column=1, sticky="w", pady=2)
    if on_remove_credential is not None:
        ttk.Button(adv_group, text="Remove saved password", style="Danger.TButton", command=on_remove_credential).grid(row=2, column=0, columnspan=2, sticky="w", pady=(6, 0))

    return {
        "username_entry": username_entry,
        "password_entry": password_entry,
        "interface_box": interface_box,
        "settings_actions": settings_actions,
    }
