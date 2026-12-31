"""Reusable AutoConnect design system UI components."""

from __future__ import annotations

import subprocess
import threading
from typing import Any, Callable

from autoconnect.ui.icons import draw_icon
from autoconnect.ui.theme import typography_scale


def bind_dynamic_wrap(label, container, *, padding: int = 40, min_width: int = 200) -> None:
    """Keep ``label`` wraplength synchronized with its parent container width."""

    def _update(event=None) -> None:
        try:
            width = container.winfo_width()
            if width > 1:
                label.configure(wraplength=max(min_width, width - padding))
        except Exception:
            pass

    container.bind("<Configure>", _update, add="+")


def create_primary_button(parent, text: str, command: Callable[[], None] | None = None):
    from tkinter import ttk

    return ttk.Button(parent, text=text, command=command, style="Accent.TButton")


def create_secondary_button(parent, text: str, command: Callable[[], None] | None = None):
    from tkinter import ttk

    return ttk.Button(parent, text=text, command=command, style="Action.TButton")


def create_destructive_button(parent, text: str, command: Callable[[], None] | None = None):
    from tkinter import ttk

    return ttk.Button(parent, text=text, command=command, style="Danger.TButton")


def create_input_field(parent, variable, *, width: int | None = None):
    from tkinter import ttk

    kwargs = {"textvariable": variable}
    if width is not None:
        kwargs["width"] = width
    return ttk.Entry(parent, **kwargs)


def create_password_field(parent, variable, show_variable):
    """Return ``(entry, show_checkbox)`` bound to ``show_variable``."""
    from tkinter import ttk

    entry = ttk.Entry(parent, textvariable=variable, show="•")

    def toggle() -> None:
        entry.configure(show="" if show_variable.get() else "•")

    checkbox = ttk.Checkbutton(parent, text="Show", variable=show_variable, command=toggle)
    return entry, checkbox


def create_dropdown(parent, variable, values: list[str] | tuple[str, ...], *, width: int | None = None):
    from tkinter import ttk

    kwargs: dict[str, Any] = {"textvariable": variable, "values": values, "state": "readonly"}
    if width is not None:
        kwargs["width"] = width
    return ttk.Combobox(parent, **kwargs)


def create_toggle_switch(parent, variable, *, colors: dict[str, str], command: Callable[[], None] | None = None):
    """Minimal pill toggle switch supporting mouse click and Space/Return keys."""
    import tkinter as tk

    canvas = tk.Canvas(
        parent,
        width=40,
        height=22,
        background=colors["surface"],
        highlightthickness=2,
        highlightbackground=colors["surface"],
        highlightcolor=colors["focus"],
        bd=0,
        takefocus=1,
        cursor="hand2",
    )

    def render(*_args) -> None:
        canvas.delete("all")
        on = bool(variable.get())
        track = colors["primary"] if on else colors["border"]
        canvas.create_oval(1, 1, 21, 21, fill=track, outline=track)
        canvas.create_oval(19, 1, 39, 21, fill=track, outline=track)
        canvas.create_rectangle(11, 1, 29, 21, fill=track, outline=track)
        knob_x = 21 if on else 3
        canvas.create_oval(knob_x, 3, knob_x + 16, 19, fill="#FFFFFF", outline="")

    def toggle(_event=None) -> None:
        variable.set(not bool(variable.get()))
        render()
        if command is not None:
            command()

    canvas.bind("<Button-1>", toggle)
    canvas.bind("<space>", toggle)
    canvas.bind("<Return>", toggle)
    variable.trace_add("write", render)
    render()
    return canvas


def create_status_indicator(parent, *, colors: dict[str, str], size: int = 10):
    """Return ``(canvas, dot_id)`` for crisp status dots."""
    import tkinter as tk

    canvas = tk.Canvas(
        parent,
        width=size + 4,
        height=size + 4,
        highlightthickness=0,
        background=colors["surface"],
    )
    dot_id = canvas.create_oval(2, 2, size + 2, size + 2, fill=colors["idle"], outline="")
    return canvas, dot_id


def create_connectivity_row(parent, label: str, variable, *, colors: dict[str, str]):
    """Compact horizontal row showing a connectivity signal and its value."""
    from tkinter import ttk

    row = ttk.Frame(parent, style="Card.TFrame")
    row.pack(fill="x", pady=4)
    ttk.Label(row, text=label, style="StatusText.TLabel").pack(side="left")
    ttk.Label(row, textvariable=variable, style="Body.TLabel").pack(side="right")
    return row


def create_progress_indicator(parent, *, mode: str = "indeterminate"):
    from tkinter import ttk

    return ttk.Progressbar(parent, mode=mode)


def create_notification_banner(
    parent,
    variable,
    *,
    colors: dict[str, str],
    tone: str = "info",
):
    """Banner with restrained semantic accent bar."""
    import tkinter as tk

    bg = {
        "success": colors["success_bg"],
        "warning": colors["warning_bg"],
        "danger": colors["danger_bg"],
    }.get(tone, colors["info_bg"])
    accent = {
        "success": colors["success"],
        "warning": colors["warning"],
        "danger": colors["danger"],
    }.get(tone, colors["primary"])
    fonts = typography_scale()
    frame = tk.Frame(parent, background=bg, highlightthickness=0)
    bar = tk.Frame(frame, background=accent, width=3)
    bar.pack(side="left", fill="y")
    label = tk.Label(
        frame,
        textvariable=variable,
        background=bg,
        foreground=colors["text"],
        font=fonts["body"],
        anchor="w",
        justify="left",
        padx=12,
        pady=8,
    )
    label.pack(side="left", fill="x", expand=True)
    bind_dynamic_wrap(label, frame, padding=28)
    return frame, label


def create_empty_state(parent, title: str, description: str, *, action_text: str | None = None, on_action=None):
    from tkinter import ttk

    frame = ttk.Frame(parent, style="Surface.TFrame", padding=24)
    ttk.Label(frame, text=title, style="Section.TLabel").pack(anchor="center")
    ttk.Label(frame, text=description, style="StatusText.TLabel", justify="center").pack(anchor="center", pady=(6, 12))
    if action_text and on_action:
        create_primary_button(frame, action_text, on_action).pack(anchor="center")
    return frame


def create_error_panel(parent, title: str, message_variable, *, colors: dict[str, str]):
    from tkinter import ttk

    frame = ttk.Frame(parent, style="Surface.TFrame", padding=16)
    ttk.Label(frame, text=title, style="Section.TLabel").pack(anchor="w")
    banner, _ = create_notification_banner(frame, message_variable, colors=colors, tone="danger")
    banner.pack(fill="x", pady=(8, 0))
    return frame


def confirm_dialog(title: str, message: str) -> bool:
    from tkinter import messagebox

    return bool(messagebox.askyesno(title, message))


def create_metric_card(parent, column: int, title: str, variable) -> None:
    """Create a uniform metric display card inside a 3-column grid container."""
    from tkinter import ttk

    card = ttk.Frame(parent, style="Surface.TFrame", padding=16)
    card.grid(
        row=0,
        column=column,
        sticky="nsew",
        padx=(0 if column == 0 else 6, 0 if column == 2 else 6),
    )
    ttk.Label(card, text=title.upper(), style="CardTitle.TLabel").pack(anchor="w")
    ttk.Label(card, textvariable=variable, style="CardValue.TLabel").pack(anchor="w", pady=(8, 0))


class NavItem:
    """Accessible sidebar navigation button with active, hover, disabled, and focus states."""

    def __init__(
        self,
        parent,
        *,
        label: str,
        icon_name: str,
        colors: dict[str, str],
        on_click: Callable[[], None],
    ) -> None:
        import tkinter as tk

        self._colors = colors
        self._icon_name = icon_name
        self._on_click = on_click
        self._active = False
        self._hovered = False
        self._enabled = True

        fonts = typography_scale()
        self.frame = tk.Frame(
            parent,
            background=colors["sidebar"],
            cursor="hand2",
            highlightthickness=2,
            highlightbackground=colors["sidebar"],
            highlightcolor=colors["focus"],
            takefocus=1,
            padx=10,
            pady=7,
        )
        self.icon = tk.Canvas(
            self.frame,
            width=18,
            height=18,
            highlightthickness=0,
            background=colors["sidebar"],
        )
        self.icon.pack(side="left", padx=(0, 10))
        self.text = tk.Label(
            self.frame,
            text=label,
            background=colors["sidebar"],
            foreground=colors["sidebar_text"],
            font=fonts["body"],
            anchor="w",
        )
        self.text.pack(side="left", fill="x", expand=True)

        for widget in (self.frame, self.icon, self.text):
            widget.bind("<Button-1>", self._handle_click)
            widget.bind("<Enter>", self._handle_enter)
            widget.bind("<Leave>", self._handle_leave)
        self.frame.bind("<Return>", self._handle_click)
        self.frame.bind("<space>", self._handle_click)
        self._render()

    def set_active(self, active: bool) -> None:
        self._active = active
        self._render()

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        self.frame.configure(cursor="hand2" if enabled else "arrow")
        self._render()

    def _render(self) -> None:
        c = self._colors
        if not self._enabled:
            bg, fg = c["sidebar"], c["idle"]
        elif self._active:
            bg, fg = c["sidebar_active"], c["sidebar_text_active"]
        elif self._hovered:
            bg, fg = c["sidebar_hover"], c["sidebar_text_active"]
        else:
            bg, fg = c["sidebar"], c["sidebar_text"]
        self.frame.configure(background=bg, highlightbackground=bg)
        self.icon.configure(background=bg)
        self.text.configure(background=bg, foreground=fg)
        draw_icon(self.icon, self._icon_name, fg, size=18)

    def _handle_click(self, _event=None) -> None:
        if self._enabled:
            self._on_click()

    def _handle_enter(self, _event=None) -> None:
        self._hovered = True
        self._render()

    def _handle_leave(self, _event=None) -> None:
        self._hovered = False
        self._render()


def run_in_background(
    root,
    work: Callable[[], Any],
    on_success: Callable[[Any], None],
    title: str,
    *,
    set_busy: Callable[[bool], None],
    show_error: Callable[[str, str], None],
    on_error: Callable[[str], None] | None = None,
    show_errors: bool = True,
) -> None:
    """Backward-compatible background runner helper.

    Prefer :class:`autoconnect.tasks.TaskManager` for new UI code.
    """
    set_busy(True)

    def safe_after(fn: Callable[[], None]) -> None:
        try:
            if root.winfo_exists():
                root.after(0, fn)
        except Exception:
            pass

    def worker() -> None:
        try:
            result = work()
            safe_after(lambda: on_success(result))
        except Exception as exc:
            detail = exc.stderr.strip() if isinstance(exc, subprocess.CalledProcessError) and exc.stderr else str(exc)
            if on_error is not None:
                safe_after(lambda message=detail: on_error(message))
            if show_errors:
                safe_after(lambda message=detail: show_error(title, message))
        finally:
            safe_after(lambda: set_busy(False))

    threading.Thread(target=worker, daemon=True).start()
