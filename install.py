#!/usr/bin/env python3
"""Install/update the private AutoConnect runtime and dispatch a management command."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import venv

APP_NAME = "WiFiAgent"


def runtime_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return base / APP_NAME / "runtime"


def _venv_python(environment: Path) -> Path:
    if os.name == "nt":
        return environment / "Scripts" / "python.exe"
    return environment / "bin" / "python"


def _venv_is_healthy(environment: Path) -> bool:
    python = _venv_python(environment)
    if not python.is_file():
        return False
    try:
        result = subprocess.run(
            [str(python), "-c", "import pip"],
            capture_output=True,
            timeout=10,
        )
        return result.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def stage_runtime_files(source: Path, runtime: Path) -> Path:
    """Copy launcher, package, requirements, and assets into ``runtime`` safely.

    Stages the ``autoconnect`` package and ``assets`` into temporary sibling
    directories first so a failed copy never leaves the previous installation unusable.
    """
    source_package = source / "autoconnect"
    if not source_package.is_dir():
        raise RuntimeError("Error: 'autoconnect' package directory was not found.")
    source_script = source / "wifi_agent.py"
    source_requirements = source / "requirements.txt"
    if not source_script.is_file() or not source_requirements.is_file():
        raise RuntimeError("Error: 'wifi_agent.py' or 'requirements.txt' was not found.")

    runtime.mkdir(parents=True, exist_ok=True)
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo")

    # Stage package directory first, then swap cleanly.
    staged_package = runtime / f".autoconnect.stage-{os.getpid()}"
    backup_package = runtime / f".autoconnect.bak-{os.getpid()}"
    target_package = runtime / "autoconnect"
    if staged_package.exists():
        shutil.rmtree(staged_package)
    if backup_package.exists():
        shutil.rmtree(backup_package)
    shutil.copytree(source_package, staged_package, ignore=ignore)
    try:
        if target_package.exists():
            target_package.replace(backup_package)
        staged_package.replace(target_package)
        if backup_package.exists():
            shutil.rmtree(backup_package, ignore_errors=True)
    except Exception:
        if backup_package.exists() and not target_package.exists():
            backup_package.replace(target_package)
        if staged_package.exists():
            shutil.rmtree(staged_package, ignore_errors=True)
        raise

    # Stage assets directory if present.
    source_assets = source / "assets"
    if source_assets.is_dir():
        staged_assets = runtime / f".assets.stage-{os.getpid()}"
        backup_assets = runtime / f".assets.bak-{os.getpid()}"
        target_assets = runtime / "assets"
        if staged_assets.exists():
            shutil.rmtree(staged_assets)
        if backup_assets.exists():
            shutil.rmtree(backup_assets)
        shutil.copytree(source_assets, staged_assets)
        try:
            if target_assets.exists():
                target_assets.replace(backup_assets)
            staged_assets.replace(target_assets)
            if backup_assets.exists():
                shutil.rmtree(backup_assets, ignore_errors=True)
        except Exception:
            if backup_assets.exists() and not target_assets.exists():
                backup_assets.replace(target_assets)
            if staged_assets.exists():
                shutil.rmtree(staged_assets, ignore_errors=True)
            raise

    installed_script = runtime / "wifi_agent.py"
    installed_requirements = runtime / "requirements.txt"
    shutil.copy2(source_script, installed_script)
    shutil.copy2(source_requirements, installed_requirements)
    return installed_script


def main() -> int:
    if sys.version_info < (3, 10):
        print("Python 3.10 or newer is required.", file=sys.stderr)
        return 2
    source = Path(__file__).resolve().parent
    runtime = runtime_dir()
    try:
        installed_script = stage_runtime_files(source, runtime)
    except (OSError, RuntimeError) as exc:
        print(str(exc), file=sys.stderr)
        return 2

    installed_requirements = runtime / "requirements.txt"
    environment = runtime / ".venv"
    if not environment.exists() or not _venv_is_healthy(environment):
        if environment.exists():
            print("Repairing incomplete local Python environment…")
            shutil.rmtree(environment, ignore_errors=True)
        else:
            print("Creating the local Python environment…")
        venv.EnvBuilder(with_pip=True).create(environment)

    python = _venv_python(environment)
    requirement_hash = hashlib.sha256(installed_requirements.read_bytes()).hexdigest()
    marker = runtime / ".requirements-installed"
    if not marker.exists() or marker.read_text(encoding="ascii", errors="ignore") != requirement_hash:
        print("Installing/updating required packages…")
        subprocess.run(
            [str(python), "-m", "pip", "install", "--disable-pip-version-check", "-r", str(installed_requirements)],
            check=True,
        )
        marker.write_text(requirement_hash, encoding="ascii")

    command = sys.argv[1:] or ["setup"]
    return subprocess.call([str(python), str(installed_script), *command])


if __name__ == "__main__":
    raise SystemExit(main())
