#!/usr/bin/env python3
"""List sources a repository says it borrowed from but does not credit where readers look.

Reads text files and looks for a borrowing phrase ("adapted from", "inspired by", ...) beside a
name or a link. A source is credited when a README, CREDITS, INFLUENCES, NOTICE or ACKNOWLEDGMENTS
file names it. The output is a list of candidates to read, not a list of debts: the script cannot
tell a borrowed idea from a figure of speech, and it cannot see a debt nobody wrote down.

Standard library only. No network, and nothing in the repository is run or changed.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

CREDIT_FILE = re.compile(r"^(readme|credits|influences|notice|acknowledge?ments?|third[-_]party.*)(\.\w+)?$", re.I)
SKIP_FILE = re.compile(r"^(licen[sc]e|copying|code[-_]of[-_]conduct)|\.(lock|svg|min\.js|min\.css|map|jsonl|log)$|^package-lock\.json$", re.I)
SKIP_DIR = {".git", "node_modules", ".venv", "venv", "vendor", "dist", "build", "__pycache__"}
MAX_BYTES = 1_000_000

PHRASE = re.compile(
    r"\b(?:"
    r"(?:adapted|borrow(?:ed|s)?|ported|derived|lifted|cribbed|yoinked|stolen|copied|taken|vendored|adopted) from"
    r"|(?:inspired|influenced|motivated) by"
    r"|model+ed (?:on|after)"
    r"|(?:idea|pattern|technique|mechanism|approach|design|concept|credit|prior art)s?(?: is| are| comes?)? (?:from|due to|goes to|to)"
    r"|(?:mirrors?|follows?) (?=\[[^\]]+\]\(https?:|https?:|[A-Z][\w-]+['’]s )"
    r"|(?:port|adaptation|reimplementation) of"
    r")\s*",
    re.I,
)
LINK = re.compile(r"https?://[^\s)\]>\"'`]+")
LINK_TEXT = re.compile(r"\[([^\]]+)\]\(https?:")
SLUG = re.compile(r"github\.com/([\w.-]+)/([\w.-]+)", re.I)
# A proper name: one or more capitalised words, or a lower-case name with a hyphen or a slash in it.
# A lower-case name counts only when the repository links to a project called that somewhere.
NAME = re.compile(r"[\[`*\"“(]*((?:[A-Z][\w.'’-]*)(?: (?:[A-Z][\w.'’-]*))*|[a-z][\w.]*(?:[-/][\w.]+)+)")
LEAD_IN = re.compile(r"^(?:the|an?|both|work by|ideas? in)\s+", re.I)
COMMON = {"contributor covenant", "keep a changelog", "semantic versioning"}
STOP = {"The", "This", "That", "It", "Its", "We", "Our", "You", "A", "An", "In", "If", "No", "I"}


def files(root: Path) -> list[Path]:
    """Tracked files when root is in a git repository, otherwise every file under it."""
    try:
        done = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z"], capture_output=True, text=True, check=True
        )
        found = [root / name for name in done.stdout.split("\0") if name]
    except (OSError, subprocess.CalledProcessError):
        found = [Path(base) / name for base, _, names in os.walk(root) for name in names]

    def wanted(path: Path) -> bool:
        above = path.relative_to(root).parts[:-1]
        return path.is_file() and not any(part in SKIP_DIR or part.startswith(".") for part in above)

    return sorted(path for path in found if wanted(path))


def read(path: Path) -> str | None:
    if path.stat().st_size > MAX_BYTES:
        return None
    data = path.read_bytes()
    return None if b"\0" in data[:4096] else data.decode("utf-8", errors="replace")


def names_in(after: str) -> list[str]:
    """What the text after a phrase calls the source: its repository, its link, or a proper name."""
    if slug := SLUG.search(after):
        return [slug.group(2).removesuffix(".git").rstrip("."), slug.group(1)]
    if (link := LINK_TEXT.match(after)) and link.group(1)[0].isupper():
        return [link.group(1)]
    text = LEAD_IN.sub("", after)
    found = NAME.match(text)
    if found and found.group(1) not in STOP:
        return [re.sub(r"['’]s?$", "", found.group(1)).rstrip(".")]
    if link := LINK.match(text.lstrip("[(<")):
        return [link.group(0).rstrip(".,;")]
    return []


def plain(text: str) -> str:
    return re.sub(r"[\s_-]+", " ", text).lower()


def named_in(name: str, credited: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(plain(name))}(?!\w)", credited) is not None


def scan(root: Path, ignore: list[str]) -> tuple[list[str], list[dict[str, object]]]:
    tracked = files(root)
    credit_files = [p for p in tracked if CREDIT_FILE.match(p.name) and len(p.relative_to(root).parts) <= 2]
    credited = plain("\n".join(read(p) or "" for p in credit_files))
    skipped = {plain(name) for name in ignore} | COMMON
    linked = {
        plain(part.removesuffix(".git").rstrip("."))
        for path in tracked
        for slug in SLUG.finditer(read(path) or "")
        for part in (slug.group(2), f"{slug.group(1)}/{slug.group(2)}")
    }
    found: dict[str, dict[str, object]] = {}
    for path in tracked:
        if path in credit_files or SKIP_FILE.search(path.name):
            continue
        lines = (read(path) or "").splitlines()
        for number, line in enumerate(lines, 1):
            following = lines[number].strip(" \t#*/>-") if number < len(lines) else ""
            for phrase in PHRASE.finditer(line):
                rest = line[phrase.end() :]
                # A wrapped sentence puts the name on the next line.
                names = names_in(rest if len(rest.strip()) > 3 else f"{rest.strip()} {following}".strip())
                if not names or any(plain(n) in skipped or named_in(n, credited) for n in names):
                    continue
                if names[0][0].islower() and "://" not in names[0] and plain(names[0]) not in linked:
                    continue
                item = found.setdefault(plain(names[0]), {"source": names[0], "seen": []})
                where = {"file": path.relative_to(root).as_posix(), "line": number, "text": line.strip()[:160]}
                if where not in item["seen"]:
                    item["seen"].append(where)
    return [p.relative_to(root).as_posix() for p in credit_files], sorted(
        found.values(), key=lambda item: (-len(item["seen"]), str(item["source"]).lower())
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("path", nargs="?", default=".", type=Path, help="repository to read (default: here)")
    parser.add_argument("--ignore", action="append", default=[], metavar="NAME", help="a name that is not a debt")
    parser.add_argument("--strict", action="store_true", help="exit 1 when a candidate is left")
    parser.add_argument("--json", action="store_true", help="print JSON")
    args = parser.parse_args(argv)
    root = args.path.resolve()
    if not root.is_dir():
        parser.error(f"not a directory: {args.path}")
    credit_files, found = scan(root, args.ignore)
    if args.json:
        print(json.dumps({"credit_files": credit_files, "candidates": found}, indent=2, ensure_ascii=False))
    else:
        for item in found:
            print(item["source"])
            for where in item["seen"][:3]:
                print(f"  {where['file']}:{where['line']}: {where['text']}")
            if len(item["seen"]) > 3:
                print(f"  and {len(item['seen']) - 3} more")
        print(f"{len(found)} to read; checked against {', '.join(credit_files) or 'no credit file'}")
    return 1 if args.strict and found else 0


if __name__ == "__main__":
    sys.exit(main())
