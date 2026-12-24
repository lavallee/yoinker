#!/usr/bin/env python3
"""Tests for the credit scan. Standard library only; no network."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

HELPER = Path(__file__).resolve().parent.parent / "skills" / "yoinker" / "scripts" / "credits.py"
spec = importlib.util.spec_from_file_location("credits_scan", HELPER)
credits_scan = importlib.util.module_from_spec(spec)
spec.loader.exec_module(credits_scan)


class CreditsTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def write(self, name: str, text: str) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def scan(self, *flags: str) -> tuple[int, list[str]]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = credits_scan.main([str(self.root), "--json", *flags])
        return code, [item["source"] for item in json.loads(out.getvalue())["candidates"]]

    def test_a_debt_stated_only_in_code_is_listed(self) -> None:
        self.write("src/rank.py", "# Ranking adapted from Exampler's repo map.\n")
        self.assertEqual(self.scan(), (0, ["Exampler"]))
        self.assertEqual(self.scan("--strict")[0], 1)

    def test_a_credit_where_readers_look_settles_it(self) -> None:
        self.write("src/rank.py", "# Ranking adapted from Exampler's repo map.\n")
        for name in ("README.md", "CREDITS.md", "INFLUENCES.md", "NOTICE", "docs/ACKNOWLEDGMENTS.md"):
            with self.subTest(name):
                self.write(name, "Ranking follows Exampler.\n")
                self.assertEqual(self.scan("--strict"), (0, []))
                (self.root / name).unlink()

    def test_a_link_names_its_repository_and_either_part_credits_it(self) -> None:
        line = "- Both follow [the tool](https://github.com/example-org/wide-tool) by its author.\n"
        self.write("CHANGELOG.md", line)
        self.assertEqual(self.scan()[1], ["wide-tool"])
        self.write("README.md", "Thanks to Wide Tool.\n")
        self.assertEqual(self.scan()[1], [])

    def test_a_name_on_the_next_line_is_read(self) -> None:
        self.write("a.py", "# The cache here was inspired by\n# Exampler, which showed it.\n")
        self.assertEqual(self.scan()[1], ["Exampler"])

    def test_part_of_a_longer_word_is_not_a_credit(self) -> None:
        self.write("a.py", "# inspired by Ramp\n")
        self.write("README.md", "Rampant growth.\n")
        self.assertEqual(self.scan()[1], ["Ramp"])

    def test_ordinary_prose_is_not_a_source(self) -> None:
        self.write("a.md", "Values are derived from the index. Text borrowed from in-process state.\n")
        self.write("b.md", "This project's format follows [Keep a Changelog](https://keepachangelog.com).\n")
        self.assertEqual(self.scan()[1], [])

    def test_ignore_removes_a_name(self) -> None:
        self.write("a.py", "# inspired by Exampler\n")
        self.assertEqual(self.scan("--strict", "--ignore", "exampler"), (0, []))

    def test_vendored_and_licence_files_are_left_alone(self) -> None:
        self.write("node_modules/x/a.js", "// adapted from Exampler\n")
        self.write("LICENSE", "adapted from Exampler\n")
        self.assertEqual(self.scan()[1], [])


if __name__ == "__main__":
    unittest.main()
