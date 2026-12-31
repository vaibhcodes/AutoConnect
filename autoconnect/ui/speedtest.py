"""Redesigned Speed Test page with real byte progress, TTFB, and cancellation."""

from __future__ import annotations

from typing import Callable

from autoconnect.speedtest import DEFAULT_TRANSFER_MB, TRANSFER_SIZE_PRESETS_MB, format_bytes_human
from autoconnect.ui.components import bind_dynamic_wrap, create_metric_card
from autoconnect.ui.theme import platform_font_family


def build_speedtest_tab(
    speedtest_tab,
    *,
    speedtest_status,
    download_value,
    latency_value,
    tested_at_value,
    transfer_size_var=None,
    transferred_value=None,
    duration_value=None,
    detail_message_var=None,
    on_cancel: Callable[[], None] | None = None,
) -> dict:
    """Build the clean, restrained Speed Test page with real-byte progress."""
    import tkinter as tk
    from tkinter import ttk

    font = platform_font_family()
    if transfer_size_var is None:
        transfer_size_var = tk.StringVar(value=f"{DEFAULT_TRANSFER_MB} MB")
    if transferred_value is None:
        transferred_value = tk.StringVar(value="—")
    if duration_value is None:
        duration_value = tk.StringVar(value="—")
    if detail_message_var is None:
        detail_message_var = tk.StringVar(value="Estimated download usage is shown before you start. Tests only run on demand.")

    hero = ttk.Frame(speedtest_tab, style="Surface.TFrame", padding=24)
    hero.pack(fill="x", pady=(0, 14))
    ttk.Label(hero, text="DOWNLOAD THROUGHPUT", style="CardTitle.TLabel").pack(anchor="w")

    readout = ttk.Frame(hero, style="Card.TFrame")
    readout.pack(fill="x", pady=(10, 4))
    ttk.Label(readout, textvariable=download_value, font=(font, 36, "bold"), style="Section.TLabel").pack(side="left")
    ttk.Label(readout, text="Mbps", font=(font, 14), style="StatusText.TLabel").pack(side="left", padx=(8, 0), anchor="s", pady=(0, 8))

    ttk.Label(hero, textvariable=speedtest_status, style="Body.TLabel").pack(anchor="w", pady=(2, 6))

    progress = ttk.Progressbar(hero, mode="determinate", maximum=100, value=0)
    progress.pack(fill="x", pady=(4, 8))

    detail_lbl = ttk.Label(hero, textvariable=detail_message_var, style="Hint.TLabel")
    detail_lbl.pack(anchor="w", pady=(0, 14))
    bind_dynamic_wrap(detail_lbl, hero, padding=48)

    controls = ttk.Frame(hero, style="Card.TFrame")
    controls.pack(fill="x")
    speedtest_button = ttk.Button(controls, text="Start test", style="Accent.TButton")
    speedtest_button.pack(side="left")
    cancel_button = ttk.Button(
        controls,
        text="Cancel",
        style="Action.TButton",
        state="disabled",
        command=on_cancel or (lambda: None),
    )
    cancel_button.pack(side="left", padx=(8, 0))

    size_box = ttk.Frame(controls, style="Card.TFrame")
    size_box.pack(side="right")
    ttk.Label(size_box, text="Sample size:", style="Hint.TLabel").pack(side="left", padx=(0, 6))
    size_values = tuple(f"{mb} MB" for mb in TRANSFER_SIZE_PRESETS_MB)
    ttk.Combobox(size_box, textvariable=transfer_size_var, values=size_values, state="readonly", width=8).pack(side="left")

    metrics = ttk.Frame(speedtest_tab, style="App.TFrame")
    metrics.pack(fill="x", pady=(0, 14))
    for col in range(3):
        metrics.columnconfigure(col, weight=1, uniform="speed_metric")
    create_metric_card(metrics, 0, "HTTP response (TTFB)", latency_value)
    create_metric_card(metrics, 1, "Data transferred", transferred_value)
    create_metric_card(metrics, 2, "Last completed", tested_at_value)

    history_card = ttk.Frame(speedtest_tab, style="Surface.TFrame", padding=16)
    history_card.pack(fill="both", expand=True)
    header_row = ttk.Frame(history_card, style="Card.TFrame")
    header_row.pack(fill="x", pady=(0, 8))
    ttk.Label(header_row, text="RECENT TEST HISTORY", style="CardTitle.TLabel").pack(side="left")
    ttk.Label(header_row, textvariable=duration_value, style="Hint.TLabel").pack(side="right")
    history_list = ttk.Frame(history_card, style="Card.TFrame")
    history_list.pack(fill="both", expand=True)

    def render_history(entries: list[dict]) -> None:
        for child in history_list.winfo_children():
            child.destroy()
        if not entries:
            ttk.Label(history_list, text="No completed speed tests recorded yet.", style="Hint.TLabel").pack(anchor="w")
            return
        for item in entries[:5]:
            row = ttk.Frame(history_list, style="Card.TFrame")
            row.pack(fill="x", pady=2)
            mbps = float(item.get("mbps", 0.0))
            ttfb = float(item.get("latency_seconds", 0.0)) * 1000.0
            transferred = format_bytes_human(int(item.get("bytes_received", 0)))
            ts = str(item.get("completed_at", ""))[:19].replace("T", " ")
            ttk.Label(row, text=f"{mbps:.1f} Mbps  ·  {ttfb:.0f} ms TTFB  ·  {transferred}", style="Body.TLabel").pack(side="left")
            ttk.Label(row, text=ts, style="Hint.TLabel").pack(side="right")

    return {
        "speedtest_button": speedtest_button,
        "cancel_button": cancel_button,
        "progress": progress,
        "render_history": render_history,
    }
