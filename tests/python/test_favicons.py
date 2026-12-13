from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/favicons.py"
spec = importlib.util.spec_from_file_location("favicons", SCRIPT)
if spec is None or spec.loader is None:
    raise RuntimeError(f"cannot load {SCRIPT}")
favicons = importlib.util.module_from_spec(spec)
spec.loader.exec_module(favicons)


class Favicons(unittest.TestCase):
    def test_generated_favicons_match_committed_static_assets(self) -> None:
        lines, grid = favicons.read_mark((ROOT / "layouts/_partials/mark.html").read_text())
        self.assertEqual(favicons.svg(lines), (ROOT / "static/favicon.svg").read_text())
        self.assertEqual(favicons.png(grid, 32, 2), (ROOT / "static/favicon.png").read_bytes())
        self.assertEqual(favicons.png(grid, 180, 9), (ROOT / "static/apple-touch-icon.png").read_bytes())

    def test_read_mark_rejects_missing_block(self) -> None:
        with self.assertRaises(SystemExit):
            favicons.read_mark("<svg></svg>")

    def test_read_mark_rejects_overlapping_rects(self) -> None:
        rows = [f'<rect x="0" y="{y}" width="1" height="1"/>' for y in range(16)]
        rows[0] = '<rect x="0" y="0" width="2" height="1"/><rect x="1" y="0" width="1" height="1"/>'
        mark = "<svg>\n" + "\n".join(rows) + '\n<g class="knockout"></g></svg>'
        with self.assertRaises(SystemExit):
            favicons.read_mark(mark)


if __name__ == "__main__":
    unittest.main()
