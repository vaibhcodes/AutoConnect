"""Consistent line-style vector icons rendered on Tkinter Canvas."""

from __future__ import annotations


def draw_icon(canvas, name: str, color: str, *, size: int = 18) -> None:
    """Draw a minimal monoline icon on ``canvas``."""
    canvas.delete("all")
    s = size / 18.0

    def p(v: float) -> float:
        return v * s

    if name == "logo":
        # Geometric connected-nodes mark forming a subtle letter "A".
        canvas.create_oval(p(1), p(1), p(17), p(17), fill="#131B2B", outline="#5B91A3", width=1.2)
        canvas.create_line(p(5.2), p(12.8), p(9.0), p(4.6), fill="#CFEAE0", width=max(1.5, p(1.7)), capstyle="round")
        canvas.create_line(p(12.8), p(12.8), p(9.0), p(4.6), fill="#CFEAE0", width=max(1.5, p(1.7)), capstyle="round")
        canvas.create_line(p(6.4), p(10.2), p(11.6), p(10.2), fill="#5B91A3", width=max(1.2, p(1.2)), capstyle="round")
        canvas.create_oval(p(4.0), p(11.6), p(6.4), p(14.0), fill="#CFEAE0", outline="")
        canvas.create_oval(p(11.6), p(11.6), p(14.0), p(14.0), fill="#CFEAE0", outline="")
        canvas.create_oval(p(7.8), p(3.4), p(10.2), p(5.8), fill="#CFEAE0", outline="")
    elif name == "overview":
        canvas.create_rectangle(p(2.5), p(2.5), p(8), p(8), outline=color, width=1.4)
        canvas.create_rectangle(p(10), p(2.5), p(15.5), p(8), outline=color, width=1.4)
        canvas.create_rectangle(p(2.5), p(10), p(8), p(15.5), outline=color, width=1.4)
        canvas.create_rectangle(p(10), p(10), p(15.5), p(15.5), outline=color, width=1.4)
    elif name == "connection":
        canvas.create_arc(p(2), p(3), p(16), p(17), start=40, extent=100, style="arc", outline=color, width=1.5)
        canvas.create_arc(p(4.8), p(6.5), p(13.2), p(15), start=40, extent=100, style="arc", outline=color, width=1.5)
        canvas.create_oval(p(7.8), p(11.5), p(10.2), p(13.9), fill=color, outline="")
    elif name == "speedtest":
        canvas.create_arc(p(2.5), p(3), p(15.5), p(16), start=30, extent=120, style="arc", outline=color, width=1.5)
        canvas.create_line(p(9), p(11.5), p(12.8), p(6.5), fill=color, width=1.5, capstyle="round")
        canvas.create_oval(p(7.8), p(10.3), p(10.2), p(12.7), fill=color, outline="")
    elif name == "diagnostics":
        canvas.create_rectangle(p(2.5), p(3), p(15.5), p(15), outline=color, width=1.4)
        canvas.create_line(p(5), p(7), p(7.5), p(9), p(5), p(11), fill=color, width=1.4, capstyle="round", joinstyle="round")
        canvas.create_line(p(9), p(11), p(12.5), p(11), fill=color, width=1.4, capstyle="round")
    elif name == "preferences":
        for y, knob in ((5, 6), (9, 12), (13, 8)):
            canvas.create_line(p(2.5), p(y), p(15.5), p(y), fill=color, width=1.3)
            canvas.create_oval(p(knob - 1.5), p(y - 1.5), p(knob + 1.5), p(y + 1.5), fill=color, outline=color)
    elif name == "help":
        canvas.create_oval(p(2.5), p(2.5), p(15.5), p(15.5), outline=color, width=1.4)
        canvas.create_text(p(9), p(9.2), text="?", fill=color, font=("Segoe UI", 9, "bold"))
    elif name == "update":
        canvas.create_line(p(9), p(3), p(9), p(12), fill=color, width=1.5, capstyle="round")
        canvas.create_line(p(5.5), p(8.5), p(9), p(12.5), p(12.5), p(8.5), fill=color, width=1.5, capstyle="round", joinstyle="round")
        canvas.create_line(p(3.5), p(14.5), p(14.5), p(14.5), fill=color, width=1.4, capstyle="round")
