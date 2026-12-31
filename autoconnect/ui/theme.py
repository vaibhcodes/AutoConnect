"""Centralized AutoConnect design system tokens, typography, and contrast helpers."""

from __future__ import annotations

import subprocess
import sys
from typing import Any

# 8px spacing system
SPACING: dict[str, int] = {
    "xs": 4,
    "sm": 8,
    "md": 16,
    "lg": 24,
    "xl": 32,
}

# Restrained, accessible Light & Dark palettes
LIGHT_THEME: dict[str, str] = {
    "mode": "light",
    "background": "#F5F7FA",
    "sidebar": "#FFFFFF",
    "sidebar_hover": "#F2F4F7",
    "sidebar_active": "#EFF6FF",
    "sidebar_text": "#475467",
    "sidebar_text_active": "#1D4ED8",
    "surface": "#FFFFFF",
    "elevated": "#F9FAFB",
    "border": "#E4E7EC",
    "text": "#101828",
    "muted": "#475467",
    "primary": "#2563EB",
    "primary_hover": "#1D4ED8",
    "primary_text": "#FFFFFF",
    "success": "#067647",
    "success_bg": "#ECFDF3",
    "warning": "#B54708",
    "warning_bg": "#FFFAEB",
    "danger": "#B42318",
    "danger_bg": "#FEF3F2",
    "info_bg": "#EFF6FF",
    "idle": "#667085",
    "focus": "#2563EB",
    "code_bg": "#F2F4F7",
    "code_fg": "#101828",
}

DARK_THEME: dict[str, str] = {
    "mode": "dark",
    "background": "#0D1117",
    "sidebar": "#101720",
    "sidebar_hover": "#161D27",
    "sidebar_active": "#1C2A3F",
    "sidebar_text": "#A9B6C8",
    "sidebar_text_active": "#60A5FA",
    "surface": "#161D27",
    "elevated": "#1C2532",
    "border": "#2B3748",
    "text": "#F0F4F8",
    "muted": "#A9B6C8",
    "primary": "#60A5FA",
    "primary_hover": "#3B82F6",
    "primary_text": "#0D1117",
    "success": "#34D399",
    "success_bg": "#0F2922",
    "warning": "#FBBF24",
    "warning_bg": "#2B210B",
    "danger": "#FB7185",
    "danger_bg": "#2D161C",
    "info_bg": "#162436",
    "idle": "#8B949E",
    "focus": "#60A5FA",
    "code_bg": "#0D1117",
    "code_fg": "#E6EDF3",
}

THEME_MODES = ("system", "light", "dark")


def _relative_luminance(hex_color: str) -> float:
    cleaned = hex_color.lstrip("#")
    if len(cleaned) != 6:
        raise ValueError(f"Expected 6-digit hex color, got {hex_color!r}")
    channels = []
    for index in (0, 2, 4):
        c = int(cleaned[index : index + 2], 16) / 255.0
        channels.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    """Calculate WCAG 2.1 contrast ratio between two hex colors."""
    lum1 = _relative_luminance(fg_hex)
    lum2 = _relative_luminance(bg_hex)
    lighter = max(lum1, lum2)
    darker = min(lum1, lum2)
    return (lighter + 0.05) / (darker + 0.05)


def detect_system_theme() -> str:
    """Detect OS light/dark appearance, falling back safely to ``'light'``."""
    if sys.platform == "win32":
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
            ) as key:
                value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
                return "light" if int(value) == 1 else "dark"
        except (ImportError, OSError, ValueError):
            return "light"
    if sys.platform == "darwin":
        try:
            result = subprocess.run(
                ["defaults", "read", "-g", "AppleInterfaceStyle"],
                capture_output=True,
                text=True,
                timeout=2,
            )
            return "dark" if "dark" in result.stdout.casefold() else "light"
        except (OSError, subprocess.SubprocessError):
            return "light"
    return "light"


def resolve_theme_mode(preference: str | None) -> str:
    """Normalize a stored theme preference into ``'light'`` or ``'dark'``."""
    cleaned = str(preference or "system").strip().casefold()
    if cleaned in {"light", "dark"}:
        return cleaned
    return detect_system_theme()


def get_theme_palette(mode: str = "light") -> dict[str, str]:
    """Return a copy of the centralized token dict for ``'light'`` or ``'dark'``."""
    resolved = resolve_theme_mode(mode)
    return dict(DARK_THEME if resolved == "dark" else LIGHT_THEME)


def build_palette(root=None, *, is_macos: bool = False, theme_mode: str = "system") -> dict[str, str]:
    """Backward-compatible wrapper returning resolved design tokens."""
    return get_theme_palette(theme_mode)


def platform_font_family() -> str:
    if sys.platform == "win32":
        return "Segoe UI"
    if sys.platform == "darwin":
        return "SF Pro Text"
    return "Inter"


def typography_scale(family: str | None = None) -> dict[str, tuple[Any, ...]]:
    """Return consistent typography tuples across the application."""
    font = family or platform_font_family()
    return {
        "page_heading": (font, 22, "bold"),
        "section_heading": (font, 15, "bold"),
        "primary_info": (font, 14, "bold"),
        "card_value": (font, 15, "bold"),
        "body": (font, 11),
        "body_bold": (font, 11, "bold"),
        "label": (font, 10),
        "label_bold": (font, 10, "bold"),
        "mono": ("Consolas" if sys.platform == "win32" else "Menlo" if sys.platform == "darwin" else "Monospace", 10),
    }


def initial_window_geometry(screen_width: int, screen_height: int) -> tuple[int, int, int, int]:
    """Return adaptive ``(width, height, min_width, min_height)`` for the current display."""
    target_w = min(1000, max(760, screen_width - 80))
    target_h = min(700, max(560, screen_height - 80))
    min_w = min(720, target_w)
    min_h = min(520, target_h)
    return target_w, target_h, min_w, min_h


def configure_styles(root, colors: dict[str, str], *, is_macos: bool = False) -> None:
    """Apply centralized ttk styles for the selected AutoConnect theme."""
    from tkinter import ttk

    root.configure(background=colors["background"])
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:
        pass

    fonts = typography_scale()

    style.configure("App.TFrame", background=colors["background"])
    style.configure("Sidebar.TFrame", background=colors["sidebar"])
    style.configure("Surface.TFrame", background=colors["surface"], borderwidth=1, relief="solid")
    style.configure("Card.TFrame", background=colors["surface"])
    style.configure("Elevated.TFrame", background=colors["elevated"])
    style.configure("Border.TFrame", background=colors["border"])

    style.configure("Header.TLabel", background=colors["background"], foreground=colors["text"], font=fonts["page_heading"])
    style.configure("Subtitle.TLabel", background=colors["background"], foreground=colors["muted"], font=fonts["body"])
    style.configure("Section.TLabel", background=colors["surface"], foreground=colors["text"], font=fonts["section_heading"])
    style.configure("SectionBg.TLabel", background=colors["background"], foreground=colors["text"], font=fonts["section_heading"])
    style.configure("CardTitle.TLabel", background=colors["surface"], foreground=colors["muted"], font=fonts["label_bold"])
    style.configure("CardValue.TLabel", background=colors["surface"], foreground=colors["text"], font=fonts["card_value"])
    style.configure("StatusTitle.TLabel", background=colors["surface"], foreground=colors["text"], font=fonts["section_heading"])
    style.configure("StatusText.TLabel", background=colors["surface"], foreground=colors["muted"], font=fonts["body"])
    style.configure("Body.TLabel", background=colors["surface"], foreground=colors["text"], font=fonts["body"])
    style.configure("BodyBg.TLabel", background=colors["background"], foreground=colors["text"], font=fonts["body"])
    style.configure("Hint.TLabel", background=colors["surface"], foreground=colors["muted"], font=fonts["label"])
    style.configure("HintBg.TLabel", background=colors["background"], foreground=colors["muted"], font=fonts["label"])
    style.configure("SidebarBrand.TLabel", background=colors["sidebar"], foreground=colors["text"], font=fonts["primary_info"])
    style.configure("SidebarMeta.TLabel", background=colors["sidebar"], foreground=colors["muted"], font=fonts["label"])

    style.configure(
        "Accent.TButton",
        background=colors["primary"],
        foreground=colors["primary_text"],
        font=fonts["body_bold"],
        padding=(16, 8),
        borderwidth=0,
        focusthickness=2,
        focuscolor=colors["focus"],
    )
    style.map(
        "Accent.TButton",
        background=[("disabled", colors["border"]), ("active", colors["primary_hover"]), ("pressed", colors["primary_hover"])],
        foreground=[("disabled", colors["muted"])],
    )

    style.configure(
        "Action.TButton",
        background=colors["elevated"],
        foreground=colors["text"],
        font=fonts["body"],
        padding=(14, 8),
        borderwidth=1,
        bordercolor=colors["border"],
        focusthickness=2,
        focuscolor=colors["focus"],
    )
    style.map(
        "Action.TButton",
        background=[("disabled", colors["background"]), ("active", colors["border"])],
        foreground=[("disabled", colors["muted"])],
    )

    style.configure(
        "Danger.TButton",
        background=colors["danger_bg"],
        foreground=colors["danger"],
        font=fonts["body_bold"],
        padding=(14, 8),
        borderwidth=1,
        bordercolor=colors["danger"],
    )
    style.map(
        "Danger.TButton",
        background=[("disabled", colors["background"]), ("active", colors["danger"])],
        foreground=[("disabled", colors["muted"]), ("active", "#FFFFFF")],
    )

    style.configure(
        "TEntry",
        fieldbackground=colors["elevated"],
        foreground=colors["text"],
        insertcolor=colors["text"],
        bordercolor=colors["border"],
        padding=6,
    )
    style.map("TEntry", bordercolor=[("focus", colors["focus"])])

    style.configure(
        "TCombobox",
        fieldbackground=colors["elevated"],
        background=colors["elevated"],
        foreground=colors["text"],
        bordercolor=colors["border"],
        padding=5,
    )

    style.configure(
        "TSpinbox",
        fieldbackground=colors["elevated"],
        foreground=colors["text"],
        bordercolor=colors["border"],
        padding=5,
    )

    style.configure("TLabelframe", background=colors["surface"], bordercolor=colors["border"], borderwidth=1)
    style.configure("TLabelframe.Label", background=colors["surface"], foreground=colors["muted"], font=fonts["label_bold"])
    style.configure("TCheckbutton", background=colors["surface"], foreground=colors["text"], font=fonts["body"])
    style.map("TCheckbutton", background=[("active", colors["surface"])])
    style.configure("TRadiobutton", background=colors["surface"], foreground=colors["text"], font=fonts["body"])
    style.map("TRadiobutton", background=[("active", colors["surface"])])
    style.configure("TProgressbar", background=colors["primary"], troughcolor=colors["border"], borderwidth=0, thickness=4)
