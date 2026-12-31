"""Structured 4-section Diagnostics page with search, severity filter, and sanitized export."""

from __future__ import annotations

from typing import Callable

from autoconnect.diagnostics import DiagnosticsBundle, filter_log_entries
from autoconnect.ui.theme import typography_scale


def build_diagnostics_tab(
    diagnostics_tab,
    *,
    colors: dict[str, str],
    is_macos: bool = False,
    on_refresh: Callable[[], None] | None = None,
    on_open_logs: Callable[[], None] | None = None,
    on_preview_copy: Callable[[], None] | None = None,
    on_export: Callable[[], None] | None = None,
    auto_refresh_var=None,
) -> dict:
    """Build the structured Diagnostics page (System, Connection, Activity Log, Troubleshooting)."""
    import tkinter as tk
    from tkinter import scrolledtext, ttk

    fonts = typography_scale()
    search_var = tk.StringVar(value="")
    severity_var = tk.StringVar(value="ALL")
    current_bundle: dict[str, DiagnosticsBundle | None] = {"value": None}

    # Top two-column health summary: System Health | Connection Health
    health_row = ttk.Frame(diagnostics_tab, style="App.TFrame")
    health_row.pack(fill="x", pady=(0, 6))
    health_row.columnconfigure(0, weight=1, uniform="diag_health")
    health_row.columnconfigure(1, weight=1, uniform="diag_health")

    sys_card = ttk.Frame(health_row, style="Surface.TFrame", padding=(8, 6))
    sys_card.grid(row=0, column=0, sticky="nsew", padx=(0, 3))
    ttk.Label(sys_card, text="SYSTEM", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 2))
    sys_body = ttk.Frame(sys_card, style="Card.TFrame")
    sys_body.pack(fill="x")

    conn_card = ttk.Frame(health_row, style="Surface.TFrame", padding=(8, 6))
    conn_card.grid(row=0, column=1, sticky="nsew", padx=(3, 0))
    ttk.Label(conn_card, text="CONNECTION", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 2))
    conn_body = ttk.Frame(conn_card, style="Card.TFrame")
    conn_body.pack(fill="x")

    # Section 3 — Activity Log
    log_card = ttk.Frame(diagnostics_tab, style="Surface.TFrame", padding=(8, 6))
    log_card.pack(fill="both", expand=True, pady=(0, 6))
    log_toolbar = ttk.Frame(log_card, style="Card.TFrame")
    log_toolbar.pack(fill="x", pady=(0, 4))
    ttk.Label(log_toolbar, text="LOG", style="CardTitle.TLabel").pack(side="left", padx=(0, 6))
    search_entry = ttk.Entry(log_toolbar, textvariable=search_var, width=14)
    search_entry.pack(side="left", padx=(0, 6))
    sev_combo = ttk.Combobox(
        log_toolbar,
        textvariable=severity_var,
        values=("ALL", "INFO", "WARNING", "ERROR", "DEBUG"),
        state="readonly",
        width=8,
    )
    sev_combo.pack(side="left")
    if auto_refresh_var is not None:
        ttk.Checkbutton(log_toolbar, text="Auto", variable=auto_refresh_var).pack(side="right")

    diagnostic_text = scrolledtext.ScrolledText(
        log_card,
        width=40,
        height=4,
        wrap="word",
        font=fonts["mono"],
        background=colors["code_bg"],
        foreground=colors["code_fg"],
        insertbackground=colors["text"],
        selectbackground=colors["primary"],
        relief="flat",
        highlightthickness=1,
        highlightbackground=colors["border"],
        padx=6,
        pady=6,
    )
    diagnostic_text.pack(fill="both", expand=True)

    # Section 4 — Troubleshooting
    trouble_card = ttk.Frame(diagnostics_tab, style="Surface.TFrame", padding=(8, 6))
    trouble_card.pack(fill="x", pady=(0, 6))
    ttk.Label(trouble_card, text="TROUBLESHOOTING", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 2))
    trouble_body = ttk.Frame(trouble_card, style="Card.TFrame")
    trouble_body.pack(fill="x")

    diagnostic_actions = ttk.Frame(diagnostics_tab, style="App.TFrame")
    diagnostic_actions.pack(fill="x")
    if on_refresh is not None:
        ttk.Button(diagnostic_actions, text="Refresh", command=on_refresh, style="Action.TButton", width=8).pack(side="left")
    if on_preview_copy is not None:
        ttk.Button(diagnostic_actions, text="Copy", command=on_preview_copy, style="Action.TButton", width=7).pack(side="left", padx=6)
    if on_export is not None:
        ttk.Button(diagnostic_actions, text="Export", command=on_export, style="Action.TButton", width=7).pack(side="left")
    if on_open_logs is not None:
        ttk.Button(diagnostic_actions, text="Logs", command=on_open_logs, style="Action.TButton", width=7).pack(side="right")

    def _populate_kv(container, mapping: dict[str, str]) -> None:
        for child in container.winfo_children():
            child.destroy()
        for key, value in list(mapping.items())[:5]:
            line = ttk.Frame(container, style="Card.TFrame")
            line.pack(fill="x", pady=0)
            short_key = key if len(key) <= 14 else f"{key[:13]}…"
            ttk.Label(line, text=short_key, style="Hint.TLabel").pack(side="left")
            val_text = value if len(value) <= 14 else f"{value[:13]}…"
            ttk.Label(line, text=val_text, style="Hint.TLabel").pack(side="right")

    def _render_log_entries() -> None:
        bundle = current_bundle["value"]
        diagnostic_text.configure(state="normal")
        diagnostic_text.delete("1.0", "end")
        if bundle is None:
            diagnostic_text.insert("1.0", "Loading diagnostics…")
        else:
            filtered = filter_log_entries(bundle.log_entries, query=search_var.get(), severity=severity_var.get())
            if not filtered:
                diagnostic_text.insert("1.0", "No matching log entries.")
            else:
                lines = [
                    f"{e.timestamp} | {e.severity:<7} | {e.category:<7} | {e.message}".lstrip(" |")
                    for e in filtered
                ]
                diagnostic_text.insert("1.0", "\n".join(lines))
        diagnostic_text.configure(state="disabled")

    def apply_bundle(bundle: DiagnosticsBundle) -> None:
        current_bundle["value"] = bundle
        _populate_kv(sys_body, bundle.system_health)
        _populate_kv(conn_body, bundle.connection_health)
        _render_log_entries()
        for child in trouble_body.winfo_children():
            child.destroy()
        for item in bundle.troubleshooting[:1]:
            trow = ttk.Frame(trouble_body, style="Card.TFrame")
            trow.pack(fill="x", pady=0)
            ttk.Label(trow, text=f"{item.issue}: {item.guidance}", style="Hint.TLabel", wraplength=440, justify="left").pack(anchor="w")

    search_var.trace_add("write", lambda *_args: _render_log_entries())
    sev_combo.bind("<<ComboboxSelected>>", lambda _e: _render_log_entries())

    return {
        "diagnostic_text": diagnostic_text,
        "diagnostic_actions": diagnostic_actions,
        "apply_bundle": apply_bundle,
    }
