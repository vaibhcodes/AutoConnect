"""Professional update availability and download verification dialog."""

from __future__ import annotations

import webbrowser
from typing import Callable

from autoconnect.speedtest import format_bytes_human
from autoconnect.ui.theme import typography_scale
from autoconnect.updater import UpdateInfo


def open_update_dialog(
    parent,
    update: UpdateInfo,
    *,
    current_version: str,
    colors: dict[str, str],
    on_install: Callable[[], None],
    on_remind_later: Callable[[], None] | None = None,
    on_cancel: Callable[[], None] | None = None,
) -> dict:
    """Open a clean dialog displaying update metadata, verification status, and progress."""
    import tkinter as tk
    from tkinter import scrolledtext, ttk

    fonts = typography_scale()
    win = tk.Toplevel(parent)
    win.title(f"AutoConnect {update.version} Available")
    win.geometry("520x440")
    win.configure(background=colors["background"])
    win.transient(parent)
    win.grab_set()

    body = ttk.Frame(win, style="App.TFrame", padding=20)
    body.pack(fill="both", expand=True)

    ttk.Label(body, text=f"Update to AutoConnect {update.version}", style="SectionBg.TLabel").pack(anchor="w")
    meta = (
        f"Current version: {current_version}  ·  Available: {update.version}\n"
        f"Release date: {update.published_at or 'Unknown'}  ·  Download size: {format_bytes_human(update.size)}\n"
        f"Platform asset: {update.asset_name}"
    )
    ttk.Label(body, text=meta, style="Subtitle.TLabel", justify="left").pack(anchor="w", pady=(6, 10))

    ttk.Label(body, text=update.verification_note, style="HintBg.TLabel", wraplength=470).pack(anchor="w", pady=(0, 8))

    notes = scrolledtext.ScrolledText(
        body,
        height=9,
        wrap="word",
        font=fonts["body"],
        background=colors["surface"],
        foreground=colors["text"],
        relief="flat",
        highlightthickness=1,
        highlightbackground=colors["border"],
        padx=10,
        pady=8,
    )
    notes.pack(fill="both", expand=True, pady=(0, 10))
    notes.insert("1.0", update.release_notes or "No release notes provided.")
    notes.configure(state="disabled")

    progress_var = tk.StringVar(value="Ready to download and verify.")
    ttk.Label(body, textvariable=progress_var, style="HintBg.TLabel").pack(anchor="w")
    progress = ttk.Progressbar(body, mode="determinate", maximum=100, value=0)
    progress.pack(fill="x", pady=(4, 12))

    actions = ttk.Frame(body, style="App.TFrame")
    actions.pack(fill="x")

    ttk.Button(
        actions,
        text="View release notes",
        style="Action.TButton",
        command=lambda: webbrowser.open(update.release_url),
    ).pack(side="left")

    def handle_later() -> None:
        if on_remind_later:
            on_remind_later()
        win.destroy()

    def handle_cancel() -> None:
        if on_cancel:
            on_cancel()
        win.destroy()

    install_btn = ttk.Button(actions, text="Download and install", style="Accent.TButton", command=on_install)
    install_btn.pack(side="right")
    ttk.Button(actions, text="Remind me later", style="Action.TButton", command=handle_later).pack(side="right", padx=(0, 8))
    ttk.Button(actions, text="Cancel", style="Action.TButton", command=handle_cancel).pack(side="right", padx=(0, 8))

    return {
        "window": win,
        "progress": progress,
        "progress_var": progress_var,
        "install_btn": install_btn,
    }
