from __future__ import annotations

import struct
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


class BrandingAssetsTests(unittest.TestCase):
    def test_svg_master_exists_with_brand_colors(self) -> None:
        svg = REPO_ROOT / "assets" / "branding" / "autoconnect.svg"
        self.assertTrue(svg.is_file())
        content = svg.read_text(encoding="utf-8")
        self.assertIn("<svg", content)
        self.assertIn("#131B2B", content)
        self.assertIn("#2F4A63", content)
        self.assertIn("#5B91A3", content)
        self.assertIn("#CFEAE0", content)

    def test_all_png_icons_have_valid_headers_and_dimensions(self) -> None:
        for size in (16, 32, 64, 128, 256, 512, 1024):
            path = REPO_ROOT / "assets" / "icons" / f"autoconnect-{size}.png"
            self.assertTrue(path.is_file(), f"Missing {path}")
            data = path.read_bytes()
            self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
            width, height = struct.unpack(">II", data[16:24])
            self.assertEqual((width, height), (size, size))

    def test_ico_container_is_valid_and_multi_size(self) -> None:
        path = REPO_ROOT / "assets" / "icons" / "autoconnect.ico"
        self.assertTrue(path.is_file())
        data = path.read_bytes()
        reserved, icon_type, count = struct.unpack("<HHH", data[:6])
        self.assertEqual((reserved, icon_type), (0, 1))
        self.assertEqual(count, 7)

    def test_icns_container_is_valid(self) -> None:
        path = REPO_ROOT / "assets" / "icons" / "autoconnect.icns"
        self.assertTrue(path.is_file())
        data = path.read_bytes()
        self.assertEqual(data[:4], b"icns")
        declared_size = struct.unpack(">I", data[4:8])[0]
        self.assertEqual(declared_size, len(data))

    def test_branding_guide_exists(self) -> None:
        guide = REPO_ROOT / "docs" / "branding-guide.md"
        self.assertTrue(guide.is_file())


if __name__ == "__main__":
    unittest.main()
