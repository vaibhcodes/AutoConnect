"""Compact, centered Home view inspired by minimal desktop connection utilities."""

from __future__ import annotations

from typing import Callable

from autoconnect.overview_model import ActivityEvent, OverviewViewModel
from autoconnect.ui.components import bind_dynamic_wrap
from autoconnect.ui.theme import typography_scale


def _tone_color(colors: dict[str, str], tone: str) -> str:
    return {
        "success": colors["success"],
        "warning": colors["warning"],
        "danger": colors["danger"],
    }.get(tone, colors["idle"])


def _draw_status_emblem(canvas, colors: dict[str, str], tone: str) -> None:
    """Draw AutoConnect's centered geometric connected-nodes emblem."""
    canvas.delete("all")
    accent = _tone_color(colors, tone)
    ring_bg = colors["surface"]
    ring_border = accent if tone in {"success", "warning", "danger"} else colors["border"]
    node_fill = accent if tone in {"success", "warning", "danger"} else colors["primary"]
    dot_muted = colors["border"]

    # Subtle ambient dots around the emblem (geometric constellation motif).
    dot_specs = (
        (16, 30, 3.0, accent),
        (28, 16, 2.2, dot_muted),
        (106, 18, 2.6, accent),
        (120, 38, 2.2, dot_muted),
        (18, 86, 2.4, dot_muted),
        (114, 84, 3.0, accent),
        (46, 108, 2.0, dot_muted),
        (88, 110, 2.2, colors["idle"]),
    )
    for cx, cy, r, fill in dot_specs:
        canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill=fill, outline="")

    # Outer soft halo + inner badge ring.
    canvas.create_oval(30, 24, 102, 96, fill=colors["elevated"], outline=colors["border"], width=1.5)
    canvas.create_oval(35, 29, 97, 91, fill=ring_bg, outline=ring_border, width=2.4)

    # Geometric connected-nodes "A" emblem inside the ring.
    if tone == "danger":
        canvas.create_line(56, 50, 76, 70, fill=accent, width=4.0, capstyle="round")
        canvas.create_line(76, 50, 56, 70, fill=accent, width=4.0, capstyle="round")
    elif tone == "warning":
        canvas.create_line(58, 49, 58, 71, fill=accent, width=5.0, capstyle="round")
        canvas.create_line(74, 49, 74, 71, fill=accent, width=5.0, capstyle="round")
    else:
        canvas.create_line(52, 71, 66, 46, fill=node_fill, width=3.8, capstyle="round")
        canvas.create_line(80, 71, 66, 46, fill=node_fill, width=3.8, capstyle="round")
        canvas.create_line(57, 63, 75, 63, fill=colors["idle"], width=2.4, capstyle="round")
        for nx, ny in ((52, 71), (80, 71), (66, 46)):
            canvas.create_oval(nx - 4.2, ny - 4.2, nx + 4.2, ny + 4.2, fill=node_fill, outline=ring_bg, width=1.2)


def build_overview_tab(
    overview_tab,
    *,
    colors: dict[str, str],
    on_action: Callable[[str], None] | None = None,
) -> dict:
    """Build the minimal, low-footprint centered Home view."""
    import tkinter as tk
    from tkinter import ttk

    fonts = typography_scale()
    dispatch = on_action or (lambda _key: None)

    primary_title_var = tk.StringVar(value="Checking…")
    primary_desc_var = tk.StringVar(value="Gathering current network status.")
    adapter_var = tk.StringVar(value="Automatic Ethernet")
    summary_var = tk.StringVar(value="Ethernet: —  ·  Portal: —  ·  Internet: —")
    last_check_var = tk.StringVar(value="Last check: Checking…")

    # Vertically centered stage for calm focus and compact footprint.
    stage = ttk.Frame(overview_tab, style="App.TFrame")
    stage.pack(expand=True, fill="x", padx=12)

    emblem = tk.Canvas(
        stage,
        width=132,
        height=120,
        highlightthickness=0,
        background=colors["background"],
    )
    emblem.pack(pady=(2, 4))
    _draw_status_emblem(emblem, colors, "idle")

    title_lbl = ttk.Label(stage, textvariable=primary_title_var, style="HeroTitle.TLabel", anchor="center")
    title_lbl.pack(fill="x")

    desc_lbl = ttk.Label(stage, textvariable=primary_desc_var, style="HeroSub.TLabel", justify="center", anchor="center")
    desc_lbl.pack(fill="x", pady=(4, 14))
    bind_dynamic_wrap(desc_lbl, stage, padding=36, min_width=240)

    primary_action_state = {"key": "check"}
    primary_action_btn = ttk.Button(
        stage,
        text="Check now",
        style="Pill.TButton",
        command=lambda: dispatch(primary_action_state["key"]),
    )
    primary_action_btn.pack(pady=(0, 16))

    # Compact status card mirroring the single focused control below the primary CTA.
    info_wrap = ttk.Frame(stage, style="App.TFrame")
    info_wrap.pack()

    ttk.Label(info_wrap, text="Connection", style="HintBg.TLabel").pack(anchor="w", pady=(0, 4))

    adapter_box = tk.Frame(
        info_wrap,
        background=colors["surface"],
        highlightthickness=1,
        highlightbackground=colors["border"],
        padx=12,
        pady=9,
        width=310,
        cursor="hand2",
    )
    adapter_box.pack()
    adapter_box.pack_propagate(False)
    adapter_box.configure(height=38)

    dot_canvas = tk.Canvas(adapter_box, width=10, height=10, highlightthickness=0, background=colors["surface"])
    dot_canvas.pack(side="left", padx=(0, 8))
    dot_id = dot_canvas.create_oval(1, 1, 9, 9, fill=colors["idle"], outline="")

    adapter_lbl = tk.Label(
        adapter_box,
        textvariable=adapter_var,
        background=colors["surface"],
        foreground=colors["text"],
        font=fonts["body"],
        anchor="w",
    )
    adapter_lbl.pack(side="left", fill="x", expand=True)

    meta_lbl = tk.Label(
        adapter_box,
        textvariable=last_check_var,
        background=colors["surface"],
        foreground=colors["muted"],
        font=fonts["label"],
        anchor="e",
    )
    meta_lbl.pack(side="right", padx=(8, 0))

    summary_lbl = ttk.Label(info_wrap, textvariable=summary_var, style="HintBg.TLabel")
    summary_lbl.pack(anchor="w", pady=(8, 0))

    # Compact contextual secondary action row.
    actions_row = ttk.Frame(stage, style="App.TFrame")
    actions_row.pack(pady=(12, 0))
    action_buttons = {
        "check": ttk.Button(actions_row, text="Check now", style="Action.TButton", command=lambda: dispatch("check")),
        "pause": ttk.Button(actions_row, text="Pause", style="Action.TButton", command=lambda: dispatch("pause")),
        "resume": ttk.Button(actions_row, text="Resume", style="Accent.TButton", command=lambda: dispatch("resume")),
        "install": ttk.Button(actions_row, text="Start agent", style="Action.TButton", command=lambda: dispatch("install")),
        "settings": ttk.Button(actions_row, text="Settings", style="Action.TButton", command=lambda: dispatch("settings")),
    }

    full_adapter_holder = {"full": ""}

    def apply_model(model: OverviewViewModel, events: list[ActivityEvent]) -> None:
        tone_fg = _tone_color(colors, model.primary_tone)
        primary_title_var.set(model.primary_title)
        primary_desc_var.set(model.primary_explanation)
        adapter_var.set(model.adapter_display)
        full_adapter_holder["full"] = model.adapter_full
        last_check_var.set(model.last_check_display)

        _draw_status_emblem(emblem, colors, model.primary_tone)
        dot_canvas.itemconfigure(dot_id, fill=tone_fg)

        if len(model.health_rows) >= 3:
            eth_s = model.health_rows[0].state_text
            portal_s = model.health_rows[1].state_text
            net_s = model.health_rows[2].state_text
            sched_suffix = f"  ·  {model.schedule_display}" if model.schedule_display and model.schedule_display != "Not scheduled" else ""
            summary_var.set(f"Ethernet: {eth_s}  ·  Portal: {portal_s}  ·  Net: {net_s}{sched_suffix}")

        primary_action_state["key"] = model.primary_action_key
        primary_action_btn.configure(text=model.primary_action_label)

        for key, btn in action_buttons.items():
            btn.pack_forget()
            if key in model.visible_actions and key != model.primary_action_key:
                btn.pack(side="left", padx=4)

    def show_full_adapter(_event=None) -> None:
        if full_adapter_holder["full"]:
            from tkinter import messagebox

            messagebox.showinfo("Network adapter", full_adapter_holder["full"])

    for widget in (adapter_box, adapter_lbl, meta_lbl):
        widget.bind("<Button-1>", show_full_adapter)

    return {
        "apply_model": apply_model,
        "action_buttons": action_buttons,
        "primary_action_btn": primary_action_btn,
    }
