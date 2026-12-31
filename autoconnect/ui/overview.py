"""Redesigned Overview dashboard view using centralized design system tokens."""

from __future__ import annotations

from typing import Callable

from autoconnect.overview_model import ActivityEvent, OverviewViewModel
from autoconnect.ui.components import bind_dynamic_wrap, create_status_indicator
from autoconnect.ui.icons import draw_icon
from autoconnect.ui.theme import typography_scale


def _tone_color(colors: dict[str, str], tone: str) -> str:
    return {
        "success": colors["success"],
        "warning": colors["warning"],
        "danger": colors["danger"],
    }.get(tone, colors["idle"])


def build_overview_tab(
    overview_tab,
    *,
    colors: dict[str, str],
    on_action: Callable[[str], None] | None = None,
) -> dict:
    """Build the redesigned Overview dashboard with dynamic state updates."""
    import tkinter as tk
    from tkinter import ttk

    fonts = typography_scale()
    dispatch = on_action or (lambda _key: None)

    primary_title_var = tk.StringVar(value="Checking connection")
    primary_desc_var = tk.StringVar(value="Gathering current network and portal status.")
    adapter_var = tk.StringVar(value="Adapter: Detecting…")
    last_check_var = tk.StringVar(value="Last check: Checking…")
    agent_var = tk.StringVar(value="Checking…")
    mode_var = tk.StringVar(value="—")
    startup_var = tk.StringVar(value="—")
    last_auth_var = tk.StringVar(value="—")
    schedule_var = tk.StringVar(value="—")

    # 1. Primary Connection Panel
    primary_card = ttk.Frame(overview_tab, style="Surface.TFrame", padding=20)
    primary_card.pack(fill="x", pady=(0, 14))
    primary_top = ttk.Frame(primary_card, style="Card.TFrame")
    primary_top.pack(fill="x")

    icon_stack = ttk.Frame(primary_top, style="Card.TFrame")
    icon_stack.pack(side="left", padx=(0, 14), anchor="n")
    primary_icon = tk.Canvas(icon_stack, width=32, height=32, highlightthickness=0, background=colors["surface"])
    primary_icon.pack()
    draw_icon(primary_icon, "connection", colors["idle"], size=32)
    status_dot, status_dot_id = create_status_indicator(icon_stack, colors=colors, size=8)
    status_dot.place(relx=1.0, rely=1.0, anchor="se")

    copy_box = ttk.Frame(primary_top, style="Card.TFrame")
    copy_box.pack(side="left", fill="x", expand=True)
    title_lbl = ttk.Label(copy_box, textvariable=primary_title_var, style="StatusTitle.TLabel")
    title_lbl.pack(anchor="w")
    desc_lbl = ttk.Label(copy_box, textvariable=primary_desc_var, style="StatusText.TLabel")
    desc_lbl.pack(anchor="w", pady=(3, 0))
    bind_dynamic_wrap(title_lbl, copy_box, padding=8)
    bind_dynamic_wrap(desc_lbl, copy_box, padding=8)

    primary_action_state = {"key": "check"}
    primary_action_btn = ttk.Button(
        primary_top,
        text="Check now",
        style="Accent.TButton",
        command=lambda: dispatch(primary_action_state["key"]),
    )
    primary_action_btn.pack(side="right", anchor="n", padx=(12, 0))

    meta_bar = ttk.Frame(primary_card, style="Card.TFrame")
    meta_bar.pack(fill="x", pady=(14, 0))
    adapter_lbl = ttk.Label(meta_bar, textvariable=adapter_var, style="Hint.TLabel")
    adapter_lbl.pack(side="left")
    ttk.Label(meta_bar, textvariable=last_check_var, style="Hint.TLabel").pack(side="right")

    # 2. Connection Health (3 consistent rows)
    health_card = ttk.Frame(overview_tab, style="Surface.TFrame", padding=16)
    health_card.pack(fill="x", pady=(0, 14))
    ttk.Label(health_card, text="CONNECTION HEALTH", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 8))

    health_row_widgets: list[dict] = []
    for index in range(3):
        if index > 0:
            tk.Frame(health_card, background=colors["border"], height=1).pack(fill="x", pady=6)
        row = ttk.Frame(health_card, style="Card.TFrame")
        row.pack(fill="x")
        r_icon = tk.Canvas(row, width=18, height=18, highlightthickness=0, background=colors["surface"])
        r_icon.pack(side="left", padx=(0, 10))
        text_col = ttk.Frame(row, style="Card.TFrame")
        text_col.pack(side="left", fill="x", expand=True)
        r_label = tk.StringVar(value="")
        r_desc = tk.StringVar(value="")
        r_state = tk.StringVar(value="")
        ttk.Label(text_col, textvariable=r_label, style="Body.TLabel").pack(anchor="w")
        d_lbl = ttk.Label(text_col, textvariable=r_desc, style="Hint.TLabel")
        d_lbl.pack(anchor="w")
        bind_dynamic_wrap(d_lbl, text_col, padding=12)

        action_holder = {"key": None}
        r_btn = ttk.Button(
            row,
            text="",
            style="Action.TButton",
            command=lambda h=action_holder: dispatch(h["key"]) if h["key"] else None,
        )
        r_state_lbl = tk.Label(
            row,
            textvariable=r_state,
            background=colors["surface"],
            foreground=colors["idle"],
            font=fonts["label_bold"],
            padx=8,
        )
        r_state_lbl.pack(side="right")
        health_row_widgets.append(
            {
                "icon": r_icon,
                "label": r_label,
                "desc": r_desc,
                "state": r_state,
                "state_lbl": r_state_lbl,
                "btn": r_btn,
                "action_holder": action_holder,
            }
        )

    # Bottom two-column split: Background Monitoring | Recent Activity
    lower = ttk.Frame(overview_tab, style="App.TFrame")
    lower.pack(fill="both", expand=True)
    lower.columnconfigure(0, weight=1, uniform="lower")
    lower.columnconfigure(1, weight=1, uniform="lower")

    # 3. Background Monitoring
    monitor_card = ttk.Frame(lower, style="Surface.TFrame", padding=16)
    monitor_card.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
    ttk.Label(monitor_card, text="BACKGROUND MONITORING", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 10))

    for title, var in (
        ("Agent", agent_var),
        ("Monitoring", mode_var),
        ("Startup", startup_var),
        ("Last authentication", last_auth_var),
        ("Schedule", schedule_var),
    ):
        line = ttk.Frame(monitor_card, style="Card.TFrame")
        line.pack(fill="x", pady=3)
        ttk.Label(line, text=title, style="StatusText.TLabel").pack(side="left")
        ttk.Label(line, textvariable=var, style="Body.TLabel").pack(side="right")

    monitor_actions = ttk.Frame(monitor_card, style="Card.TFrame")
    monitor_actions.pack(fill="x", pady=(12, 0))
    action_buttons = {
        "check": ttk.Button(monitor_actions, text="Check now", style="Action.TButton", command=lambda: dispatch("check")),
        "pause": ttk.Button(monitor_actions, text="Pause", style="Action.TButton", command=lambda: dispatch("pause")),
        "resume": ttk.Button(monitor_actions, text="Resume", style="Accent.TButton", command=lambda: dispatch("resume")),
        "install": ttk.Button(monitor_actions, text="Start / repair", style="Action.TButton", command=lambda: dispatch("install")),
        "settings": ttk.Button(monitor_actions, text="Settings", style="Action.TButton", command=lambda: dispatch("settings")),
    }

    # 4. Recent Activity
    activity_card = ttk.Frame(lower, style="Surface.TFrame", padding=16)
    activity_card.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
    ttk.Label(activity_card, text="RECENT ACTIVITY", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 10))
    activity_list = ttk.Frame(activity_card, style="Card.TFrame")
    activity_list.pack(fill="both", expand=True)

    full_adapter_holder = {"full": ""}

    def apply_model(model: OverviewViewModel, events: list[ActivityEvent]) -> None:
        tone_fg = _tone_color(colors, model.primary_tone)
        primary_title_var.set(model.primary_title)
        primary_desc_var.set(model.primary_explanation)
        adapter_var.set(f"Adapter: {model.adapter_display}")
        full_adapter_holder["full"] = model.adapter_full
        last_check_var.set(f"Last check: {model.last_check_display}")
        draw_icon(primary_icon, model.primary_icon, tone_fg, size=32)
        status_dot.itemconfigure(status_dot_id, fill=tone_fg)
        primary_action_state["key"] = model.primary_action_key
        primary_action_btn.configure(text=model.primary_action_label)

        for idx, row_model in enumerate(model.health_rows):
            w = health_row_widgets[idx]
            row_color = _tone_color(colors, row_model.tone)
            draw_icon(w["icon"], row_model.icon, row_color, size=18)
            w["label"].set(row_model.label)
            w["desc"].set(row_model.explanation)
            w["state"].set(row_model.state_text)
            w["state_lbl"].configure(foreground=row_color)
            if row_model.action_key and row_model.action_label:
                w["action_holder"]["key"] = row_model.action_key
                w["btn"].configure(text=row_model.action_label)
                w["btn"].pack(side="right", padx=(6, 0))
            else:
                w["action_holder"]["key"] = None
                w["btn"].pack_forget()

        agent_var.set(model.agent_status_text)
        mode_var.set(model.monitoring_mode_text)
        startup_var.set(model.startup_status_text)
        last_auth_var.set(model.last_auth_display)
        schedule_var.set(model.schedule_display)

        for key, btn in action_buttons.items():
            btn.pack_forget()
            if key in model.visible_actions:
                btn.pack(side="left", padx=(0, 6))

        for child in activity_list.winfo_children():
            child.destroy()
        if not events:
            ttk.Label(activity_list, text="No recent activity recorded yet.", style="Hint.TLabel").pack(anchor="w")
        else:
            for ev in events[:5]:
                erow = ttk.Frame(activity_list, style="Card.TFrame")
                erow.pack(fill="x", pady=3)
                msg_lbl = ttk.Label(erow, text=ev.message, style="Body.TLabel")
                msg_lbl.pack(side="left", fill="x", expand=True)
                ts_lbl = ttk.Label(erow, text=ev.relative_time, style="Hint.TLabel")
                ts_lbl.pack(side="right", padx=(8, 0))
                bind_dynamic_wrap(msg_lbl, erow, padding=76, min_width=100)

    def show_full_adapter(_event=None) -> None:
        if full_adapter_holder["full"]:
            from tkinter import messagebox

            messagebox.showinfo("Selected network adapter", full_adapter_holder["full"])

    adapter_lbl.configure(cursor="hand2")
    adapter_lbl.bind("<Button-1>", show_full_adapter)

    return {
        "apply_model": apply_model,
        "action_buttons": action_buttons,
        "primary_action_btn": primary_action_btn,
    }
