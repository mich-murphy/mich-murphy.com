#!/usr/bin/env python3

from __future__ import annotations

import gzip
import shutil
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

HOME_PLACEHOLDER = "__HOME__"
JS_PLACEHOLDER = "__JS__"
MAX_GZIP_BYTES = 13312
PRECOMPRESSED = {".woff2", ".png", ".jpg", ".jpeg", ".webp", ".avif", ".gif"}


class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.script_tags: list[str] = []
        self.script_text: list[str] = []
        self.fetched: list[str] = []
        self.in_script = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {name: (value or "").strip() for name, value in attrs}
        if tag == "script":
            if attributes.get("type", "").lower() != "application/ld+json":
                self.script_tags.append(self.get_starttag_text() or "<script>")
                self.in_script = True
        elif tag == "link":
            rel = attributes.get("rel", "").lower().split()
            svg_icon = "icon" in rel and attributes.get("type", "").lower() == "image/svg+xml"
            if ("preload" in rel or svg_icon) and attributes.get("href"):
                self.fetched.append(attributes["href"])

    def handle_endtag(self, tag: str) -> None:
        if tag == "script":
            self.in_script = False

    def handle_data(self, data: str) -> None:
        if self.in_script:
            self.script_text.append(data)


def parse(html: str) -> PageParser:
    parser = PageParser()
    parser.feed(html)
    parser.close()
    return parser


def gzipped_size(data: bytes) -> int:
    return len(gzip.compress(data, compresslevel=9, mtime=0))


def sent_size(path: Path) -> int:
    if path.suffix.lower() in PRECOMPRESSED:
        return path.stat().st_size
    return gzipped_size(path.read_bytes())


def kb(size: int) -> str:
    tenths = (size * 10 + 512) // 1024
    return f"{tenths // 10}.{tenths % 10} KB"


def compress_pngs(site: Path, failures: list[str]) -> str | None:
    pngs = sorted(p for p in site.rglob("*.png") if p.is_file())
    if not pngs:
        return None
    oxipng = shutil.which("oxipng")
    if oxipng is None:
        failures.append("oxipng isn't on PATH, so the PNGs weren't compressed; run this in the devShell")
        return None
    before = sum(png.stat().st_size for png in pngs)
    command = [oxipng, "--quiet", "--opt", "4", "--", *map(str, pngs)]
    if subprocess.run(command, check=False).returncode:  # noqa: S603
        failures.append(f"oxipng failed on the PNGs in {site}")
        return None
    after = sum(png.stat().st_size for png in pngs)
    return f"compressed {len(pngs)} PNGs from {kb(before)} to {kb(after)}"


def read_page(page: Path, failures: list[str]) -> str | None:
    try:
        return page.read_bytes().decode()
    except UnicodeDecodeError as error:
        failures.append(f"{page}: isn't UTF-8, at byte {error.start}")
        return None


def homepage_figures(index: Path, index_html: str, failures: list[str]) -> tuple[str, str]:
    site = index.parent
    parsed = parse(index_html)
    assets = 0
    for href in parsed.fetched:
        asset = site / unquote(urlsplit(href).path).lstrip("/")
        if asset.is_file():
            assets += sent_size(asset)
        else:
            failures.append(f"{index}: its head fetches {href}, which isn't in {site}")
    script = kb(gzipped_size("".join(parsed.script_text).encode()))

    unsized = index_html.replace(JS_PLACEHOLDER, script)
    home = kb(gzipped_size(unsized.encode()) + assets)
    for _ in range(5):
        remeasured = kb(gzipped_size(unsized.replace(HOME_PLACEHOLDER, home).encode()) + assets)
        if remeasured == home:
            break
        home = remeasured
    return home, script


def main() -> int:
    site = Path(sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] else "public")
    max_bytes = MAX_GZIP_BYTES
    if not site.is_dir():
        print(f"postbuild: {site} does not exist; build the site first", file=sys.stderr)
        return 2

    failures: list[str] = []
    paths = sorted(p for p in site.rglob("*.html") if p.is_file())
    texts = {page: text for page in paths if (text := read_page(page, failures)) is not None}

    index = site / "index.html"
    home = script = None
    if HOME_PLACEHOLDER in (index_html := texts.get(index, "")):
        home, script = homepage_figures(index, index_html, failures)

    pages = len(paths)
    written = largest = 0
    largest_page = None
    for page, html in texts.items():
        if page != index and (script_tags := parse(html).script_tags):
            failures.append(f"{page}: a script outside the index: {script_tags[0]}")

        if HOME_PLACEHOLDER in html:
            if home is None:
                failures.append(f"{page}: its footer needs the homepage's size, but {index} has no {HOME_PLACEHOLDER}")
            else:
                html = html.replace(HOME_PLACEHOLDER, home).replace(JS_PLACEHOLDER, script)
                page.write_bytes(html.encode())
                written += 1

        size = gzipped_size(html.encode())
        if size > largest:
            largest, largest_page = size, page
        if size > max_bytes:
            failures.append(f"{page}: {size} B gzipped, over the {max_bytes} B limit")

    if pages == 0:
        failures.append(f"{site}: no HTML pages")

    compressed = compress_pngs(site, failures)

    if written:
        print(
            f"postbuild: checked {pages} pages in {site}, and wrote the homepage's {home} and the site's {script} of "
            f"script into {written} footers"
        )
    else:
        print(f"postbuild: checked {pages} pages in {site}; no footer to write")
    if largest_page:
        print(
            f"postbuild: largest is {largest_page} at {kb(largest)} ({largest} B gzipped), "
            f"limit {kb(max_bytes)} ({max_bytes} B)"
        )
    if compressed:
        print(f"postbuild: {compressed}")
    if failures:
        sys.stdout.flush()
        plural = "" if len(failures) == 1 else "s"
        print(f"postbuild: {len(failures)} failure{plural}", *failures, sep="\n", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
