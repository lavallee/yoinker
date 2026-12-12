#!/usr/bin/env python3
"""Tests for the record helper. Standard library only; no network."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

HELPER = Path(__file__).resolve().parent.parent / "skills" / "yoinker" / "scripts" / "record.py"
spec = importlib.util.spec_from_file_location("record", HELPER)
record = importlib.util.module_from_spec(spec)
spec.loader.exec_module(record)

REPO = "https://github.com/example-org/example-tool"


def run(*argv: str) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        code = record.main(list(argv))
    return code, out.getvalue().strip()


class RecordTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name).resolve()
        self.project = base / "project"
        (self.project / ".git").mkdir(parents=True)
        (self.project / "src").mkdir()
        self.loose = base / "loose"
        self.loose.mkdir()
        self.store = base / "data" / "yoinker"
        saved = {key: os.environ.get(key) for key in ("XDG_DATA_HOME", "YOINKER_HOME")}
        self.addCleanup(lambda: [self._restore(key, value) for key, value in saved.items()])
        os.environ["XDG_DATA_HOME"] = str(base / "data")
        os.environ.pop("YOINKER_HOME", None)

    @staticmethod
    def _restore(key: str, value: str | None) -> None:
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value

    def test_records_go_in_the_project_from_any_subdirectory(self) -> None:
        code, out = run("where", "--project", str(self.project / "src"))
        self.assertEqual(code, 0)
        self.assertEqual(Path(out), self.project / "docs" / "yoinker")

    def test_without_a_project_records_go_in_the_per_user_store(self) -> None:
        if record.project_root(self.loose) is not None:
            self.skipTest("temporary directory sits inside a git work tree")
        _, out = run("where", "--project", str(self.loose))
        self.assertEqual(Path(out), self.store / "records")

    def test_yoinker_home_overrides_the_xdg_location(self) -> None:
        os.environ["YOINKER_HOME"] = str(self.loose / "elsewhere")
        _, out = run("where", "--project", str(self.project), "--shared")
        self.assertEqual(Path(out), self.loose / "elsewhere" / "records")

    def test_new_writes_one_stable_record_and_refuses_a_duplicate(self) -> None:
        code, out = run("new", REPO + "/tree/main/docs", "--no-pin", "--project", str(self.project))
        self.assertEqual(code, 0)
        path = Path(out)
        self.assertEqual(path.name, "github-example-org-example-tool.md")
        text = path.read_text(encoding="utf-8")
        self.assertIn("- Source: " + REPO, text)
        self.assertIn("not pinned", text)
        self.assertIn("## Transfer decisions", text)
        self.assertIn("## Outcome log", text)
        code, again = run("new", REPO, "--no-pin", "--project", str(self.project))
        self.assertEqual(code, 2)
        self.assertEqual(Path(again), path)

    def test_a_record_is_found_from_another_project_through_the_index(self) -> None:
        _, out = run("new", REPO, "--no-pin", "--project", str(self.project))
        other = Path(self.tmp.name).resolve() / "other"
        (other / ".git").mkdir(parents=True)
        code, found = run("find", "example-tool", "--project", str(other))
        self.assertEqual(code, 0)
        self.assertIn(out, found)
        self.assertIn("indexed from another project", found)
        code, _ = run("find", "something-never-assessed", "--project", str(other))
        self.assertEqual(code, 1)

    def test_a_question_becomes_a_shared_record_without_a_revision_line(self) -> None:
        _, out = run("new", "How do these approaches differ?", "--shared")
        path = Path(out)
        self.assertEqual(path.parent, self.store / "records")
        self.assertTrue(path.name.startswith("question-how-do-these"))
        text = path.read_text(encoding="utf-8")
        self.assertIn("- Question: How do these approaches differ?", text)
        self.assertNotIn("Pinned revision", text)

    def test_new_records_carry_valid_front_matter(self) -> None:
        _, out = run("new", REPO, "--no-pin", "--project", str(self.project))
        text = Path(out).read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\nschema: \"yoinker.assessment/v1\""))
        fields, body, errors = record.split_front_matter(text)
        self.assertEqual(errors, [])
        self.assertEqual(fields["disposition"], "open")
        self.assertEqual(fields["id"], "github-example-org-example-tool")
        self.assertIn("## Bottom line", body)
        code, _ = run("validate", out)
        self.assertEqual(code, 0)

    def test_legacy_records_fail_until_migrated(self) -> None:
        legacy = self.project / "docs" / "yoinker" / "github-example-org-example-tool.md"
        legacy.parent.mkdir(parents=True)
        legacy.write_text(
            "# Example tool\n\n- Source: " + REPO + "\n- Pinned revision: `"
            + "a" * 40 + "`\n- Record opened: 2026-11-01\n- Status: track\n\n"
            "## What would change the decision\n\nA release with evaluation results.\n",
            encoding="utf-8",
        )
        self.assertEqual(run("validate", str(legacy))[0], 1)
        self.assertEqual(run("validate", "--allow-legacy", str(legacy))[0], 0)
        run("migrate", str(legacy.parent))
        self.assertFalse(legacy.read_text(encoding="utf-8").startswith("---"))
        run("migrate", "--write", str(legacy.parent))
        fields, body, _ = record.split_front_matter(legacy.read_text(encoding="utf-8"))
        self.assertEqual(fields["source"], REPO)
        self.assertEqual(fields["revision"], "a" * 40)
        self.assertEqual(fields["opened"], "2026-11-01")
        self.assertEqual(fields["disposition"], "track")
        self.assertEqual(fields["reopen_when"], "A release with evaluation results.")
        self.assertTrue(fields["migrated"])
        self.assertTrue(body.startswith("# Example tool"))
        self.assertEqual(run("validate", str(legacy))[0], 0)

    def test_link_lead_and_set_update_the_front_matter(self) -> None:
        _, out = run("new", REPO, "--no-pin", "--project", str(self.project))
        lead = "lead:" + "b" * 32
        run("link-lead", out, lead)
        run("link-lead", out, lead)
        run("set", out, "--disposition", "set-aside", "--reopen-when", "a second sighting",
            "--custody", "trawler:abc")
        fields, _, _ = record.split_front_matter(Path(out).read_text(encoding="utf-8"))
        self.assertEqual(fields["leads"], [lead])
        self.assertEqual(fields["disposition"], "set-aside")
        self.assertEqual(fields["custody"], ["trawler:abc"])
        with self.assertRaises(SystemExit):
            run("set", out, "--disposition", "maybe")

    def test_spindle_upstream_moves_write_reopen_markers(self) -> None:
        _, out = run("new", "https://github.com/Example-Org/Example-Tool", "--no-pin",
                     "--project", str(self.project))
        run("set", out, "--revision", "c" * 40, "--disposition", "track",
            "--reopen-when", "upstream changes")
        report = self.loose / "update.json"
        report.write_text(json.dumps({"applied": [], "reports": [
            {"slug": "example", "state": "behind", "pinned": "c" * 40, "head": "d" * 40,
             "track": "main", "added": ["new-skill"], "changed": ["review"], "removed": [],
             "new_risks": {}},
            {"slug": "other", "state": "current", "pinned": "e" * 40, "head": "e" * 40},
        ]}), encoding="utf-8")
        index = self.loose / "index.json"
        index.write_text(json.dumps({"sources": [
            {"slug": "example", "ref": "github:example-org/example-tool@" + "c" * 40},
            {"slug": "other", "ref": "github:someone/else@" + "e" * 40},
        ]}), encoding="utf-8")
        args = ("reopen", "--spindle-json", str(report), "--catalog-index", str(index),
                str(Path(out).parent))
        self.assertEqual(run(*args)[0], 0)
        run(*args)
        fields, _, _ = record.split_front_matter(Path(out).read_text(encoding="utf-8"))
        self.assertEqual(len(fields["reopen_markers"]), 1)
        marker = fields["reopen_markers"][0]
        self.assertEqual((marker["from"], marker["to"]), ("c" * 40, "d" * 40))
        self.assertEqual(marker["changed"], ["new-skill", "review"])
        self.assertEqual(run("validate", out)[0], 0)

    def test_lead_records_are_checked_against_the_schema(self) -> None:
        example = HELPER.parent.parent / "schemas" / "examples" / "lead.json"
        self.assertEqual(run("validate", str(example))[0], 0)
        lead = json.loads(example.read_text(encoding="utf-8"))
        lead["lead_id"] = "not-a-lead"
        del lead["reason"]
        problems = record.validate_lead(lead)
        self.assertTrue(any("lead_id" in p for p in problems))
        self.assertTrue(any("missing reason" in p for p in problems))
        bad = self.loose / "leads.jsonl"
        bad.write_text(json.dumps(lead) + "\n", encoding="utf-8")
        self.assertEqual(run("validate", str(bad))[0], 1)

    POTETO_TABLE = (
        "## Transfer decisions\n\n"
        "| Mechanism | Local task and owner | Adaptation | Cost / risk / reversibility | Verdict |\n"
        "|---|---|---|---|---|\n"
        "| Prose inventory audit | `spindle-forge` house rules + repo `AGENTS.md` (Alden) "
        "| Package as a checklist | Low cost | **borrow** |\n"
        "| Minimal-root ablation | `spindle eval` (`lavallee/spindle`, Spindle owner) "
        "| Extend the runner | Moderate; reversible | **borrow** |\n"
        "| Transcript read audit | `milton` (`lavallee/spindle`) | Parse transcripts "
        "| Low cost; we could try it later | **borrow** |\n"
        "| Blinded grading | judge layer, `lavallee/spindle` or `lavallee/somm` | Strip metadata "
        "| Low cost | **Borrow** — reject the rest |\n\n"
        "## Smallest useful test\n\nA pilot.\n"
    )

    def _record_with(self, table: str) -> Path:
        _, out = run("new", REPO, "--no-pin", "--project", str(self.project))
        path = Path(out)
        fields, body, _ = record.split_front_matter(path.read_text(encoding="utf-8"))
        start = body.index("## Transfer decisions")
        end = body.index("## Smallest useful test")
        body = body[:start] + table + body[end + len("## Smallest useful test\n"):]
        del fields["transfers"]
        path.write_text(record.dump_front_matter(fields) + body, encoding="utf-8")
        return path

    def test_new_records_start_with_an_empty_transfers_mirror(self) -> None:
        _, out = run("new", REPO, "--no-pin", "--project", str(self.project))
        fields, body, _ = record.split_front_matter(Path(out).read_text(encoding="utf-8"))
        self.assertEqual(fields["transfers"], [])
        self.assertEqual(record.parse_transfers(body), ([], None))

    def test_a_head_without_transfers_still_validates(self) -> None:
        path = self._record_with(self.POTETO_TABLE)
        self.assertNotIn("transfers", record.split_front_matter(path.read_text(encoding="utf-8"))[0])
        self.assertEqual(run("validate", str(path))[0], 0)

    def test_the_poteto_shaped_table_gives_four_borrow_transfers(self) -> None:
        projects = self.loose / "Projects"
        (projects / "spindle-forge" / ".git").mkdir(parents=True)
        (projects / "AGENTS.md").mkdir()  # a directory, but not a repository
        transfers, problem = record.parse_transfers(self.POTETO_TABLE, projects)
        self.assertIsNone(problem)
        self.assertEqual([t["verdict"] for t in transfers], ["borrow"] * 4)
        self.assertEqual([t["project"] for t in transfers], ["spindle-forge", "spindle", "spindle", None])
        self.assertEqual(transfers[0]["mechanism"], "Prose inventory audit")
        self.assertTrue(transfers[1]["owner_hint"].startswith("`spindle eval`"))
        without_checkouts, _ = record.parse_transfers(self.POTETO_TABLE, self.loose / "absent")
        self.assertEqual(without_checkouts[0]["project"], None)

    def test_the_verdict_and_reason_shape_parses(self) -> None:
        table = (
            "## Transfer decisions\n\n"
            "| Mechanism | Local task and owner | Verdict and reason |\n"
            "|---|---|---|\n"
            "| Retry budget | Fab (`lavallee/fab`) | Track: we would try it after the next release |\n"
            "| Hosted runner | none | **Set aside** until a second sighting; not a reject |\n"
            "| Pipe \\| escaped | Somm | try the narrow form |\n"
        )
        transfers, problem = record.parse_transfers(table)
        self.assertIsNone(problem)
        self.assertEqual([t["verdict"] for t in transfers], ["track", "set-aside", "try"])
        self.assertEqual(transfers[0]["project"], "fab")
        self.assertEqual(transfers[2]["mechanism"], "Pipe | escaped")

    def test_a_malformed_table_is_reported_not_guessed(self) -> None:
        header = "## Transfer decisions\n\n| Mechanism | Owner | Verdict |\n|---|---|---|\n"
        cases = {
            header + "| Thing | Fab | already have it |\n": "no recognised verdict",
            header + "| Thing | `curl | sh` | reject |\n": "has 4 cells",
            "## Transfer decisions\n\n| Mechanism | Owner | Notes |\n|---|---|---|\n| a | b | c |\n":
                "no Verdict column",
            "## Transfer decisions\n\nNone this time.\n": "no table",
            "## Bottom line\n\nNothing.\n": "no Transfer decisions section",
        }
        for body, expected in cases.items():
            transfers, problem = record.parse_transfers(body)
            self.assertIsNone(transfers, body)
            self.assertIn(expected, problem)
        path = self._record_with(header + "| Thing | Fab | already have it |\n\n")
        before = path.read_text(encoding="utf-8")
        code, out = run("transfers", "--write", str(path))
        self.assertEqual(code, 1)
        self.assertIn("no recognised verdict", json.loads(out)["error"])
        self.assertEqual(path.read_text(encoding="utf-8"), before)

    def test_transfers_write_is_idempotent_and_keeps_routed_markers(self) -> None:
        path = self._record_with(self.POTETO_TABLE)
        before = path.read_text(encoding="utf-8")
        code, out = run("transfers", "--projects-dir", "", str(path))
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(out)["changed"])
        self.assertEqual(path.read_text(encoding="utf-8"), before)  # dry run by default
        run("transfers", "--write", "--projects-dir", "", str(path))
        fields, body, _ = record.split_front_matter(path.read_text(encoding="utf-8"))
        self.assertEqual(body, record.split_front_matter(before)[1])
        self.assertEqual(len(fields["transfers"]), 4)
        marker = {"at": "2026-12-07T04:00:00Z", "to": "daymark:spindle", "ref": "msg-1"}
        fields["transfers"][1]["routed"] = [marker]
        fields["transfers"][2]["routed"] = [marker]
        path.write_text(record.dump_front_matter(fields) + body.replace(
            "Transcript read audit", "Transcript read and leak audit"), encoding="utf-8")
        run("transfers", "--write", "--projects-dir", "", str(path))
        once = path.read_text(encoding="utf-8")
        fields, _, _ = record.split_front_matter(once)
        self.assertEqual(fields["transfers"][1]["routed"], [marker])
        self.assertNotIn("routed", fields["transfers"][2])  # its mechanism changed
        self.assertEqual(fields["transfers"][2]["mechanism"], "Transcript read and leak audit")
        code, out = run("transfers", "--write", "--projects-dir", "", str(path))
        self.assertEqual(code, 0)
        self.assertFalse(json.loads(out)["changed"])
        self.assertEqual(path.read_text(encoding="utf-8"), once)
        self.assertEqual(run("validate", str(path))[0], 0)

    def test_only_plain_https_forge_repositories_are_pinned(self) -> None:
        for hostile in (
            "ext::sh -c id",
            "https://github.com/--upload-pack=touch/x",
            "ssh://github.com/a/b",
            "https://example.com/a/b",
            "file:///etc/passwd",
        ):
            self.assertIsNone(record.forge_repo(hostile), hostile)
            revision, note = record.pin_revision(hostile)
            self.assertIsNone(revision)
            self.assertIn("not pinned", note)
        self.assertEqual(
            record.forge_repo(REPO + ".git"), ("github.com", "example-org", "example-tool")
        )

    def test_version_flag_prints_repo_version(self) -> None:
        expected = (HELPER.parents[3] / "VERSION").read_text(encoding="utf-8").strip()
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as ctx:
                record.main(["--version"])
        self.assertEqual(ctx.exception.code, 0)
        self.assertIn(expected, out.getvalue())

    def test_transfers_help_avoids_internal_jargon(self) -> None:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as ctx:
                record.main(["transfers", "--help"])
        self.assertEqual(ctx.exception.code, 0)
        help_text = out.getvalue()
        self.assertNotIn("estate repositories", help_text)
        self.assertIn("local repositories", help_text)

    def test_timeline_emits_chronological_markdown_json_and_escaped_html(self) -> None:
        _, first = run(
            "new", "https://github.com/example-org/alpha-tool",
            "--title", "Alpha <script>alert(1)</script>",
            "--no-pin", "--project", str(self.project),
        )
        run(
            "set", first,
            "--disposition", "track",
            "--reopen-when", "v2 adds <eval> & benchmarks",
        )
        # Backdate first record so chronological ordering is deterministic.
        p1 = Path(first)
        f1, b1, _ = record.split_front_matter(p1.read_text(encoding="utf-8"))
        f1["opened"] = "2026-01-10"
        f1["updated"] = "2026-01-10"
        f1["transfers"] = [
            {"mechanism": "Rubric <check>", "verdict": "borrow", "project": "spindle", "owner_hint": "spindle"}
        ]
        record.write_record(p1, f1, b1)

        _, second = run(
            "new", "https://github.com/example-org/beta-tool",
            "--title", "Beta Tool",
            "--no-pin", "--project", str(self.project),
        )
        run(
            "set", second,
            "--disposition", "borrow",
            "--reopen-when", "upstream archives repo",
            "--supersedes", "github-example-org-alpha-tool",
            "--relates", "question-how-do-these-differ",
        )
        p2 = Path(second)
        f2, b2, _ = record.split_front_matter(p2.read_text(encoding="utf-8"))
        f2["opened"] = "2026-02-15"
        f2["updated"] = "2026-02-15"
        record.write_record(p2, f2, b2)

        self.assertEqual(run("validate", str(p1), str(p2))[0], 0)

        # JSON output
        code, json_out = run("timeline", "--format", "json", str(p1.parent))
        self.assertEqual(code, 0)
        payload = json.loads(json_out)
        self.assertEqual(payload["schema"], "yoinker.timeline/v1")
        self.assertEqual([r["id"] for r in payload["records"]], [
            "github-example-org-alpha-tool",
            "github-example-org-beta-tool",
        ])
        self.assertEqual(payload["counts"]["records"], 2)
        self.assertEqual(payload["counts"]["transfers"], 1)
        edge_kinds = {(e["from"], e["to"], e["kind"]) for e in payload["edges"]}
        self.assertIn(("github-example-org-beta-tool", "github-example-org-alpha-tool", "supersedes"), edge_kinds)
        self.assertIn(("github-example-org-beta-tool", "question-how-do-these-differ", "relates"), edge_kinds)
        self.assertIn(("github-example-org-alpha-tool", "spindle", "transfer"), edge_kinds)

        # Markdown output
        code, md_out = run("timeline", "--format", "markdown", str(p1.parent))
        self.assertEqual(code, 0)
        self.assertIn("## Chronological Timeline", md_out)
        self.assertIn("```mermaid", md_out)
        self.assertIn("-->|supersedes|", md_out)
        self.assertIn("-.->|relates|", md_out)

        # HTML output written to --out with full HTML escaping
        html_file = self.loose / "out" / "timeline.html"
        code, out_path = run(
            "timeline", "--format", "html", "--out", str(html_file),
            "--title", "Decisions <2026>", str(p1.parent),
        )
        self.assertEqual(code, 0)
        self.assertEqual(Path(out_path), html_file)
        rendered = html_file.read_text(encoding="utf-8")
        self.assertIn("<!doctype html>", rendered)
        self.assertNotIn("<script>alert(1)</script>", rendered)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", rendered)
        self.assertIn("Rubric &lt;check&gt;", rendered)
        self.assertIn("Decisions &lt;2026&gt;", rendered)
        self.assertIn("--&gt;|supersedes|", rendered)
        self.assertIn("-.-&gt;|relates|", rendered)

    def test_timeline_returns_nonzero_when_no_records_exist(self) -> None:
        empty_dir = self.loose / "empty"
        empty_dir.mkdir()
        code, _ = run("timeline", str(empty_dir))
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
