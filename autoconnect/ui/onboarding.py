"""First-run 3-step onboarding helpers and Tkinter wizard view builder."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from autoconnect.config import portal_authority, validate_config
from autoconnect.exceptions import ConfigurationError


def startup_description(installed: bool, *, is_macos: bool) -> str:
    if is_macos:
        return "Available from the menu bar after login" if installed else "Not installed as a Login Item"
    return "Starts automatically at user login" if installed else "Not installed at startup"


def header_subtitle_text(*, setup_required: bool) -> str:
    if setup_required:
        return "Follow the guided steps below to configure AutoConnect securely."
    return "Sophos/Cyberoam connectivity monitoring, secure login, and service management"


def password_hint_text(*, setup_required: bool) -> str:
    if setup_required:
        return "Password is required for initial setup."
    return "Leave blank to keep the saved credential."


@dataclass(frozen=True)
class OnboardingCheckSummary:
    """Distinguishes network reachability from actual portal authentication."""

    adapter_status: str
    portal_reachability: str
    vault_status: str
    certificate_trust: str
    startup_preference: str
    username: str
    portal_url: str
    network_interface: str
    reachability_note: str = (
        "Reachability checks confirm the portal responds on the network — "
        "they do NOT verify your username or password."
    )


def validate_onboarding_fields(
    candidate: dict[str, Any],
    *,
    password: str,
    require_password: bool = True,
) -> tuple[dict[str, str], dict[str, Any] | None]:
    """Validate Step 2 fields and return ``(field_errors, normalized_config_or_none)``."""
    errors: dict[str, str] = {}
    username = str(candidate.get("username", "")).strip()
    if not username:
        errors["username"] = "Enter your portal username or roll number."
    if require_password and not password:
        errors["password"] = "Enter your portal password (stored securely in your OS vault)."

    normalized: dict[str, Any] | None = None
    try:
        normalized = validate_config(candidate, require_username=False)
    except ConfigurationError as exc:
        msg = str(exc)
        lower = msg.casefold()
        if "host" in lower:
            errors["portal_host"] = msg
        elif "port" in lower:
            errors["portal_port"] = msg
        elif "ca bundle" in lower:
            errors["portal_ca_bundle"] = msg
        elif "interval" in lower or "retry" in lower:
            errors["monitoring"] = msg
        elif "username" in lower:
            errors.setdefault("username", msg)
        else:
            errors["general"] = msg

    if errors:
        return errors, None
    return {}, normalized


def build_onboarding_summary(
    config: dict[str, Any],
    *,
    adapter_available: bool | None,
    portal_reachable: bool | None,
    vault_ready: bool,
    enable_startup: bool,
) -> OnboardingCheckSummary:
    """Create a credential-safe Step 3 verification summary (never exposes passwords)."""
    ca = str(config.get("portal_ca_bundle", "") or "").strip()
    allow_self = bool(config.get("allow_self_signed_portal", False))
    if ca:
        cert_status = "Custom CA bundle configured"
    elif allow_self:
        cert_status = "Self-signed certificate allowed (legacy)"
    else:
        cert_status = "Verified HTTPS (system trust)"

    return OnboardingCheckSummary(
        adapter_status=(
            "Available" if adapter_available is True else
            "Not detected" if adapter_available is False else
            "Not tested yet"
        ),
        portal_reachability=(
            "Reachable (credentials not verified)" if portal_reachable is True else
            "Unreachable" if portal_reachable is False else
            "Not tested yet"
        ),
        vault_status="Ready" if vault_ready else "Unavailable",
        certificate_trust=cert_status,
        startup_preference="Start automatically at login" if enable_startup else "Manual start only",
        username=str(config.get("username", "")),
        portal_url=f"{config.get('portal_scheme', 'https')}://{portal_authority(str(config.get('portal_host', '')), int(config.get('portal_port', 8090)))}",
        network_interface=str(config.get("network_interface", "auto")),
    )


def build_onboarding_wizard(
    parent,
    *,
    colors: dict[str, str],
    username,
    password,
    scheme,
    host,
    port,
    interface,
    insecure,
    ca_bundle,
    interval,
    max_backoff,
    show_password,
    on_save_only: Callable[[], None],
    on_save_and_startup: Callable[[], None],
    on_finish: Callable[[], None],
    on_run_reachability: Callable[[], None],
    on_refresh_interfaces: Callable[[], None],
) -> dict:
    """Build the 3-step guided onboarding wizard inside ``parent``."""
    import tkinter as tk
    from tkinter import ttk

    step_var = {"index": 0}
    advanced_open = {"value": False}

    step_labels_frame = ttk.Frame(parent, style="App.TFrame")
    step_labels_frame.pack(fill="x", pady=(0, 12))
    step_badges = []
    for idx, text in enumerate(("1. Welcome", "2. Connection", "3. Verify & Finish")):
        lbl = ttk.Label(step_labels_frame, text=text, style="HintBg.TLabel")
        lbl.pack(side="left", padx=(0, 18))
        step_badges.append(lbl)

    step_host = ttk.Frame(parent, style="Surface.TFrame", padding=24)
    step_host.pack(fill="both", expand=True)

    # Step 1 — Welcome
    step1 = ttk.Frame(step_host, style="Card.TFrame")
    ttk.Label(step1, text="Welcome to AutoConnect", style="Section.TLabel").pack(anchor="w")
    ttk.Label(
        step1,
        text="AutoConnect monitors your wired Ethernet connection and keeps your authorized Sophos/Cyberoam portal session signed in automatically.",
        style="StatusText.TLabel",
        wraplength=560,
    ).pack(anchor="w", pady=(8, 14))
    ttk.Label(step1, text="Supported environment", style="CardTitle.TLabel").pack(anchor="w")
    ttk.Label(
        step1,
        text="Windows, macOS, and Linux networks using a Sophos or Cyberoam captive portal over HTTPS.",
        style="Body.TLabel",
    ).pack(anchor="w", pady=(3, 12))
    ttk.Label(step1, text="Local credential storage", style="CardTitle.TLabel").pack(anchor="w")
    ttk.Label(
        step1,
        text="Your password is stored exclusively in your operating system's encrypted credential vault (Credential Manager, Keychain, or Secret Service) — never in plaintext config files or logs.",
        style="Body.TLabel",
        wraplength=560,
    ).pack(anchor="w", pady=(3, 18))
    ttk.Button(step1, text="Get Started", style="Accent.TButton", command=lambda: go_to_step(1)).pack(anchor="w")

    # Step 2 — Connection Settings
    step2 = ttk.Frame(step_host, style="Card.TFrame")
    step2.columnconfigure(1, weight=1)
    ttk.Label(step2, text="Connection details", style="Section.TLabel").grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 10))
    ttk.Label(step2, text="Username", style="Body.TLabel").grid(row=1, column=0, sticky="w", padx=(0, 12), pady=4)
    ttk.Entry(step2, textvariable=username).grid(row=1, column=1, columnspan=2, sticky="ew", pady=4)
    user_err = tk.StringVar(value="")
    ttk.Label(step2, textvariable=user_err, foreground=colors["danger"], background=colors["surface"]).grid(row=2, column=1, columnspan=2, sticky="w")

    ttk.Label(step2, text="Password", style="Body.TLabel").grid(row=3, column=0, sticky="w", padx=(0, 12), pady=4)
    pw_entry = ttk.Entry(step2, textvariable=password, show="•")
    pw_entry.grid(row=3, column=1, sticky="ew", pady=4)
    ttk.Checkbutton(
        step2,
        text="Show",
        variable=show_password,
        command=lambda: pw_entry.configure(show="" if show_password.get() else "•"),
    ).grid(row=3, column=2, padx=(8, 0))
    pw_err = tk.StringVar(value="")
    ttk.Label(step2, textvariable=pw_err, foreground=colors["danger"], background=colors["surface"]).grid(row=4, column=1, columnspan=2, sticky="w")

    ttk.Label(step2, text="Portal hostname", style="Body.TLabel").grid(row=5, column=0, sticky="w", padx=(0, 12), pady=4)
    ttk.Entry(step2, textvariable=host).grid(row=5, column=1, columnspan=2, sticky="ew", pady=4)
    host_err = tk.StringVar(value="")
    ttk.Label(step2, textvariable=host_err, foreground=colors["danger"], background=colors["surface"]).grid(row=6, column=1, columnspan=2, sticky="w")

    ttk.Label(step2, text="Portal port", style="Body.TLabel").grid(row=7, column=0, sticky="w", padx=(0, 12), pady=4)
    ttk.Entry(step2, textvariable=port, width=10).grid(row=7, column=1, sticky="w", pady=4)
    port_err = tk.StringVar(value="")
    ttk.Label(step2, textvariable=port_err, foreground=colors["danger"], background=colors["surface"]).grid(row=8, column=1, columnspan=2, sticky="w")

    ttk.Label(step2, text="Network adapter", style="Body.TLabel").grid(row=9, column=0, sticky="w", padx=(0, 12), pady=4)
    iface_box = ttk.Combobox(step2, textvariable=interface, state="readonly")
    iface_box.grid(row=9, column=1, sticky="ew", pady=4)
    ttk.Button(step2, text="Refresh", style="Action.TButton", command=on_refresh_interfaces).grid(row=9, column=2, padx=(8, 0))

    ttk.Label(step2, text="CA bundle (PEM)", style="Body.TLabel").grid(row=10, column=0, sticky="w", padx=(0, 12), pady=4)
    ttk.Entry(step2, textvariable=ca_bundle).grid(row=10, column=1, columnspan=2, sticky="ew", pady=4)
    ttk.Checkbutton(
        step2,
        text="Allow self-signed portal certificate (legacy)",
        variable=insecure,
    ).grid(row=11, column=1, columnspan=2, sticky="w", pady=(2, 6))

    adv_frame = ttk.Frame(step2, style="Card.TFrame")
    ttk.Label(adv_frame, text="Protocol", style="Body.TLabel").grid(row=0, column=0, sticky="w", padx=(0, 12), pady=3)
    ttk.Combobox(adv_frame, textvariable=scheme, values=("https", "http"), state="readonly", width=10).grid(row=0, column=1, sticky="w")
    ttk.Label(adv_frame, text="Check interval (s)", style="Body.TLabel").grid(row=1, column=0, sticky="w", padx=(0, 12), pady=3)
    ttk.Spinbox(adv_frame, from_=15, to=3600, increment=15, textvariable=interval, width=10).grid(row=1, column=1, sticky="w")
    ttk.Label(adv_frame, text="Max retry delay (s)", style="Body.TLabel").grid(row=2, column=0, sticky="w", padx=(0, 12), pady=3)
    ttk.Spinbox(adv_frame, from_=30, to=3600, increment=30, textvariable=max_backoff, width=10).grid(row=2, column=1, sticky="w")

    def toggle_advanced() -> None:
        advanced_open["value"] = not advanced_open["value"]
        if advanced_open["value"]:
            adv_frame.grid(row=13, column=0, columnspan=3, sticky="ew", pady=(6, 4))
            adv_btn.configure(text="Hide advanced settings")
        else:
            adv_frame.grid_forget()
            adv_btn.configure(text="Show advanced settings")

    adv_btn = ttk.Button(step2, text="Show advanced settings", style="Action.TButton", command=toggle_advanced)
    adv_btn.grid(row=12, column=0, columnspan=2, sticky="w", pady=(6, 4))

    step2_nav = ttk.Frame(step2, style="Card.TFrame")
    step2_nav.grid(row=14, column=0, columnspan=3, sticky="ew", pady=(14, 0))
    ttk.Button(step2_nav, text="Back", style="Action.TButton", command=lambda: go_to_step(0)).pack(side="left")

    def validate_and_next() -> None:
        errs, _ = validate_onboarding_fields(
            {
                "username": username.get(),
                "portal_scheme": scheme.get(),
                "portal_host": host.get(),
                "portal_port": port.get(),
                "check_interval_seconds": interval.get(),
                "login_backoff_max_seconds": max_backoff.get(),
                "network_interface": interface.get(),
                "allow_self_signed_portal": insecure.get(),
                "portal_ca_bundle": ca_bundle.get(),
            },
            password=password.get(),
            require_password=True,
        )
        user_err.set(errs.get("username", ""))
        pw_err.set(errs.get("password", ""))
        host_err.set(errs.get("portal_host", ""))
        port_err.set(errs.get("portal_port", ""))
        if not errs:
            go_to_step(2)
            on_run_reachability()

    ttk.Button(step2_nav, text="Continue", style="Accent.TButton", command=validate_and_next).pack(side="right")

    # Step 3 — Verify & Finish
    step3 = ttk.Frame(step_host, style="Card.TFrame")
    ttk.Label(step3, text="Verify & finish", style="Section.TLabel").pack(anchor="w")
    ttk.Label(
        step3,
        text="Review your configuration below. Note: a reachability test checks network access to the portal — it does NOT verify your password.",
        style="StatusText.TLabel",
        wraplength=560,
    ).pack(anchor="w", pady=(6, 12))
    summary_text = tk.StringVar(value="Running reachability check…")
    ttk.Label(step3, textvariable=summary_text, style="Body.TLabel", justify="left").pack(anchor="w", pady=(0, 12))
    ttk.Button(step3, text="Run reachability test", style="Action.TButton", command=on_run_reachability).pack(anchor="w", pady=(0, 14))

    step3_nav = ttk.Frame(step3, style="Card.TFrame")
    step3_nav.pack(fill="x", pady=(10, 0))
    ttk.Button(step3_nav, text="Back", style="Action.TButton", command=lambda: go_to_step(1)).pack(side="left")
    ttk.Button(step3_nav, text="Finish", style="Action.TButton", command=on_finish).pack(side="right", padx=(8, 0))
    ttk.Button(step3_nav, text="Save & enable startup", style="Accent.TButton", command=on_save_and_startup).pack(side="right", padx=(8, 0))
    ttk.Button(step3_nav, text="Save settings", style="Action.TButton", command=on_save_only).pack(side="right")

    steps = (step1, step2, step3)

    def go_to_step(index: int) -> None:
        step_var["index"] = max(0, min(2, index))
        for i, frame in enumerate(steps):
            frame.pack_forget()
            step_badges[i].configure(foreground=colors["primary"] if i == step_var["index"] else colors["muted"])
        steps[step_var["index"]].pack(fill="both", expand=True)

    def update_summary(summary: OnboardingCheckSummary) -> None:
        summary_text.set(
            f"Username: {summary.username}\n"
            f"Portal URL: {summary.portal_url}\n"
            f"Adapter: {summary.network_interface} ({summary.adapter_status})\n"
            f"Portal reachability: {summary.portal_reachability}\n"
            f"Credential vault: {summary.vault_status}\n"
            f"Certificate trust: {summary.certificate_trust}\n"
            f"Startup: {summary.startup_preference}\n\n"
            f"{summary.reachability_note}"
        )

    go_to_step(0)
    return {
        "iface_box": iface_box,
        "password_entry": pw_entry,
        "go_to_step": go_to_step,
        "update_summary": update_summary,
    }
