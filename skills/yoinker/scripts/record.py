#!/usr/bin/env python3
"""Locate, find, and open Yoinker records. Standard library only.

A record is one Markdown file per assessed artifact or question. It lives in the
project the decision is about (``docs/yoinker/``), or in a per-user store when
there is no project to hold it. A per-user index points at every record this
script opens, so an earlier assessment can be found from any project.

This script never installs, clones, or executes an assessed artifact. Pinning
asks the remote for one ref and reads nothing else.
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

__version__ = "0.5.0"

PROJECT_RECORDS = Path("docs") / "yoinker"
TEMPLATE = Path(__file__).resolve().parent.parent / "templates" / "decision-brief.md"
FORGES = {"github.com", "gitlab.com", "codeberg.org", "bitbucket.org"}
SAFE_SEGMENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
SHA = re.compile(r"[0-9a-f]{40,64}")
SCHEMAS = Path(__file__).resolve().parent.parent / "schemas"
ASSESSMENT_SCHEMA_ID = "yoinker.assessment/v1"
LEAD_SCHEMA_ID = "yoinker.lead/v1"
FIELD_ORDER = (
    "schema", "id", "title", "source", "kind", "revision", "package_digest", "custody", "opened",
    "updated", "disposition", "reopen_when", "reopen_markers", "leads", "supersedes", "relates",
    "transfers", "migrated",
)
DISPOSITIONS = ("open", "borrow", "try", "track", "reject", "set-aside", "mixed", "unknown")


def shared_home() -> Path:
    """Per-user store: $YOINKER_HOME, else the XDG data directory."""
    if explicit := os.environ.get("YOINKER_HOME"):
        return Path(explicit).expanduser()
    base = os.environ.get("XDG_DATA_HOME") or "~/.local/share"
    return Path(base).expanduser() / "yoinker"


def project_root(start: Path) -> Path | None:
    """Nearest enclosing git work tree, without invoking git."""
    start = start.resolve()
    for candidate in (start, *start.parents):
        if (candidate / ".git").exists():
            return candidate
    return None


def resolve_dir(args: argparse.Namespace) -> tuple[Path, str, Path | None]:
    """Return (record directory, reason, project root or None)."""
    root = project_root(Path(args.project))
    if args.dir:
        return Path(args.dir).expanduser().resolve(), "named with --dir", root
    if args.shared:
        return shared_home() / "records", "per-user store requested with --shared", None
    if root is not None:
        return root / PROJECT_RECORDS, f"inside the project at {root}", root
    return shared_home() / "records", "no enclosing project, so the per-user store", None


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def forge_repo(source: str) -> tuple[str, str, str] | None:
    """(host, owner, repo) for an https URL on a known forge, else None."""
    parts = urlsplit(source)
    host = (parts.hostname or "").lower().removeprefix("www.")
    if parts.scheme != "https" or host not in FORGES:
        return None
    segments = [segment for segment in parts.path.split("/") if segment]
    if len(segments) < 2:
        return None
    owner, repo = segments[0], segments[1].removesuffix(".git")
    if not (SAFE_SEGMENT.fullmatch(owner) and SAFE_SEGMENT.fullmatch(repo)):
        return None
    return host, owner, repo


def record_id(source: str) -> str:
    """Stable id: the same source always maps to the same record file."""
    if repo := forge_repo(source):
        host, owner, name = repo
        return slugify(f"{host.split('.')[0]}-{owner}-{name}")
    parts = urlsplit(source)
    if parts.scheme in {"http", "https"} and parts.hostname:
        host = parts.hostname.lower().removeprefix("www.")
        return slugify(f"web-{host}-{parts.path}")[:96].rstrip("-") or "web"
    return f"question-{slugify(source)[:80].rstrip('-') or 'untitled'}"


def pin_revision(source: str, timeout: float = 20) -> tuple[str | None, str]:
    """Ask the forge for the default-branch commit. Returns (sha, note)."""
    repo = forge_repo(source)
    if repo is None:
        return None, "not pinned: not a repository on a known forge; record a version or access date"
    host, owner, name = repo
    url = f"https://{host}/{owner}/{name}"
    command = [
        "git",
        "-c", "protocol.allow=never",
        "-c", "protocol.https.allow=always",
        "ls-remote", "--", url, "HEAD",
    ]
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    try:
        result = subprocess.run(
            command, capture_output=True, text=True, timeout=timeout, env=env, check=False
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        return None, f"not pinned: could not reach {url} ({type(error).__name__})"
    first = result.stdout.split()
    if result.returncode != 0 or not first or not SHA.fullmatch(first[0]):
        return None, f"not pinned: {url} did not return a default-branch commit"
    return first[0], "default-branch commit when the record was opened"


def template_body() -> str:
    """The decision brief without its own title line."""
    lines = TEMPLATE.read_text(encoding="utf-8").splitlines()
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    return "\n".join(lines).strip() + "\n"


def render(title: str, source: str, revision: str | None, pin_note: str, today: str) -> str:
    is_question = record_id(source).startswith("question-")
    fields = {
        "schema": ASSESSMENT_SCHEMA_ID,
        "id": record_id(source),
        "title": title,
        "source": source,
        "kind": "question" if is_question else "artifact",
        "revision": revision,
        "package_digest": None,
        "custody": [],
        "opened": today,
        "updated": today,
        "disposition": "open",
        "reopen_when": None,
        "reopen_markers": [],
        "leads": [],
        "transfers": [],
    }
    head = [f"# {title}", ""]
    head.append(f"- {'Question' if is_question else 'Source'}: {source}")
    if not is_question:
        pinned = f"`{revision}` ({pin_note})" if revision else pin_note
        head.append(f"- Pinned revision: {pinned}")
    head += [f"- Record opened: {today}", "- Status: open", ""]
    return dump_front_matter(fields) + "\n".join(head) + "\n" + template_body()


# ------------------------------------------------------------ machine-readable records
#
# A record's head is front matter between "---" lines: one "key: value" per line, each
# value written as JSON. That is valid YAML for readers that want YAML, and it needs
# nothing beyond the standard library to read back here.


def load_schema(name: str) -> dict:
    return json.loads((SCHEMAS / name).read_text(encoding="utf-8"))


_TYPES = {
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "string": lambda v: isinstance(v, str),
    "boolean": lambda v: isinstance(v, bool),
    "null": lambda v: v is None,
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
}


def check(value: object, schema: dict, where: str = "$") -> list[str]:
    """Validate against the JSON Schema subset the Yoinker schemas use.

    Supported keywords: type, const, enum, required, properties,
    additionalProperties (false), items, pattern, minLength, maxLength.
    """
    errors: list[str] = []
    if "type" in schema:
        allowed = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_TYPES[name](value) for name in allowed):
            return [f"{where}: expected {' or '.join(allowed)}"]
    if "const" in schema and value != schema["const"]:
        errors.append(f"{where}: must be {schema['const']!r}")
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{where}: must be one of {', '.join(map(str, schema['enum']))}")
    if isinstance(value, str):
        if len(value) < schema.get("minLength", 0):
            errors.append(f"{where}: too short")
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            errors.append(f"{where}: longer than {schema['maxLength']}")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append(f"{where}: does not match {schema['pattern']}")
    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{where}: missing {key}")
        properties = schema.get("properties", {})
        for key, item in value.items():
            if key in properties:
                errors += check(item, properties[key], f"{where}.{key}")
            elif schema.get("additionalProperties") is False:
                errors.append(f"{where}: unexpected field {key}")
    if isinstance(value, list) and "items" in schema:
        for index, item in enumerate(value):
            errors += check(item, schema["items"], f"{where}[{index}]")
    return errors


def split_front_matter(text: str) -> tuple[dict | None, str, list[str]]:
    """(fields or None, body, parse errors)."""
    if not text.startswith("---\n"):
        return None, text, []
    end = text.find("\n---\n", 3)
    if end == -1:
        return None, text, ["front matter is not closed"]
    fields: dict = {}
    errors = []
    for number, line in enumerate(text[4:end].splitlines(), start=2):
        if not line.strip():
            continue
        key, sep, raw = line.partition(":")
        if not sep or not re.fullmatch(r"[a-z_]+", key):
            errors.append(f"line {number}: expected 'key: <json>'")
            continue
        try:
            fields[key] = json.loads(raw.strip())
        except json.JSONDecodeError:
            errors.append(f"line {number}: value for {key} is not JSON")
    return fields, text[end + 5:], errors


def dump_front_matter(fields: dict) -> str:
    keys = [k for k in FIELD_ORDER if k in fields] + sorted(set(fields) - set(FIELD_ORDER))
    lines = [f"{key}: {json.dumps(fields[key], ensure_ascii=False)}" for key in keys]
    return "---\n" + "\n".join(lines) + "\n---\n"


def validate_record_text(text: str, *, allow_legacy: bool = False) -> list[str]:
    fields, _, errors = split_front_matter(text)
    if fields is None:
        return errors or ([] if allow_legacy else ["no front matter; run `record.py migrate`"])
    if errors:
        return errors
    return check(fields, load_schema("assessment-record.v1.schema.json"))


def validate_lead(lead: object) -> list[str]:
    return check(lead, load_schema("lead-record.v1.schema.json"))


def read_record(path: Path) -> tuple[dict, str]:
    fields, body, errors = split_front_matter(path.read_text(encoding="utf-8"))
    if fields is None or errors:
        raise ValueError(f"{path}: {'; '.join(errors) or 'no front matter'}")
    return fields, body


def write_record(path: Path, fields: dict, body: str) -> None:
    problems = check(fields, load_schema("assessment-record.v1.schema.json"))
    if problems:
        raise ValueError(f"{path}: {'; '.join(problems)}")
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(dump_front_matter(fields) + body, encoding="utf-8")
    os.replace(temporary, path)


_URL = re.compile(r"https?://[^\s)\]>`\"'<]+")
_DATE = re.compile(r"\b(20\d\d-\d\d-\d\d)\b")
_VERDICT = re.compile(r"\b(borrow|try|track|reject|set[ -]aside)\b", re.I)


def derive_fields(path: Path, text: str) -> dict:
    """Best-effort front matter for a record written before version 1."""
    lines = text.splitlines()
    title = next((l[2:].strip() for l in lines if l.startswith("# ")), path.stem)
    head = "\n".join(lines[:40])
    source = None
    for line in lines[:40]:
        lowered = line.lower()
        if any(tag in lowered for tag in ("source", "question:", "original", "pinned skill")):
            if "question:" in lowered and "http" not in lowered:
                source = line.split(":", 1)[1].strip()
                break
            if found := _URL.search(line):
                source = found.group(0).rstrip(".,;")
                break
    if source is None and (found := _URL.search(head)):
        source = found.group(0).rstrip(".,;")
    if source is None:
        source = title
    source = canonical_source(source)
    kind = "question" if not source.startswith(("http://", "https://")) else "artifact"
    revision = next(iter(SHA.findall(head)), None) if kind == "artifact" else None
    digest = re.search(r"sha256:[0-9a-f]{64}", head)
    opened = None
    for line in lines[:40]:
        if re.search(r"opened|assessed|submitted|date", line, re.I) and (d := _DATE.search(line)):
            opened = d.group(1)
            break
    if opened is None:
        match = _DATE.search(head)
        opened = match.group(1) if match else dt.date.fromtimestamp(path.stat().st_mtime).isoformat()
    status_line = next(
        (l for l in lines[:40] if re.search(r"\b(status|disposition|decision)\b", l, re.I)), ""
    )
    verdicts = {v.lower().replace(" ", "-") for v in _VERDICT.findall(status_line)}
    if not verdicts:
        verdicts = table_verdicts(lines) or lead_verdict(lines)
    if len(verdicts) == 1:
        disposition = verdicts.pop()
    elif len(verdicts) > 1:
        disposition = "mixed"
    elif re.search(r"\bopen\b", status_line, re.I):
        disposition = "open"
    else:
        disposition = "unknown"
    reopen_when = None
    for index, line in enumerate(lines):
        if re.match(r"#+\s+(what would change the decision|reopen)", line, re.I):
            paragraph = []
            for follow in lines[index + 1:]:
                if follow.startswith("#"):
                    break
                if follow.strip():
                    paragraph.append(follow.strip().lstrip("-* ").strip())
                elif paragraph:
                    break
            if paragraph:
                reopen_when = " ".join(paragraph)[:1000]
            break
    return {
        "schema": ASSESSMENT_SCHEMA_ID,
        "id": slugify(path.stem)[:160] or "record",
        "title": title[:300],
        "source": source[:2048],
        "kind": kind,
        "revision": revision,
        "package_digest": digest.group(0) if digest else None,
        "custody": [],
        "opened": opened,
        "updated": dt.date.today().isoformat(),
        "disposition": disposition,
        "reopen_when": reopen_when,
        "reopen_markers": [],
        "leads": [],
        "migrated": True,
    }


def table_verdicts(lines: list[str]) -> set[str]:
    """Verdicts from the last column of a Markdown table headed '... | Verdict |'."""
    found: set[str] = set()
    in_table = False
    for line in lines:
        cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.startswith("|") else []
        if cells and cells[-1].lower() == "verdict":
            in_table = True
            continue
        if not cells:
            in_table = False
            continue
        if in_table and not set(cells[-1]) <= set("-: "):
            found |= {v.lower().replace(" ", "-") for v in _VERDICT.findall(cells[-1])[:1]}
    return found


def lead_verdict(lines: list[str]) -> set[str]:
    """A verdict that opens the first paragraph under Decision or Bottom line."""
    for index, line in enumerate(lines):
        if re.match(r"##\s+(decision|bottom line|verdict)\b", line, re.I):
            for follow in lines[index + 1:]:
                if follow.strip():
                    match = re.match(r"[*_`]*(borrow|try|track|reject|set[ -]aside)\b", follow.strip(), re.I)
                    return {match.group(1).lower().replace(" ", "-")} if match else set()
    return set()


def record_files(paths: list[str]) -> list[Path]:
    found = []
    for name in paths:
        path = Path(name).expanduser()
        if path.is_dir():
            found += sorted(p for p in path.glob("*.md") if p.is_file())
        elif path.is_file():
            found.append(path)
        else:
            print(f"not found: {path}", file=sys.stderr)
    return found


def cmd_validate(args: argparse.Namespace) -> int:
    failures = 0
    checked = 0
    for name in args.paths:
        path = Path(name).expanduser()
        if args.lead or path.suffix in {".json", ".jsonl"}:
            text = path.read_text(encoding="utf-8")
            items = (
                [json.loads(l) for l in text.splitlines() if l.strip()]
                if path.suffix == ".jsonl" else [json.loads(text)]
            )
            for number, item in enumerate(items, start=1):
                checked += 1
                for problem in validate_lead(item):
                    failures += 1
                    print(f"{path}:{number}: {problem}")
            continue
        for record in record_files([name]):
            checked += 1
            for problem in validate_record_text(
                record.read_text(encoding="utf-8"), allow_legacy=args.allow_legacy
            ):
                failures += 1
                print(f"{record}: {problem}")
    print(f"checked {checked}, problems {failures}", file=sys.stderr)
    return 1 if failures or not checked else 0


def cmd_migrate(args: argparse.Namespace) -> int:
    changed = 0
    for path in record_files(args.paths):
        text = path.read_text(encoding="utf-8")
        fields, _, errors = split_front_matter(text)
        if fields is not None and not errors:
            continue
        derived = derive_fields(path, text)
        problems = check(derived, load_schema("assessment-record.v1.schema.json"))
        if problems:
            print(f"{path}: cannot migrate: {'; '.join(problems)}", file=sys.stderr)
            continue
        changed += 1
        print(f"{path}\t{derived['disposition']}\t{derived['source']}")
        if args.write:
            write_record(path, derived, text)
    if not args.write and changed:
        print(f"{changed} record(s) would change; rerun with --write", file=sys.stderr)
    return 0


def cmd_link_lead(args: argparse.Namespace) -> int:
    path = Path(args.record).expanduser()
    fields, body = read_record(path)
    leads = list(fields.get("leads", []))
    added = [lead for lead in args.lead_ids if lead not in leads]
    if added:
        fields["leads"] = leads + added
        fields["updated"] = dt.date.today().isoformat()
        write_record(path, fields, body)
    print(json.dumps({"record": str(path), "added": added}))
    return 0


def cmd_set(args: argparse.Namespace) -> int:
    path = Path(args.record).expanduser()
    fields, body = read_record(path)
    for key in ("disposition", "reopen_when", "package_digest", "revision", "title"):
        value = getattr(args, key)
        if value is not None:
            fields[key] = None if value == "" else value
    if args.custody:
        fields["custody"] = list(dict.fromkeys([*fields.get("custody", []), *args.custody]))
    if getattr(args, "supersedes", None):
        fields["supersedes"] = list(dict.fromkeys([*fields.get("supersedes", []), *args.supersedes]))
    if getattr(args, "relates", None):
        fields["relates"] = list(dict.fromkeys([*fields.get("relates", []), *args.relates]))
    if args.clear_reopen_markers:
        fields["reopen_markers"] = []
    fields["updated"] = dt.date.today().isoformat()
    write_record(path, fields, body)
    print(path)
    return 0


def spindle_changes(report_json: dict) -> list[dict]:
    """Upstream moves from `spindle catalog update --json`, as (repo, from, to, changed)."""
    moves = []
    for report in report_json.get("reports", []):
        if report.get("state") != "behind" or not report.get("head"):
            continue
        moves.append({
            "slug": report.get("slug"),
            "source": report.get("ref"),
            "from": report.get("pinned"),
            "to": report["head"],
            "changed": sorted({*report.get("added", []), *report.get("changed", []),
                               *report.get("removed", [])}),
        })
    return moves


def canonical_source(url: str) -> str:
    """Map a raw file URL on GitHub to its repository; leave anything else alone."""
    match = re.match(r"https://raw\.githubusercontent\.com/([^/]+)/([^/]+)/", url)
    return f"https://github.com/{match.group(1)}/{match.group(2)}" if match else url


def repo_key(locator: str | None) -> tuple[str, str] | None:
    """(owner, repo) lowercased for github:owner/repo@rev or a GitHub URL."""
    if not locator:
        return None
    if locator.startswith("github:"):
        owner_repo = locator[len("github:"):].split("@", 1)[0]
        parts = owner_repo.split("/")
        return (parts[0].lower(), parts[1].lower()) if len(parts) >= 2 else None
    repo = forge_repo(canonical_source(locator))
    if repo and repo[0] == "github.com":
        return repo[1].lower(), repo[2].lower()
    return None


def cmd_reopen(args: argparse.Namespace) -> int:
    report = json.loads(Path(args.spindle_json).expanduser().read_text(encoding="utf-8"))
    sources = {}
    if args.catalog_index:
        index = json.loads(Path(args.catalog_index).expanduser().read_text(encoding="utf-8"))
        sources = {s["slug"]: s.get("ref") for s in index.get("sources", []) if s.get("slug")}
    moves = spindle_changes(report)
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()
    marked = []
    for path in record_files(args.records):
        try:
            fields, body = read_record(path)
        except ValueError:
            continue
        key = repo_key(fields.get("source"))
        if key is None:
            continue
        for move in moves:
            if repo_key(move["source"] or sources.get(move["slug"])) != key:
                continue
            if fields.get("revision") == move["to"]:
                continue
            markers = list(fields.get("reopen_markers", []))
            if any(m.get("to") == move["to"] for m in markers):
                continue
            markers.append({
                "at": now, "by": f"spindle catalog update ({move['slug']})",
                "from": fields.get("revision") or move["from"], "to": move["to"],
                "changed": move["changed"][:200],
                "note": "upstream moved past the assessed revision; reassess and clear",
            })
            fields["reopen_markers"] = markers
            fields["updated"] = dt.date.today().isoformat()
            marked.append({"record": str(path), "slug": move["slug"], "to": move["to"]})
            if not args.dry_run:
                write_record(path, fields, body)
    print(json.dumps({"moves": len(moves), "marked": marked}, indent=2))
    return 0


# ------------------------------------------------------------ transfer decisions
#
# The head's `transfers` mirrors the body's "Transfer decisions" table so routers can read
# per-mechanism verdicts without parsing Markdown. The table stays the human record.

TRANSFER_VERDICTS = ("borrow", "try", "track", "reject", "set-aside")
_BOLD = re.compile(r"\*\*(.+?)\*\*|__(.+?)__")
_LAVALLEE_REPO = re.compile(r"\blavallee/([A-Za-z0-9][A-Za-z0-9._-]*)")
_BACKTICKED = re.compile(r"`([^`]+)`")


def table_cells(line: str) -> list[str]:
    """Cells of one Markdown table row, honouring escaped pipes."""
    inner = line.strip()
    inner = inner[1:] if inner.startswith("|") else inner
    inner = inner[:-1] if inner.endswith("|") and not inner.endswith("\\|") else inner
    return [cell.strip().replace("\\|", "|") for cell in re.split(r"(?<!\\)\|", inner)]


def cell_verdict(cell: str) -> str | None:
    """The first bold verdict in a cell, else its first recognised verdict word."""
    for match in _BOLD.finditer(cell):
        found = _VERDICT.search(match.group(1) or match.group(2))
        if found:
            return found.group(1).lower().replace(" ", "-")
    found = _VERDICT.search(cell)
    return found.group(1).lower().replace(" ", "-") if found else None


def plain(cell: str) -> str:
    return re.sub(r"\*\*|__", "", cell).strip()


def infer_project(owner: str | None, projects: Path | None) -> str | None:
    """An estate repository the owner cell names explicitly, or None.

    `lavallee/<repo>` wins. Otherwise a backticked name that is a git work tree directly
    under the projects directory, when that directory exists. More than one distinct
    candidate at the deciding level means none can be named.
    """
    if not owner:
        return None
    named = list(dict.fromkeys(m.removesuffix(".git") for m in _LAVALLEE_REPO.findall(owner)))
    if named:
        return named[0] if len(named) == 1 else None
    if projects is None or not projects.is_dir():
        return None
    local = []
    for text in _BACKTICKED.findall(owner):
        name = text.strip()
        if SAFE_SEGMENT.fullmatch(name) and (projects / name / ".git").exists():
            local.append(name)
    local = list(dict.fromkeys(local))
    return local[0] if len(local) == 1 else None


def parse_transfers(body: str, projects: Path | None = None) -> tuple[list[dict] | None, str | None]:
    """(transfers, None), or (None, reason) when there is no table or it cannot be read."""
    lines = body.splitlines()
    start = next(
        (i for i, l in enumerate(lines) if re.match(r"#+\s+Transfer decisions\b", l, re.I)), None
    )
    if start is None:
        return None, "no Transfer decisions section"
    table: list[str] = []
    for line in lines[start + 1:]:
        if line.startswith("#"):
            break
        if line.lstrip().startswith("|"):
            table.append(line)
        elif table:
            break
    if len(table) < 2:
        return None, "Transfer decisions has no table"
    header = [cell.lower() for cell in table_cells(table[0])]
    if not all(set(cell) <= set("-: ") and cell for cell in table_cells(table[1])):
        return None, "table header is not followed by a separator row"
    mechanism_col = next((i for i, h in enumerate(header) if "mechanism" in h), None)
    verdict_col = next((i for i, h in enumerate(header) if "verdict" in h), None)
    owner_col = next((i for i, h in enumerate(header) if "owner" in h), None)
    if mechanism_col is None or verdict_col is None:
        return None, f"no {'Mechanism' if mechanism_col is None else 'Verdict'} column in {table[0].strip()}"
    transfers = []
    for number, line in enumerate(table[2:], start=3):
        cells = table_cells(line)
        if not any(cells):
            continue
        if len(cells) != len(header):
            return None, f"table row {number} has {len(cells)} cells, header has {len(header)}"
        mechanism = plain(cells[mechanism_col])
        verdict = cell_verdict(cells[verdict_col])
        if not mechanism:
            return None, f"table row {number} has no mechanism"
        if verdict is None:
            return None, f"table row {number} has no recognised verdict: {cells[verdict_col][:80]!r}"
        owner = cells[owner_col] if owner_col is not None and cells[owner_col] else None
        transfers.append({
            "mechanism": mechanism,
            "verdict": verdict,
            "project": infer_project(owner, projects),
            "owner_hint": owner,
        })
    return transfers, None


def merge_transfers(old: list[dict], new: list[dict]) -> list[dict]:
    """New rows, keeping a router's `routed` markers where the mechanism is unchanged."""
    routed = {}
    for item in old:
        if item.get("routed"):
            routed.setdefault(item.get("mechanism"), item["routed"])
    merged = []
    for item in new:
        item = dict(item)
        if item["mechanism"] in routed:
            item["routed"] = routed[item["mechanism"]]
        merged.append(item)
    return merged


def cmd_transfers(args: argparse.Namespace) -> int:
    projects = Path(args.projects_dir).expanduser() if args.projects_dir else None
    tally = {"files": 0, "parsed": 0, "with_borrow_or_try": 0, "unparseable": 0,
             "transfers": 0, "with_project": 0, "written": 0}
    for path in record_files(args.paths):
        tally["files"] += 1
        text = path.read_text(encoding="utf-8")
        fields, body, errors = split_front_matter(text)
        transfers, problem = parse_transfers(body, projects)
        if problem is None and args.write and (fields is None or errors):
            problem = "no readable head; run `record.py migrate` first"
        if problem is None:
            item_schema = load_schema("assessment-record.v1.schema.json")["properties"]["transfers"]
            if issues := check(transfers, item_schema, "transfers"):
                problem = "; ".join(issues)
        if problem is not None:
            tally["unparseable"] += 1
            print(json.dumps({"record": str(path), "error": problem}, ensure_ascii=False))
            continue
        tally["parsed"] += 1
        tally["transfers"] += len(transfers)
        tally["with_project"] += sum(1 for t in transfers if t["project"])
        if any(t["verdict"] in ("borrow", "try") for t in transfers):
            tally["with_borrow_or_try"] += 1
        merged = merge_transfers((fields or {}).get("transfers") or [], transfers)
        changed = fields is None or fields.get("transfers") != merged
        if args.write and changed:
            write_record(path, {**fields, "transfers": merged}, body)
            tally["written"] += 1
        print(json.dumps({"record": str(path), "changed": changed, "transfers": merged},
                         ensure_ascii=False))
    print(json.dumps(tally), file=sys.stderr)
    return 1 if tally["unparseable"] or not tally["files"] else 0


# ------------------------------------------------------------ decision timeline & graph
#
# Static chronological timeline + Mermaid supersedes/relates graph over decision records.
# Standard library only; all dynamic HTML output is escaped with html.escape().

_BODY_REL_RE = re.compile(r"^\s*[-*]?\s*(supersedes|relates)\s*:\s*(.+)$", re.I)
_RECORD_ID_TOKEN = re.compile(r"[a-z0-9][a-z0-9-]{0,159}")


def _body_relations(body: str) -> tuple[list[str], list[str]]:
    """Extract optional 'Supersedes: id1, id2' / 'Relates: id1, id2' lines from Markdown body."""
    supersedes: list[str] = []
    relates: list[str] = []
    for line in body.splitlines():
        if line.startswith("## "):
            break
        match = _BODY_REL_RE.match(line)
        if not match:
            continue
        kind = match.group(1).lower()
        targets = _RECORD_ID_TOKEN.findall(match.group(2).lower())
        if kind == "supersedes":
            supersedes.extend(targets)
        else:
            relates.extend(targets)
    return list(dict.fromkeys(supersedes)), list(dict.fromkeys(relates))


def _mermaid_node_id(prefix: str, raw: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9_]", "_", raw)
    return f"{prefix}_{safe}" if safe else f"{prefix}_node"


def _mermaid_label(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", text).strip()
    return cleaned.replace('"', "'").replace("[", "(").replace("]", ")")


def collect_timeline_data(paths: list[Path], title: str = "Yoinker Decision Timeline") -> dict:
    """Read decision records and assemble chronological entries, edges, and Mermaid graph."""
    entries: list[dict] = []
    for path in paths:
        text = path.read_text(encoding="utf-8")
        fields, body, errors = split_front_matter(text)
        if fields is None or errors:
            fields = derive_fields(path, text)
        transfers = fields.get("transfers")
        if transfers is None:
            parsed, _ = parse_transfers(body)
            transfers = parsed or []
        body_sup, body_rel = _body_relations(body)
        supersedes = list(dict.fromkeys([*(fields.get("supersedes") or []), *body_sup]))
        relates = list(dict.fromkeys([*(fields.get("relates") or []), *body_rel]))
        entries.append({
            "id": fields.get("id") or slugify(path.stem),
            "title": fields.get("title") or path.stem,
            "source": fields.get("source") or "",
            "kind": fields.get("kind") or "artifact",
            "opened": fields.get("opened") or "",
            "updated": fields.get("updated") or fields.get("opened") or "",
            "disposition": fields.get("disposition") or "unknown",
            "reopen_when": fields.get("reopen_when"),
            "reopen_markers": len(fields.get("reopen_markers") or []),
            "supersedes": supersedes,
            "relates": relates,
            "transfers": transfers,
            "path": str(path),
        })
    entries.sort(key=lambda item: (item["opened"], item["updated"], item["id"]))

    known_ids = {item["id"] for item in entries}
    edges: list[dict] = []
    lines = ["flowchart LR"]
    for item in entries:
        nid = _mermaid_node_id("rec", item["id"])
        label = _mermaid_label(f"{item['title']} ({item['disposition']}, {item['opened'] or 'undated'})")
        lines.append(f'  {nid}["{label}"]')

    external_nodes: set[str] = set()
    project_nodes: set[str] = set()
    for item in entries:
        src_nid = _mermaid_node_id("rec", item["id"])
        for target in item["supersedes"]:
            tgt_nid = _mermaid_node_id("rec", target)
            if target not in known_ids and target not in external_nodes:
                external_nodes.add(target)
                lines.append(f'  {tgt_nid}["{_mermaid_label(target)}"]')
            edges.append({"from": item["id"], "to": target, "kind": "supersedes", "label": "supersedes"})
            lines.append(f"  {src_nid} -->|supersedes| {tgt_nid}")
        for target in item["relates"]:
            tgt_nid = _mermaid_node_id("rec", target)
            if target not in known_ids and target not in external_nodes:
                external_nodes.add(target)
                lines.append(f'  {tgt_nid}["{_mermaid_label(target)}"]')
            edges.append({"from": item["id"], "to": target, "kind": "relates", "label": "relates"})
            lines.append(f"  {src_nid} -.->|relates| {tgt_nid}")
        for transfer in item["transfers"]:
            proj = transfer.get("project")
            if not proj:
                continue
            proj_nid = _mermaid_node_id("proj", proj)
            if proj not in project_nodes:
                project_nodes.add(proj)
                lines.append(f'  {proj_nid}(["project: {_mermaid_label(proj)}"])')
            verdict = transfer.get("verdict") or "transfer"
            edges.append({"from": item["id"], "to": proj, "kind": "transfer", "label": verdict})
            lines.append(f"  {src_nid} -->|{_mermaid_label(verdict)}| {proj_nid}")

    by_disposition: dict[str, int] = {}
    transfer_count = 0
    for item in entries:
        disp = item["disposition"]
        by_disposition[disp] = by_disposition.get(disp, 0) + 1
        transfer_count += len(item["transfers"])

    return {
        "schema": "yoinker.timeline/v1",
        "title": title,
        "counts": {
            "records": len(entries),
            "transfers": transfer_count,
            "edges": len(edges),
            "by_disposition": dict(sorted(by_disposition.items())),
        },
        "records": entries,
        "edges": edges,
        "mermaid": "\n".join(lines),
    }


def _md_cell(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().replace("|", "\\|")


def render_timeline_markdown(data: dict) -> str:
    counts = data["counts"]
    disp_summary = ", ".join(f"{k}: {v}" for k, v in counts["by_disposition"].items()) or "none"
    out = [
        f"# {data['title']}",
        "",
        f"- Records: {counts['records']} ({disp_summary})",
        f"- Transfer decisions: {counts['transfers']}",
        f"- Graph edges: {counts['edges']}",
        "",
        "## Chronological Timeline",
        "",
        "| Opened | Record | Disposition | Transfers | Relations |",
        "|---|---|---|---|---|",
    ]
    for item in data["records"]:
        rels = []
        if item["supersedes"]:
            rels.append("supersedes: " + ", ".join(item["supersedes"]))
        if item["relates"]:
            rels.append("relates: " + ", ".join(item["relates"]))
        transfers_summary = "; ".join(
            f"{t['mechanism']} ({t['verdict']}" + (f" -> {t['project']}" if t.get("project") else "") + ")"
            for t in item["transfers"]
        ) or "—"
        out.append(
            f"| {_md_cell(item['opened'] or '—')} "
            f"| {_md_cell(item['title'])} (`{_md_cell(item['id'])}`) "
            f"| **{_md_cell(item['disposition'])}** "
            f"| {_md_cell(transfers_summary)} "
            f"| {_md_cell('; '.join(rels) or '—')} |"
        )
    out += [
        "",
        "## Decision Graph (`supersedes` / `relates`)",
        "",
        "```mermaid",
        data["mermaid"],
        "```",
        "",
    ]
    return "\n".join(out)


def _safe_href(url: str) -> str | None:
    parts = urlsplit(url)
    if parts.scheme in {"http", "https"} and parts.netloc:
        return url
    return None


def render_timeline_html(data: dict) -> str:
    e = lambda s: html.escape(str(s), quote=True)  # noqa: E731
    counts = data["counts"]
    badges = " ".join(
        f'<span class="badge badge-{e(k)}">{e(k)}: {v}</span>'
        for k, v in counts["by_disposition"].items()
    )
    rows = []
    for item in data["records"]:
        href = _safe_href(item["source"])
        title_html = (
            f'<a href="{e(href)}" rel="noopener noreferrer">{e(item["title"])}</a>'
            if href else e(item["title"])
        )
        transfers_html = ""
        if item["transfers"]:
            li = []
            for t in item["transfers"]:
                proj = f' &rarr; <code>{e(t["project"])}</code>' if t.get("project") else ""
                li.append(f'<li><strong>{e(t["verdict"])}</strong>: {e(t["mechanism"])}{proj}</li>')
            transfers_html = "<ul>" + "".join(li) + "</ul>"
        else:
            transfers_html = "<em>none</em>"
        rels = []
        if item["supersedes"]:
            rels.append("supersedes: " + ", ".join(f"<code>{e(x)}</code>" for x in item["supersedes"]))
        if item["relates"]:
            rels.append("relates: " + ", ".join(f"<code>{e(x)}</code>" for x in item["relates"]))
        reopen = f'<div class="reopen">Reopen when: {e(item["reopen_when"])}</div>' if item.get("reopen_when") else ""
        rows.append(
            "<tr>"
            f"<td><code>{e(item['opened'] or '—')}</code></td>"
            f"<td>{title_html}<div class=\"rec-id\"><code>{e(item['id'])}</code></div>{reopen}</td>"
            f'<td><span class="badge badge-{e(item["disposition"])}">{e(item["disposition"])}</span></td>'
            f"<td>{transfers_html}</td>"
            f"<td>{'<br>'.join(rels) if rels else '—'}</td>"
            "</tr>"
        )
    return "\n".join([
        "<!doctype html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>{e(data['title'])}</title>",
        "<style>",
        "body{font-family:system-ui,-apple-system,sans-serif;max-width:1080px;margin:2rem auto;padding:0 1rem;color:#1f2328;line-height:1.5}",
        "h1,h2{margin-top:1.5rem}table{width:100%;border-collapse:collapse;margin:1rem 0}th,td{border:1px solid #d0d7de;padding:.55rem .7rem;text-align:left;vertical-align:top}th{background:#f6f8fa}",
        ".meta{margin:.5rem 0 1.25rem;color:#57606a}.badge{display:inline-block;padding:.15rem .5rem;border-radius:999px;font-size:.82rem;font-weight:600;background:#eaeef2;color:#24292f;margin-right:.25rem}",
        ".badge-borrow{background:#dafbe1;color:#116329}.badge-try{background:#ddf4ff;color:#0969da}.badge-track{background:#fff8c5;color:#9a6700}.badge-reject{background:#ffebe9;color:#cf222e}",
        ".rec-id,.reopen{font-size:.85rem;color:#57606a;margin-top:.2rem}ul{margin:0;padding-left:1.1rem}pre.mermaid{background:#f6f8fa;border:1px solid #d0d7de;padding:1rem;overflow-x:auto;border-radius:6px}",
        "</style>",
        "</head>",
        "<body>",
        f"<h1>{e(data['title'])}</h1>",
        f'<div class="meta">Records: <strong>{counts["records"]}</strong> &middot; Transfers: <strong>{counts["transfers"]}</strong> &middot; Edges: <strong>{counts["edges"]}</strong> {badges}</div>',
        "<h2>Chronological Timeline</h2>",
        "<table><thead><tr><th>Opened</th><th>Record</th><th>Disposition</th><th>Transfers</th><th>Relations</th></tr></thead><tbody>",
        *rows,
        "</tbody></table>",
        "<h2>Decision Graph (supersedes / relates)</h2>",
        f'<pre class="mermaid">{e(data["mermaid"])}</pre>',
        "</body>",
        "</html>",
        "",
    ])


def cmd_timeline(args: argparse.Namespace) -> int:
    if args.paths:
        paths = record_files(args.paths)
    else:
        directory, _, _ = resolve_dir(args)
        paths = record_files([str(directory)]) if directory.is_dir() else []
    if not paths:
        print("no records found", file=sys.stderr)
        return 1
    data = collect_timeline_data(paths, title=args.title)
    if args.format == "json":
        rendered = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    elif args.format == "html":
        rendered = render_timeline_html(data)
    else:
        rendered = render_timeline_markdown(data)
    if args.out:
        out_path = Path(args.out).expanduser()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rendered, encoding="utf-8")
        print(out_path)
    else:
        sys.stdout.write(rendered)
    return 0


def index_path() -> Path:
    return shared_home() / "index.jsonl"


def read_index() -> list[dict[str, str]]:
    path = index_path()
    if not path.is_file():
        return []
    entries = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(entry, dict):
            entries.append(entry)
    return entries


def append_index(entry: dict[str, str]) -> None:
    path = index_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, sort_keys=True) + "\n")


def matches(path: Path, needles: list[str]) -> bool:
    name = path.stem.lower()
    if any(needle in name for needle in needles):
        return True
    try:
        head = path.read_text(encoding="utf-8", errors="replace")[:2000].lower()
    except OSError:
        return False
    return any(needle in head for needle in needles)


def cmd_where(args: argparse.Namespace) -> int:
    directory, reason, _ = resolve_dir(args)
    print(directory)
    print(f"reason: {reason}", file=sys.stderr)
    return 0


def cmd_find(args: argparse.Namespace) -> int:
    query = args.query.strip()
    needles = sorted({query.lower(), record_id(query)} - {""})
    directory, _, _ = resolve_dir(args)
    found: dict[Path, str] = {}
    for place, label in ((directory, "here"), (shared_home() / "records", "per-user store")):
        if place.is_dir():
            for path in sorted(place.glob("*.md")):
                if matches(path, needles):
                    found.setdefault(path.resolve(), label)
    missing = []
    for entry in read_index():
        haystack = f"{entry.get('id', '')} {entry.get('source', '')}".lower()
        if not any(needle in haystack for needle in needles):
            continue
        path = Path(entry.get("record", ""))
        if path.is_file():
            found.setdefault(path.resolve(), "indexed from another project")
        else:
            missing.append(entry)
    for path, label in found.items():
        print(f"{path}\t{label}")
    for entry in missing:
        print(
            f"indexed but no longer present: {entry.get('record')} "
            f"(opened {entry.get('opened', 'unknown')})",
            file=sys.stderr,
        )
    if not found:
        print("no earlier record found", file=sys.stderr)
        return 1
    return 0


def cmd_new(args: argparse.Namespace) -> int:
    source = args.source.strip()
    directory, reason, root = resolve_dir(args)
    identifier = record_id(source)
    path = directory / f"{identifier}.md"
    if path.exists():
        print(path)
        print("a record already exists; update it instead of opening another", file=sys.stderr)
        return 2
    if args.no_pin:
        revision, note = None, "not pinned: pinning was skipped; record a version or access date"
    else:
        revision, note = pin_revision(source)
    today = dt.date.today().isoformat()
    directory.mkdir(parents=True, exist_ok=True)
    path.write_text(render(args.title or source, source, revision, note, today), encoding="utf-8")
    append_index(
        {
            "id": identifier,
            "source": source,
            "record": str(path),
            "project": str(root) if root else "",
            "revision": revision or "",
            "opened": today,
        }
    )
    print(path)
    print(f"record opened {reason}", file=sys.stderr)
    return 0


def _read_version() -> str:
    version_file = Path(__file__).resolve().parent.parent.parent.parent / "VERSION"
    if version_file.is_file():
        return version_file.read_text(encoding="utf-8").strip()
    return __version__


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("-V", "--version", action="version", version=f"%(prog)s {_read_version()}")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--project", default=".", help="directory inside the project (default: .)")
    common.add_argument("--dir", help="record directory the project already uses")
    common.add_argument("--shared", action="store_true", help="use the per-user store")
    commands = parser.add_subparsers(dest="command", required=True)

    where = commands.add_parser("where", parents=[common], help="print where records go")
    where.set_defaults(run=cmd_where)

    find = commands.add_parser("find", parents=[common], help="look for an earlier record")
    find.add_argument("query", help="a URL, repository name, or phrase")
    find.set_defaults(run=cmd_find)

    new = commands.add_parser("new", parents=[common], help="open a record for a source or question")
    new.add_argument("source", help="the original artifact's URL, or the question")
    new.add_argument("--title", help="record title (default: the source)")
    new.add_argument("--no-pin", action="store_true", help="do not contact the forge")
    new.set_defaults(run=cmd_new)

    validate = commands.add_parser("validate", help="check records or lead files against the schemas")
    validate.add_argument("paths", nargs="+", help="record files or directories, or lead .json/.jsonl")
    validate.add_argument("--lead", action="store_true", help="treat every path as lead records")
    validate.add_argument("--allow-legacy", action="store_true", help="accept records without front matter")
    validate.set_defaults(run=cmd_validate)

    migrate = commands.add_parser("migrate", help="add front matter to records written before v1")
    migrate.add_argument("paths", nargs="+", help="record files or directories")
    migrate.add_argument("--write", action="store_true", help="write the change (default: preview)")
    migrate.set_defaults(run=cmd_migrate)

    link = commands.add_parser("link-lead", help="attach lead ids to a record")
    link.add_argument("record")
    link.add_argument("lead_ids", nargs="+")
    link.set_defaults(run=cmd_link_lead)

    setter = commands.add_parser("set", help="update a record's machine-readable fields")
    setter.add_argument("record")
    setter.add_argument("--disposition", choices=DISPOSITIONS)
    setter.add_argument("--reopen-when", dest="reopen_when")
    setter.add_argument("--package-digest", dest="package_digest")
    setter.add_argument("--revision")
    setter.add_argument("--title")
    setter.add_argument("--custody", action="append", help="held evidence id (repeatable)")
    setter.add_argument("--supersedes", action="append", help="earlier record id superseded by this record (repeatable)")
    setter.add_argument("--relates", action="append", help="related record id (repeatable)")
    setter.add_argument("--clear-reopen-markers", action="store_true")
    setter.set_defaults(run=cmd_set)

    reopen = commands.add_parser("reopen", help="mark records whose upstream moved (spindle JSON)")
    reopen.add_argument("--spindle-json", required=True, help="output of `spindle catalog update --json`")
    reopen.add_argument("--catalog-index", help="Spindle catalog index.json, to map slugs to repositories")
    reopen.add_argument("--dry-run", action="store_true")
    reopen.add_argument("records", nargs="+", help="record files or directories")
    reopen.set_defaults(run=cmd_reopen)

    transfers = commands.add_parser(
        "transfers", help="mirror the Transfer decisions table into the head (default: preview)"
    )
    transfers.add_argument("paths", nargs="+", help="record files or directories")
    transfers.add_argument("--write", action="store_true", help="write the head (body untouched)")
    transfers.add_argument(
        "--projects-dir", default="~/Projects",
        help="where local repositories are checked out, to recognise backticked repository "
             "names in the owner cell (default: ~/Projects; skipped when absent; '' disables)",
    )
    transfers.set_defaults(run=cmd_transfers)

    timeline = commands.add_parser(
        "timeline", parents=[common],
        help="emit a static chronological decision timeline and Mermaid supersedes/relates graph",
    )
    timeline.add_argument("paths", nargs="*", help="record files or directories (default: resolved record dir)")
    timeline.add_argument("--format", choices=("markdown", "html", "json"), default="markdown")
    timeline.add_argument("--out", help="write output to a file instead of stdout")
    timeline.add_argument("--title", default="Yoinker Decision Timeline", help="document title")
    timeline.set_defaults(run=cmd_timeline)

    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    raise SystemExit(main())
