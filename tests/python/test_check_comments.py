from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/check-comments.py"
spec = importlib.util.spec_from_file_location("check_comments", SCRIPT)
if spec is None or spec.loader is None:
    raise RuntimeError(f"cannot load {SCRIPT}")
check_comments = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_comments)


class CheckComments(unittest.TestCase):
    def test_shellcheck_disable_requires_reason(self) -> None:
        bad = "#!/usr/bin/env bash\n# shellcheck disable=SC2086\necho $x\n"
        errors = check_comments.check_file("scripts/example.sh", bad)
        self.assertEqual(len(errors), 1)
        self.assertIn("shellcheck disable=SC2086 without a reason", errors[0])

        good_inline = "#!/usr/bin/env bash\n# shellcheck disable=SC2086 # word splitting intended\necho $x\n"
        self.assertEqual(check_comments.check_file("scripts/example.sh", good_inline), [])

        good_above = "#!/usr/bin/env bash\n# word splitting intended\n# shellcheck disable=SC2086\necho $x\n"
        self.assertEqual(check_comments.check_file("scripts/example.sh", good_above), [])

    def test_todo_requires_issue_link(self) -> None:
        for rel, bad, good in [
            (
                "scripts/example.sh",
                "#!/usr/bin/env bash\n# TODO: clean up\n",
                "#!/usr/bin/env bash\n# TODO: clean up https://github.com/org/repo/issues/1\n",
            ),
            (
                "assets/js/example.js",
                "// FIXME: handle edge case\n",
                "// FIXME: handle edge case (#42)\n",
            ),
            (
                "assets/css/example.css",
                "/* XXX remove fallback */\n",
                "/* XXX remove fallback https://example.com/issue/7 */\n",
            ),
            (
                "layouts/example.html",
                "{{- /* TODO: simplify */ -}}\n",
                "{{- /* TODO: simplify https://github.com/org/repo/issues/9 */ -}}\n",
            ),
            (
                "hugo.toml",
                "# HACK: temporary\n",
                "# HACK: temporary #12\n",
            ),
        ]:
            errors = check_comments.check_file(rel, bad)
            self.assertEqual(len(errors), 1, rel)
            self.assertIn("without an issue link", errors[0])
            self.assertEqual(check_comments.check_file(rel, good), [], rel)

    def test_unscoped_suppressions_in_js_and_css(self) -> None:
        self.assertEqual(
            len(check_comments.check_file("assets/js/example.js", "// biome-ignore lint: blanket\nconst x = 1;\n")),
            1,
        )
        self.assertEqual(
            len(
                check_comments.check_file(
                    "assets/js/example.js",
                    "// biome-ignore lint/suspicious: group\nconst x = 1;\n",
                )
            ),
            1,
        )
        self.assertEqual(
            check_comments.check_file(
                "assets/js/example.js",
                "// biome-ignore lint/suspicious/noDoubleEquals: external contract\nconst x = 1;\n",
            ),
            [],
        )
        self.assertEqual(
            len(check_comments.check_file("assets/js/example.js", "// eslint-disable-next-line\nconst x = 1;\n")),
            1,
        )
        self.assertEqual(
            len(check_comments.check_file("assets/js/example.js", "// @ts-expect-error\nconst x = 1;\n")),
            1,
        )
        self.assertEqual(
            len(check_comments.check_file("assets/css/example.css", "/* biome-ignore lint: blanket */\n")),
            1,
        )

    def test_commented_out_code_rejected_across_languages(self) -> None:
        cases = [
            ("layouts/example.html", '<!-- <div class="old"></div> -->\n'),
            ("layouts/example.html", '{{- /* {{ partial "old.html" . }} */ -}}\n'),
            ("assets/css/example.css", "/* color: red; */\n"),
            ("assets/css/example.css", "/* .old { display: none; } */\n"),
            ("assets/js/example.js", "// const old = 1;\n"),
            ("assets/js/example.js", "// console.log(x);\n"),
            ("scripts/example.sh", "#!/usr/bin/env bash\n# export OLD=1\n"),
            ("scripts/example.sh", "#!/usr/bin/env bash\n# echo debug\n"),
        ]
        for rel, content in cases:
            errors = check_comments.check_file(rel, content)
            self.assertEqual(len(errors), 1, f"{rel}: {content!r}")
            self.assertIn("commented-out code", errors[0])

    def test_valid_comments_and_strings_are_not_flagged(self) -> None:
        self.assertEqual(check_comments.check_file("layouts/example.html", "{{- /**/ -}}\n"), [])
        self.assertEqual(
            check_comments.check_file(
                "assets/js/example.js",
                'const url = "https://example.com";\n/** @param {string} x */\n// WebKit rejects response.json(): https://example.com\n',
            ),
            [],
        )
        self.assertEqual(
            check_comments.check_file(
                "assets/css/example.css",
                "/* Firefox truncates flex containers: https://bugzilla.mozilla.org/show_bug.cgi?id=939897 */\n",
            ),
            [],
        )


if __name__ == "__main__":
    unittest.main()
