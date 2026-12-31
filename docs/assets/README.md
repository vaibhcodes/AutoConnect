# Screenshot & Demo Capture Guide

Real screenshots and demo video recordings were **not** generated in the headless Phase 18 environment because `Pillow`, `ffmpeg`, and desktop capture tooling are not installed globally.

To capture genuine assets on an interactive desktop without exposing real credentials or network data:

```powershell
# Launch UI preview mode using simulated fixtures
python -m autoconnect setup --preview --pane overview
python -m autoconnect setup --preview --pane connection
python -m autoconnect setup --preview --pane speedtest
python -m autoconnect setup --preview --pane diagnostics
python -m autoconnect setup --preview --pane preferences
```

Save captured files to `docs/assets/screenshots/`:
- `overview-light.png`
- `overview-dark.png`
- `onboarding.png`
- `connection-settings.png`
- `speed-test.png`
- `diagnostics.png`
- `preferences.png`
- `update-dialog.png`
- `system-tray.png`

Recommended video capture target: `1920x1080`, `30 FPS`, H.264 (`yuv420p`), 30–45 seconds silent or original authorized audio.
