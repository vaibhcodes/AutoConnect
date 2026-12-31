#!/usr/bin/env python3
"""Generate AutoConnect icons (PNG, ICO, ICNS) and Windows version metadata."""

from __future__ import annotations

import argparse
import math
import re
import struct
import zlib
from pathlib import Path

PRODUCT_NAME = "AutoConnect"
PUBLISHER = "vaibhcodes"
PROJECT_URL = "https://github.com/vaibhcodes/AutoConnect"

ICON_SIZES = (1024, 512, 256, 128, 64, 32, 16)
ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)

NAVY = (19, 27, 43, 255)          # #131B2B Midnight Navy
SLATE = (47, 74, 99, 255)         # #2F4A63 Steel Slate
TEAL = (91, 145, 163, 255)        # #5B91A3 Coastal Teal
MINT = (207, 234, 224, 255)       # #CFEAE0 Seafoam Mint
WHITE = (255, 255, 255, 255)      # #FFFFFF


def normalized_version(value: str) -> tuple[str, tuple[int, int, int, int]]:
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", value.strip())
    if not match:
        raise ValueError("Version must contain three numeric components, for example 1.2.0.")
    release = tuple(int(part) for part in match.groups())
    parts = (*release, 0)
    if any(part > 65535 for part in parts):
        raise ValueError("Each version component must be between 0 and 65535.")
    display = ".".join(str(part) for part in release)
    return display, parts


def _dist_to_segment(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> float:
    dx, dy = x2 - x1, y2 - y1
    length_sq = dx * dx + dy * dy
    if length_sq == 0:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / length_sq))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def _inside_rounded_rect(px: float, py: float, x0: float, y0: float, x1: float, y1: float, r: float) -> bool:
    cx = max(x0 + r, min(x1 - r, px))
    cy = max(y0 + r, min(y1 - r, py))
    return (px - cx) ** 2 + (py - cy) ** 2 <= r * r


def _render_icon_rgba(size: int) -> bytes:
    """Render the AutoConnect connected-nodes 'A' geometric mark as raw RGBA bytes."""
    scale = size / 1024.0
    out = bytearray(size * size * 4)
    x0, y0, x1, y1, radius = 64 * scale, 64 * scale, 960 * scale, 960 * scale, 224 * scale
    lx1, ly1, ax, ay, rx1, ry1 = 296 * scale, 736 * scale, 512 * scale, 272 * scale, 728 * scale, 736 * scale
    cx1, cy1, cx2, cy2 = 368 * scale, 584 * scale, 656 * scale, 584 * scale
    leg_r = max(1.0, 42 * scale)
    bar_r = max(0.9, 32 * scale)
    node_r = max(1.2, 56 * scale)
    apex_r = max(1.4, 64 * scale)

    idx = 0
    for y in range(size):
        py = y + 0.5
        for x in range(size):
            px = x + 0.5
            if not _inside_rounded_rect(px, py, x0, y0, x1, y1, radius):
                idx += 4
                continue
            color = NAVY
            if not _inside_rounded_rect(px, py, 88 * scale, 88 * scale, 936 * scale, 936 * scale, 200 * scale):
                color = SLATE
            if _dist_to_segment(px, py, cx1, cy1, cx2, cy2) <= bar_r:
                color = TEAL
            if (
                _dist_to_segment(px, py, lx1, ly1, ax, ay) <= leg_r
                or _dist_to_segment(px, py, rx1, ry1, ax, ay) <= leg_r
                or math.hypot(px - lx1, py - ly1) <= node_r
                or math.hypot(px - rx1, py - ry1) <= node_r
                or math.hypot(px - ax, py - ay) <= apex_r
            ):
                color = MINT
            out[idx] = color[0]
            out[idx + 1] = color[1]
            out[idx + 2] = color[2]
            out[idx + 3] = color[3]
            idx += 4
    return bytes(out)


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)


def encode_png(size: int, rgba: bytes) -> bytes:
    """Encode raw RGBA bytes into a valid PNG byte stream (pure stdlib)."""
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    stride = size * 4
    raw = bytearray()
    for row in range(size):
        raw.append(0)  # filter type 0
        start = row * stride
        raw.extend(rgba[start : start + stride])
    idat = zlib.compress(bytes(raw), level=6)
    return b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr) + _png_chunk(b"IDAT", idat) + _png_chunk(b"IEND", b"")


def encode_ico(images: list[tuple[int, bytes]]) -> bytes:
    """Pack PNG-encoded square icons into a valid multi-size Windows .ico container."""
    count = len(images)
    header = struct.pack("<HHH", 0, 1, count)
    offset = 6 + 16 * count
    entries = bytearray()
    payload = bytearray()
    for size, png_bytes in images:
        dim = 0 if size >= 256 else size
        entries.extend(struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(png_bytes), offset))
        payload.extend(png_bytes)
        offset += len(png_bytes)
    return header + bytes(entries) + bytes(payload)


def encode_icns(images: dict[int, bytes]) -> bytes:
    """Pack PNG-encoded square icons into a valid Apple .icns container."""
    type_map = {
        16: b"icp4",
        32: b"icp5",
        64: b"icp6",
        128: b"ic07",
        256: b"ic08",
        512: b"ic09",
        1024: b"ic10",
    }
    body = bytearray()
    for size in sorted(images):
        tag = type_map.get(size)
        if tag is None:
            continue
        png = images[size]
        body.extend(tag + struct.pack(">I", len(png) + 8) + png)
    return b"icns" + struct.pack(">I", len(body) + 8) + bytes(body)


def windows_version_file(version: str, components: tuple[int, int, int, int]) -> str:
    numeric = ", ".join(str(part) for part in components)
    return f"""# UTF-8
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=({numeric}),
    prodvers=({numeric}),
    mask=0x3F,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable(
        '040904B0',
        [
          StringStruct('CompanyName', '{PUBLISHER}'),
          StringStruct('FileDescription', '{PRODUCT_NAME}'),
          StringStruct('FileVersion', '{version}'),
          StringStruct('InternalName', 'AutoConnect'),
          StringStruct('LegalCopyright', 'Copyright (c) {PUBLISHER}'),
          StringStruct('OriginalFilename', 'AutoConnect.exe'),
          StringStruct('ProductName', '{PRODUCT_NAME}'),
          StringStruct('ProductVersion', '{version}'),
          StringStruct('Comments', '{PROJECT_URL}')
        ]
      )
    ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""


def generate_icon_set(output_dir: Path, *, export_pngs: bool = False) -> dict[str, Path]:
    """Generate ``autoconnect.ico``, ``autoconnect.icns``, and optional PNGs."""
    output_dir.mkdir(parents=True, exist_ok=True)
    needed_sizes = sorted(set(ICON_SIZES) | set(ICO_SIZES))
    png_by_size: dict[int, bytes] = {}
    for size in needed_sizes:
        png_by_size[size] = encode_png(size, _render_icon_rgba(size))

    created: dict[str, Path] = {}
    if export_pngs:
        for size in ICON_SIZES:
            target = output_dir / f"autoconnect-{size}.png"
            target.write_bytes(png_by_size[size])
            created[f"png_{size}"] = target

    ico_bytes = encode_ico([(s, png_by_size[s]) for s in ICO_SIZES])
    ico_path = output_dir / "autoconnect.ico"
    ico_path.write_bytes(ico_bytes)
    created["ico"] = ico_path

    icns_bytes = encode_icns({s: png_by_size[s] for s in ICON_SIZES})
    icns_path = output_dir / "autoconnect.icns"
    icns_path.write_bytes(icns_bytes)
    created["icns"] = icns_path
    return created


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--export-pngs", action="store_true", help="also write autoconnect-<size>.png files")
    args = parser.parse_args()

    version, components = normalized_version(args.version)
    created = generate_icon_set(args.output_dir, export_pngs=args.export_pngs)
    # Keep legacy filenames alongside new autoconnect.* icons for upgrade compatibility.
    (args.output_dir / "wifi-agent.ico").write_bytes(created["ico"].read_bytes())
    (args.output_dir / "wifi-agent.icns").write_bytes(created["icns"].read_bytes())
    (args.output_dir / "windows-version-info.txt").write_text(
        windows_version_file(version, components),
        encoding="utf-8",
    )
    (args.output_dir / "wifi_agent_build.py").write_text(
        f'"""Generated build metadata; do not edit."""\n\nBUILD_VERSION = "{version}"\n',
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
