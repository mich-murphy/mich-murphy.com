#!/usr/bin/env python3

import hashlib
import io
import urllib.request
import zipfile
from pathlib import Path

import tomllib
from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

VERSION = "1.400"
URL = f"https://github.com/githubnext/monaspace/releases/download/v{VERSION}/monaspace-variable-v{VERSION}.zip"
SHA256 = "b69a7f2a3c455c89dcb6cc23b61bb3fb8beecba728ccdebeccd80577e58de0c8"
DOWNLOAD_TIMEOUT_SECONDS = 60

FS_ITALIC = 1 << 0
FS_BOLD = 1 << 5
FS_REGULAR = 1 << 6
MAC_BOLD = 1 << 0
MAC_ITALIC = 1 << 1

FACES = {"Ar": "Argon", "Xe": "Xenon", "Rn": "Radon", "Kr": "Krypton"}
STYLES = {"Regular": (400, 0), "Bold": (700, 0), "Italic": (400, -11)}
WEB = [
    ("Ar", "Regular"),
    ("Ar", "Bold"),
    ("Ar", "Italic"),
    ("Xe", "Regular"),
    ("Xe", "Bold"),
    ("Rn", "Regular"),
    ("Kr", "Regular"),
]
CARDS = [("Xe", "Bold"), ("Kr", "Regular")]

LATIN = (
    "U+0020-007E,U+00A0-00A3,U+00A5-00AB,U+00AE-00B1,U+00B4,U+00B6-00B8,U+00BA-00BB,U+00BF-00FF,U+2013-2014,"
    "U+2018-201A,U+201C-201D,U+2022,U+2026"
)
BOX = "U+2500,U+2502,U+250C,U+2510,U+2514,U+2518,U+251C,U+2524,U+252C,U+2534,U+253C"
WEB_CHARS = {
    "Ar": f"{LATIN},{BOX}",
    "Xe": LATIN,
    "Rn": "U+0020-007E,U+00A0,U+00B7,U+2013-2014,U+2018-201D,U+2022,U+2026",
    "Kr": f"{LATIN},U+2039-203A",
}
ROOT = Path(__file__).resolve().parent.parent

CARD = ",".join(f"U+{r}" for r in tomllib.loads((ROOT / "data/card_chars.toml").read_text())["ranges"])


def unicodes(ranges: str) -> list[int]:
    points = []
    for r in ranges.split(","):
        first, _, last = r.removeprefix("U+").partition("-")
        points.extend(range(int(first, 16), int(last or first, 16) + 1))
    return points


# SIL OFL 1.1 Reserved Font Name clause requires renaming subset fonts: https://openfontlicense.org/ofl-faq/#26-what-does-reserved-font-name-mean
def rename(font: TTFont, sym: str, style: str) -> None:
    face, family = FACES[sym], f"MM {sym}"
    name = font["name"]
    for nid in [n.nameID for n in name.names if n.nameID not in (0, 7)]:
        name.removeNames(nameID=nid)
    # OpenType Sanitizer rejects STAT tables referencing removed nameIDs: https://github.com/khaledhosny/ots/blob/main/src/stat.cc
    del font["STAT"]
    for nid, value in {
        1: family,
        2: style,
        3: f"{family} {style} {VERSION}; mich-murphy.com",
        4: f"{family} {style}",
        5: f"Version {VERSION}",
        6: f"MM{sym}-{style}",
        10: f"Monaspace {face} {VERSION} by GitHub Next and Lettermatic, instanced, subset and renamed for "
        "mich-murphy.com under the SIL Open Font License 1.1",
        13: "This Font Software is licensed under the SIL Open Font License, Version 1.1.",
        14: "https://openfontlicense.org",
    }.items():
        name.setName(value, nid, 3, 1, 0x409)
    weight, slant = STYLES[style]
    font["OS/2"].usWeightClass = weight
    bold, italic = weight >= 700, slant != 0
    regular = not (bold or italic)
    fs_mask = FS_ITALIC | FS_BOLD | FS_REGULAR
    fs_flags = (FS_ITALIC if italic else 0) | (FS_BOLD if bold else 0) | (FS_REGULAR if regular else 0)
    font["OS/2"].fsSelection = (font["OS/2"].fsSelection & ~fs_mask) | fs_flags
    font["head"].macStyle = (MAC_BOLD if bold else 0) | (MAC_ITALIC if italic else 0)


def make(var: TTFont, sym: str, style: str, chars: str, flavor: str | None, out: Path) -> None:
    weight, slant = STYLES[style]
    font = instancer.instantiateVariableFont(var, {"wght": weight, "wdth": 100, "slnt": slant})
    options = subset.Options()
    options.layout_features = ["calt"]
    options.flavor = flavor
    sub = subset.Subsetter(options)
    sub.populate(unicodes=unicodes(chars))
    sub.subset(font)
    rename(font, sym, style)
    font.flavor = flavor
    font.recalcTimestamp = False
    font.save(out)
    print(f"fonts: wrote {out.relative_to(ROOT)} ({out.stat().st_size} B)")


def main() -> None:
    with urllib.request.urlopen(URL, timeout=DOWNLOAD_TIMEOUT_SECONDS) as response:
        data = response.read()
    digest = hashlib.sha256(data).hexdigest()
    if digest != SHA256:
        raise SystemExit(f"fonts: {URL} has SHA-256 {digest}, not {SHA256}; check the release before changing SHA256")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        var = {sym: z.read(f"Variable Fonts/Monaspace {face}/Monaspace {face} Var.ttf") for sym, face in FACES.items()}
    for sym, style in WEB:
        out = ROOT / f"static/fonts/MM{sym}-{style}.woff2"
        make(TTFont(io.BytesIO(var[sym])), sym, style, WEB_CHARS[sym], "woff2", out)
    for sym, style in CARDS:
        make(TTFont(io.BytesIO(var[sym])), sym, style, CARD, None, ROOT / f"assets/fonts/MM{sym}-{style}.ttf")


if __name__ == "__main__":
    main()
