#!/usr/bin/env python3

import re
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "static"
MARK = ROOT / "layouts/_partials/mark.html"
CSS = ROOT / "assets/css/main.css"

CELLS = 16
PNG_FILTER_NONE = 0
RECT = re.compile(r'<rect x="(\d+)" y="(\d+)" width="(\d+)" height="1"/>')


def read_palette(css: str) -> tuple[dict[str, str], dict[str, str]]:
    light, dark = {}, {}
    for name in ("bg", "fg"):
        match = re.search(rf"--{name}: light-dark\((#[0-9a-f]{{6}}), (#[0-9a-f]{{6}})\);", css)
        if not match:
            raise SystemExit(f"favicons: {CSS.name} has no --{name}: light-dark(#rrggbb, #rrggbb);")
        light[name], dark[name] = match.groups()
    return light, dark


LIGHT, DARK = read_palette(CSS.read_text())


def read_mark(mark: str) -> tuple[list[str], list[list[bool]]]:
    match = re.search(r'<svg[^>]*>\n(.*?)<g class="knockout">', mark, re.DOTALL)
    if not match:
        raise SystemExit(f'favicons: {MARK.name} has no <svg>...<g class="knockout"> block')
    lines = [line for line in match.group(1).splitlines() if line.strip()]
    if len(lines) != CELLS:
        raise SystemExit(f"favicons: found {len(lines)} fg rect rows in {MARK.name}, not {CELLS}")
    grid = [[False] * CELLS for _ in range(CELLS)]
    for y, line in enumerate(lines):
        runs = RECT.findall(line)
        if (
            len(runs) != line.count("<rect")
            or "".join(f'<rect x="{x}" y="{ry}" width="{w}" height="1"/>' for x, ry, w in runs) != line
        ):
            raise SystemExit(f"favicons: unexpected rect markup on row {y} in {MARK.name}")
        for x_str, ry_str, w_str in runs:
            x, ry, w = int(x_str), int(ry_str), int(w_str)
            if ry != y or x < 0 or w < 1 or x + w > CELLS:
                raise SystemExit(f"favicons: out-of-bounds rect on row {y} in {MARK.name}")
            for i in range(w):
                if grid[y][x + i]:
                    raise SystemExit(f"favicons: overlapping rect at ({x + i}, {y}) in {MARK.name}")
                grid[y][x + i] = True
    return lines, grid


def svg(lines: list[str]) -> str:
    return "\n".join(
        [
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" shape-rendering="crispEdges">',
            "<!-- The Shadow stamp, drawn by scripts/favicons.py -->",
            f"<style>@media (prefers-color-scheme:light){{.p{{fill:{LIGHT['bg']}}}.m{{fill:{LIGHT['fg']}}}}}</style>",
            f'<rect class="p" width="16" height="16" fill="{DARK["bg"]}"/>',
            f'<g class="m" fill="{DARK["fg"]}">',
            *lines,
            "</g>",
            "</svg>",
            "",
        ]
    )


def png(grid: list[list[bool]], size: int, cell: int) -> bytes:
    margin = (size - CELLS * cell) // 2
    bg, fg = (bytes.fromhex(DARK[k][1:]) for k in ("bg", "fg"))
    raw = bytearray()
    for y in range(size):
        raw.append(PNG_FILTER_NONE)
        for x in range(size):
            mx, my = (x - margin) // cell, (y - margin) // cell
            on = 0 <= mx < CELLS and 0 <= my < CELLS and grid[my][mx]
            raw += fg if on else bg

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    return b"".join(
        [
            b"\x89PNG\r\n\x1a\n",
            chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)),
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)),
            chunk(b"IEND", b""),
        ]
    )


def main() -> None:
    lines, grid = read_mark(MARK.read_text())
    (STATIC / "favicon.svg").write_text(svg(lines))
    (STATIC / "favicon.png").write_bytes(png(grid, 32, 2))
    (STATIC / "apple-touch-icon.png").write_bytes(png(grid, 180, 9))


if __name__ == "__main__":
    main()
