#!/usr/bin/env python3
"""Tests for the comparison checker. Standard library only; no network."""

from __future__ import annotations

import copy
import importlib.util
import unittest
from pathlib import Path

HELPER = Path(__file__).resolve().parent.parent / "skills" / "yoinker" / "scripts" / "compare.py"
spec = importlib.util.spec_from_file_location("compare_efforts", HELPER)
compare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(compare)

DOC = {
    "ours": {"name": "us-tool", "revision": "a1"},
    "efforts": [{"name": "b", "revision": "b1"}, {"name": "c", "revision": "c1", "learned_from": ["b"]},
                {"name": "d", "revision": "d1"}],
    "questions": [
        {"question": "When is nothing found recorded?",
         "ours": {"does": "asks", "at": "SKILL.md:1", "force": "advised", "reason": "not-reached"},
         "theirs": [
             {"effort": "b", "does": "refuses", "at": "log.py:9", "force": "enforced", "relation": "same",
              "contact": "separate-sources", "contact_basis": "each credits someone else"},
             {"effort": "c", "does": "asks", "at": "SKILL.md:4", "force": "advised", "relation": "same",
              "contact": "none-found", "contact_basis": "no link either way"},
             {"effort": "d", "does": "never records it", "at": "docs/a.md", "force": "described", "relation": "opposed",
              "reason": "chosen"}],
         "words": "Same word, different thing: \"verified\".", "crux": "Count false absences each way.",
         "moves": [{"to": "us", "kind": "idea", "what": "Refuse it in code.", "cost": "small", "status": "new"},
                   {"to": "d", "kind": "fix", "what": "Record it.", "cost": "one field", "status": "new"}]}],
}


class CompareTest(unittest.TestCase):
    def broken(self, change) -> str:
        doc = copy.deepcopy(DOC)
        change(doc, doc["questions"][0])
        return " | ".join(compare.problems(doc))

    def test_a_good_comparison_passes(self) -> None:
        self.assertEqual(compare.problems(DOC), [])

    def test_what_it_refuses(self) -> None:
        for change, message in (
            (lambda d, q: q.pop("crux"), "needs a `crux`"),
            (lambda d, q: q["theirs"][0].pop("contact"), "contact None"),
            (lambda d, q: q["theirs"][0].pop("contact_basis"), "contact_basis"),
            (lambda d, q: q["theirs"][2].update(reason="they chose it"), "reason 'they chose it'"),
            (lambda d, q: q["ours"].pop("reason"), "ours: reason None"),
            (lambda d, q: q["ours"].update(force="strong"), "force 'strong'"),
            (lambda d, q: q["theirs"][0].pop("at"), "needs `at`"),
            (lambda d, q: q["theirs"][2].update(relation="only-theirs"), "yet we are not silent"),
            (lambda d, q: q["theirs"][2].update(relation="only-ours"), "yet they are not silent"),
            (lambda d, q: q["moves"][0].update(to="z"), "not in the comparison"),
            (lambda d, q: d["ours"].pop("revision"), "needs `revision`"),
        ):
            self.assertIn(message, self.broken(change))

    def test_learning_from_another_adds_no_voice(self) -> None:
        self.assertEqual(compare.voices(DOC, {"us-tool", "b", "d"}), 3)
        self.assertEqual(compare.voices(DOC, {"us-tool", "b", "c"}), 2)
        self.assertEqual(compare.voices(DOC, {"c"}), 1)

    def test_teaching_the_same_third_does_not_join_two(self) -> None:
        doc = copy.deepcopy(DOC)
        doc["efforts"][1]["learned_from"] = ["b", "d"]
        self.assertEqual(compare.voices(doc, {"b", "c", "d"}), 2)

    def test_efforts_that_learned_from_each_other_are_one(self) -> None:
        doc = copy.deepcopy(DOC)
        doc["efforts"][0]["learned_from"] = ["c"]
        self.assertEqual(compare.voices(doc, {"b", "c"}), 1)

    def test_tables(self) -> None:
        text = compare.table(DOC)
        self.assertIn("| b (same), c (same) | 2 | advised; enforced, advised |", text)
        self.assertIn("Count false absences each way.", text)
        self.assertLess(text.index("| us | idea |"), text.index("| d | fix |"))
        self.assertIn("## Words that mislead", text)


if __name__ == "__main__":
    unittest.main()
