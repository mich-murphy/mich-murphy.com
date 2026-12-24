#!/usr/bin/env python3

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_PREFIXES = ("content/", "static/", "data/", "archetypes/", "tests/search-index/content/")
SKIP_FILES = {"LICENSE", "flake.lock", "tests/search-index/expected.json"}

SHELL_EXTS = {".sh"}
JS_EXTS = {".js", ".mjs", ".jsonc"}
CSS_EXTS = {".css"}
TEMPLATE_EXTS = {".html", ".xml", ".json"}
HASH_CONFIG_EXTS = {".toml", ".yaml", ".yml", ".nix"}
HASH_CONFIG_NAMES = {".editorconfig"}

TODO_MARKER = re.compile(r"\b(TODO|FIXME|XXX|HACK)\b")
ISSUE_LINK = re.compile(r"https?://\S+|#[0-9]+\b")

SHELLCHECK_DISABLE = re.compile(r"^\s*#\s*shellcheck\s+disable=([A-Z0-9,]+)(.*)$")
SHELLCHECK_INLINE_REASON = re.compile(r"#\s*\S+")

UNSCOPED_BIOME_IGNORE = re.compile(r"\bbiome-ignore(?:-(?:all|start|end))?\s+lint(?:/[A-Za-z0-9]+)?\s*:")
ESLINT_DISABLE = re.compile(r"\beslint-disable\b")
TS_EXPECT_ERROR = re.compile(r"@ts-expect-error\b(.*)$")

TEMPLATE_COMMENT = re.compile(r"\{\{-?\s*/\*([\s\S]*?)\*/\s*-?\}\}|<!--([\s\S]*?)-->")
TEMPLATE_CODE = re.compile(r"\{\{[\s\S]*?\}\}|</?[a-zA-Z][a-zA-Z0-9-]*[\s/>]")

CSS_CODE = re.compile(
    r"(?:^|[;\s{])(?:--)?[a-z][a-z0-9-]*\s*:\s*[^;\n{}]+;"
    r"|\{[^{}]*:[^{}]*\}"
    r"|@(?:media|layer|supports|font-face|keyframes|import|property)\b",
    re.MULTILINE,
)

JSDOC_TYPE_TAG = re.compile(r"@(?:typedef|param|returns?|type|template|property)\b")
JS_STATEMENT = re.compile(
    r"^\s*(?:"
    r"(?:export\s+)?(?:const|let|var)\s+[A-Za-z_$][\w$]*\s*="
    r"|(?:export\s+)?(?:async\s+)?function\b"
    r"|(?:export\s+)?class\s+[A-Za-z_$]"
    r"|import\s+(?:[\w*{].*\s+from\s+|[\"'])"
    r"|return(?:\s+\S|;)"
    r"|throw\s+new\s+"
    r"|(?:if|for|while|switch)\s*\([^)]*\)\s*(?:\{|$)"
    r"|try\s*\{|catch\s*(?:\([^)]*\))?\s*\{"
    r"|(?:[A-Za-z_$][\w$.]*\([^)]*\)|[A-Za-z_$][\w$.]*\s*=\s*[^=][^;]*);\s*$"
    r")"
)

SHELL_COMMAND = re.compile(
    r"^\s*(?:"
    r"(?:export|local|readonly|unset)\s+[A-Za-z_]"
    r"|set\s+-[a-zA-Z]+"
    r"|(?:if|elif)\s+\["
    r"|for\s+[A-Za-z_]\w*\s+in\b"
    r"|while\s+"
    r"|(?:else|fi|done|esac)\s*$"
    r"|(?:echo|printf|rm|cp|mv|mkdir|curl|hugo|sed|awk|grep|python3|git|biome|ruff|shellcheck|shfmt|node)\s+"
    r"|[A-Za-z_][A-Za-z0-9_]*=(?:\S+|\"[^\"]*\"|'[^']*')\s*$"
    r")"
)


def extract_c_style_comments(text: str, *, allow_line_comments: bool) -> list[tuple[int, str, bool]]:
    comments: list[tuple[int, str, bool]] = []
    i = 0
    n = len(text)
    line = 1
    quote: str | None = None
    while i < n:
        ch = text[i]
        if quote is not None:
            if ch == "\\" and i + 1 < n:
                if text[i + 1] == "\n":
                    line += 1
                i += 2
                continue
            if ch == quote:
                quote = None
            elif ch == "\n":
                line += 1
            i += 1
            continue
        if ch in ("'", '"', "`") and (allow_line_comments or ch != "`"):
            quote = ch
            i += 1
            continue
        if allow_line_comments and text.startswith("//", i):
            start_line = line
            end = text.find("\n", i)
            if end == -1:
                end = n
            comments.append((start_line, text[i + 2 : end], False))
            i = end
            continue
        if text.startswith("/*", i):
            start_line = line
            is_jsdoc = text.startswith("/**", i) and not text.startswith("/**/", i)
            end = text.find("*/", i + 2)
            if end == -1:
                end = n
            body = text[i + 2 : end]
            comments.append((start_line, body, is_jsdoc))
            line += body.count("\n")
            i = min(end + 2, n)
            continue
        if ch == "\n":
            line += 1
        i += 1
    return comments


def extract_hash_comments(text: str) -> list[tuple[int, str]]:
    comments: list[tuple[int, str]] = []
    for lineno, raw in enumerate(text.splitlines(), 1):
        if lineno == 1 and raw.startswith("#!"):
            continue
        quote: str | None = None
        i = 0
        while i < len(raw):
            ch = raw[i]
            if quote is not None:
                if ch == "\\" and quote == '"' and i + 1 < len(raw):
                    i += 2
                    continue
                if ch == quote:
                    quote = None
                i += 1
                continue
            if ch in ("'", '"'):
                quote = ch
                i += 1
                continue
            if ch == "#" and (i == 0 or raw[i - 1].isspace()):
                comments.append((lineno, raw[i + 1 :]))
                break
            i += 1
    return comments


def extract_template_comments(text: str) -> list[tuple[int, str]]:
    comments: list[tuple[int, str]] = []
    for match in TEMPLATE_COMMENT.finditer(text):
        body = match.group(1) if match.group(1) is not None else match.group(2)
        if not body.strip():
            continue
        lineno = text.count("\n", 0, match.start()) + 1
        comments.append((lineno, body))
    return comments


def check_todo(rel: str, lineno: int, body: str, errors: list[str]) -> None:
    match = TODO_MARKER.search(body)
    if match and not ISSUE_LINK.search(body):
        tag = match.group(1)
        errors.append(
            f"{rel}:{lineno}: {tag} without an issue link; "
            "add an issue URL (e.g. https://github.com/...) or resolve and delete the comment"
        )


def check_shell_file(rel: str, text: str, errors: list[str]) -> None:
    lines = text.splitlines()
    for lineno, raw in enumerate(lines, 1):
        match = SHELLCHECK_DISABLE.match(raw)
        if match:
            rest = match.group(2)
            has_inline = bool(SHELLCHECK_INLINE_REASON.search(rest))
            prev = lines[lineno - 2] if lineno >= 2 else ""
            has_above = (
                prev.lstrip().startswith("#")
                and not prev.startswith("#!")
                and not SHELLCHECK_DISABLE.match(prev)
                and bool(prev.lstrip()[1:].strip())
            )
            if not (has_inline or has_above):
                codes = match.group(1)
                errors.append(
                    f"{rel}:{lineno}: shellcheck disable={codes} without a reason; "
                    f"add '# <reason>' after the directive (e.g. '# shellcheck disable={codes} # <reason>') "
                    "or fix the shellcheck issue"
                )
            continue
    for lineno, body in extract_hash_comments(text):
        if body.lstrip().startswith("shellcheck "):
            continue
        check_todo(rel, lineno, body, errors)
        if SHELL_COMMAND.match(body):
            errors.append(f"{rel}:{lineno}: commented-out code; delete it (git history preserves old code)")


def check_js_file(rel: str, text: str, errors: list[str]) -> None:
    is_jsonc = rel.endswith(".jsonc")
    for lineno, body, is_jsdoc in extract_c_style_comments(text, allow_line_comments=True):
        check_todo(rel, lineno, body, errors)
        if UNSCOPED_BIOME_IGNORE.search(body):
            errors.append(
                f"{rel}:{lineno}: unscoped biome-ignore; "
                "specify a single rule 'biome-ignore lint/<group>/<rule>: <reason>' or fix the violation"
            )
        if ESLINT_DISABLE.search(body):
            errors.append(
                f"{rel}:{lineno}: unexpected eslint-disable in a Biome repo; remove it or fix the underlying issue"
            )
        ts_expect = TS_EXPECT_ERROR.search(body)
        if ts_expect and not ts_expect.group(1).strip(" :-"):
            errors.append(f"{rel}:{lineno}: @ts-expect-error without a reason; add an explanation or fix the error")
        if is_jsonc or (is_jsdoc and JSDOC_TYPE_TAG.search(body)):
            continue
        for offset, subline in enumerate(body.splitlines()):
            cleaned = subline.lstrip(" *\t")
            if JS_STATEMENT.match(cleaned):
                errors.append(
                    f"{rel}:{lineno + offset}: commented-out code; delete it (git history preserves old code)"
                )
                break


def check_css_file(rel: str, text: str, errors: list[str]) -> None:
    for lineno, body in extract_template_comments(text):
        check_todo(rel, lineno, body, errors)
        if TEMPLATE_CODE.search(body):
            errors.append(f"{rel}:{lineno}: commented-out code; delete it (git history preserves old code)")
    stripped = TEMPLATE_COMMENT.sub(lambda m: "\n" * m.group(0).count("\n"), text)
    for lineno, body, _ in extract_c_style_comments(stripped, allow_line_comments=False):
        check_todo(rel, lineno, body, errors)
        if UNSCOPED_BIOME_IGNORE.search(body):
            errors.append(
                f"{rel}:{lineno}: unscoped biome-ignore; "
                "specify a single rule 'biome-ignore lint/<group>/<rule>: <reason>' or fix the violation"
            )
        if CSS_CODE.search(body):
            errors.append(f"{rel}:{lineno}: commented-out code; delete it (git history preserves old code)")


def check_template_file(rel: str, text: str, errors: list[str]) -> None:
    for lineno, body in extract_template_comments(text):
        check_todo(rel, lineno, body, errors)
        if TEMPLATE_CODE.search(body):
            errors.append(f"{rel}:{lineno}: commented-out code; delete it (git history preserves old code)")


def check_hash_config_file(rel: str, text: str, errors: list[str]) -> None:
    for lineno, body in extract_hash_comments(text):
        check_todo(rel, lineno, body, errors)


def check_file(rel: str, text: str) -> list[str]:
    errors: list[str] = []
    path = Path(rel)
    suffix = path.suffix
    if suffix in SHELL_EXTS:
        check_shell_file(rel, text, errors)
    elif suffix in JS_EXTS:
        check_js_file(rel, text, errors)
    elif suffix in CSS_EXTS:
        check_css_file(rel, text, errors)
    elif suffix in TEMPLATE_EXTS:
        check_template_file(rel, text, errors)
    elif suffix in HASH_CONFIG_EXTS or path.name in HASH_CONFIG_NAMES:
        check_hash_config_file(rel, text, errors)
    return errors


def main() -> int:
    command = ["git", "ls-files"]
    tracked = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()  # noqa: S603
    errors: list[str] = []
    for rel in tracked:
        if rel in SKIP_FILES or rel.startswith(SKIP_PREFIXES) or rel.endswith(".md"):
            continue
        full = ROOT / rel
        if not full.is_file():
            continue
        path = Path(rel)
        if path.suffix not in (SHELL_EXTS | JS_EXTS | CSS_EXTS | TEMPLATE_EXTS | HASH_CONFIG_EXTS) and (
            path.name not in HASH_CONFIG_NAMES
        ):
            continue
        errors.extend(check_file(rel, full.read_text()))
    if errors:
        print("check-comments:", *errors, sep="\n  ", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
