"""Settings / Connection tab view builder organized into 6 clear sections."""

from __future__ import annotations

from typing import Callable

from autoconnect.ui.components import bind_dynamic_wrap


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
) -> dict:
    """Build the scrollable 6-section Connection Settings view."""
    import tkinter as tk
    from tkinter import ttk

    settings_canvas = tk.Canvas(
        settings_tab,
        background=colors["background"],
        borderwidth=0,
        highlightthickness=0,
    )
    settings_scrollbar = ttk.Scrollbar(settings_tab, orient="vertical", command=settings_canvas.yview)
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

    # 1. Account
    account_group = ttk.LabelFrame(settings_content, text=" 1. Account ", padding=14)
    account_group.pack(fill="x", pady=(0, 10))
    account_group.columnconfigure(1, weight=1)
    ttk.Label(account_group, text="Username / roll number", style="Body.TLabel").grid(row=0, column=0, sticky="w", padx=(0, 12), pady=5)
    ttk.Entry(account_group, textvariable=username).grid(row=0, column=1, columnspan=2, sticky="ew", pady=5)
    ttk.Label(account_group, text="Password", style="Body.TLabel").grid(row=1, column=0, sticky="w", padx=(0, 12), pady=5)
    password_entry = ttk.Entry(account_group, textvariable=password, show="•")
    password_entry.grid(row=1, column=1, sticky="ew", pady=5)
    ttk.Checkbutton(
        account_group,
        text="Show",
        variable=show_password,
        command=lambda: password_entry.configure(show="" if show_password.get() else "•"),
    ).grid(row=1, column=2, padx=(8, 0), pady=5)
    ttk.Label(account_group, textvariable=password_hint, style="Hint.TLabel").grid(row=2, column=1, columnspan=2, sticky="w", pady=(0, 2))

    # 2. Portal configuration
    portal_group = ttk.LabelFrame(settings_content, text=" 2. Portal configuration ", padding=14)
    portal_group.pack(fill="x", pady=(0, 10))
    portal_group.columnconfigure(1, weight=1)
    ttk.Label(portal_group, text="Protocol", style="Body.TLabel").grid(row=0, column=0, sticky="w", padx=(0, 12), pady=5)
    ttk.Combobox(portal_group, textvariable=scheme, values=("https", "http"), state="readonly", width=10).grid(row=0, column=1, sticky="w", pady=5)
    ttk.Label(portal_group, text="Host or IP", style="Body.TLabel").grid(row=1, column=0, sticky="w", padx=(0, 12), pady=5)
    ttk.Entry(portal_group, textvariable=host).grid(row=1, column=1, sticky="ew", pady=5)
    ttk.Label(portal_group, text="Port", style="Body.TLabel").grid(row=1, column=2, sticky="w", padx=(14, 6), pady=5)
    ttk.Entry(portal_group, textvariable=port, width=8).grid(row=1, column=3, sticky="w", pady=5)

    # 3. Network adapter
    adapter_group = ttk.LabelFrame(settings_content, text=" 3. Network adapter ", padding=14)
    adapter_group.pack(fill="x", pady=(0, 10))
    adapter_group.columnconfigure(1, weight=1)
    ttk.Label(adapter_group, text="Adapter", style="Body.TLabel").grid(row=0, column=0, sticky="w", padx=(0, 12), pady=5)
    interface_box = ttk.Combobox(adapter_group, textvariable=interface, state="readonly")
    interface_box.grid(row=0, column=1, sticky="ew", pady=5)
    ttk.Button(adapter_group, text="Refresh", command=on_refresh_interfaces, style="Action.TButton").grid(row=0, column=2, padx=(8, 0), pady=5)
    auto_hint = ttk.Label(
        adapter_group,
        text="Auto selects an active physical Ethernet interface. Choose an adapter explicitly to override detection.",
        style="Hint.TLabel",
    )
    auto_hint.grid(row=1, column=0, columnspan=3, sticky="w", pady=(6, 0))
    bind_dynamic_wrap(auto_hint, adapter_group, padding=32)

    # 4. Monitoring & retry
    monitor_group = ttk.LabelFrame(settings_content, text=" 4. Monitoring & retry ", padding=14)
    monitor_group.pack(fill="x", pady=(0, 10))
    monitor_group.columnconfigure(1, weight=1)
    ttk.Label(monitor_group, text="Check interval", style="Body.TLabel").grid(row=0, column=0, sticky="w", padx=(0, 12), pady=5)
    ttk.Spinbox(monitor_group, from_=15, to=3600, increment=15, textvariable=interval, width=10).grid(row=0, column=1, sticky="w", pady=5)
    ttk.Label(monitor_group, text="seconds", style="Hint.TLabel").grid(row=0, column=1, sticky="w", padx=(92, 0), pady=5)
    ttk.Label(monitor_group, text="Maximum retry delay", style="Body.TLabel").grid(row=1, column=0, sticky="w", padx=(0, 12), pady=5)
    ttk.Spinbox(monitor_group, from_=30, to=3600, increment=30, textvariable=max_backoff, width=10).grid(row=1, column=1, sticky="w", pady=5)
    ttk.Label(monitor_group, text="seconds", style="Hint.TLabel").grid(row=1, column=1, sticky="w", padx=(92, 0), pady=5)

    # 5. Certificate trust
    cert_group = ttk.LabelFrame(settings_content, text=" 5. Certificate trust ", padding=14)
    cert_group.pack(fill="x", pady=(0, 10))
    cert_group.columnconfigure(1, weight=1)
    if ca_bundle is not None:
        ttk.Label(cert_group, text="CA bundle (PEM)", style="Body.TLabel").grid(row=0, column=0, sticky="w", padx=(0, 12), pady=5)
        ttk.Entry(cert_group, textvariable=ca_bundle).grid(row=0, column=1, sticky="ew", pady=5)
    ttk.Checkbutton(
        cert_group,
        text="Allow self-signed portal certificate (legacy; prefer trusted CA above)",
        variable=insecure,
    ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(6, 0))

    # 6. Saved credentials
    creds_group = ttk.LabelFrame(settings_content, text=" 6. Saved credentials ", padding=14)
    creds_group.pack(fill="x", pady=(0, 10))
    ttk.Label(
        creds_group,
        text="Stored securely in your operating-system credential vault under 'WiFi Agent'.",
        style="Hint.TLabel",
    ).pack(side="left")
    if on_remove_credential is not None:
        ttk.Button(creds_group, text="Remove saved password", style="Danger.TButton", command=on_remove_credential).pack(side="right")

    feedback = ttk.Frame(settings_content, style="Surface.TFrame", padding=(12, 9))
    feedback.pack(fill="x", pady=(0, 10))
    feedback_label = ttk.Label(feedback, textvariable=feedback_value, style="StatusText.TLabel")
    feedback_label.pack(anchor="w")
    bind_dynamic_wrap(feedback_label, feedback, padding=28)

    settings_actions = ttk.Frame(settings_content, style="App.TFrame")
    settings_actions.pack(fill="x", pady=(0, 2))

    return {
        "password_entry": password_entry,
        "interface_box": interface_box,
        "settings_actions": settings_actions,
    }
