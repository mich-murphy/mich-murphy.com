#!/usr/bin/env python3

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXT = r"(?:html|css|js|mjs|py|sh|toml|json|jsonc|xml|md|txt|yaml|nix)"
REF = re.compile(rf"(?<![\w/.:@~$<>{{}}%+-])((?:[\w-]+/)*[\w-]+(?:\.[\w-]+)*\.{EXT})(?![\w./-])")
BASES = ["", "layouts/", "layouts/_partials/", "assets/", "content/posts/"]
OUTPUTS = {"index.html", "index.md", "index.xml", "search.json", "atom.xml", "node.js", "response.json"}
OUTPUTS |= {"css/home-filters-built.css", "outputFormats.json", "docs/design/HANDOVER.md"}
EXAMPLES = {"posts/NAME.md", "posts/POST_SLUG.md", "posts/POST_SLUG/index.md", "content/posts/POST_SLUG/index.md"}
SKIP = ("content/posts/", "tests/")


def main() -> int:
    command = ["git", "ls-files"]
    tracked = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()  # noqa: S603
    names = {Path(f).name for f in tracked}
    missing = []
    for f in tracked:
        if f.startswith(SKIP) or not re.search(rf"\.{EXT}$", f):
            continue
        for n, line in enumerate((ROOT / f).read_text().splitlines(), 1):
            for ref in REF.findall(line):
                if ref in OUTPUTS or ref in EXAMPLES:
                    continue
                found = any((ROOT / base / ref).exists() for base in BASES) if "/" in ref else ref in names
                if not found:
                    missing.append(f"{f}:{n}: {ref}")
    if missing:
        print("check-refs: these name files that don't exist:", *missing, sep="\n  ", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
