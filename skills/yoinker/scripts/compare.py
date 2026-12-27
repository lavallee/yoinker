#!/usr/bin/env python3
"""Check and print a comparison of efforts (see references/compare-both-ways.md).

    compare.py check FILE.json
    compare.py table FILE.json

FILE holds:

{"ours": {"name": "our-tool", "revision": "abc123"},
 "efforts": [{"name": "other", "revision": "def456", "learned_from": ["third"]}],
 "questions": [
   {"question": "When may a search that found nothing be written down?",
    "ours":   {"does": "...", "at": "file:line", "force": "advised", "reason": "not-reached"},
    "theirs": [{"effort": "other", "does": "...", "at": "file:line", "force": "enforced",
                "relation": "wider-theirs", "contact": "separate-sources", "contact_basis": "...",
                "reason": "chosen"}],
    "words": "same word, different thing: ...",
    "crux": "...", "crux_result": "...",
    "moves": [{"to": "us", "kind": "idea", "what": "...", "cost": "...", "status": "new"}]}]}

Standard library only. Reads the file and changes nothing.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

FORCE = ("silent", "described", "advised", "warned", "enforced")
AGREE = ("same", "wider-ours", "wider-theirs", "each-has-a-part")
DIFFER = ("different-route", "different-line", "opposed", "only-ours", "only-theirs")
RELATION = (*AGREE, *DIFFER, "nobody")
CONTACT = ("separate-sources", "none-found", "shared-source", "learned", "unknown")
REASON = ("evidence", "circumstances", "chosen", "refused", "not-reached", "unknown")
KIND = ("idea", "fix", "caution", "shared")
STATUS = ("new", "under-way", "done")


def problems(doc: dict) -> list[str]:
    out: list[str] = []
    efforts = {e.get("name") for e in doc.get("efforts") or []}
    for side in [doc.get("ours") or {}, *(doc.get("efforts") or [])]:
        for key in ("name", "revision"):
            if not side.get(key):
                out.append(f"{side.get('name', 'an effort')}: needs `{key}`")

    def word(where: str, key: str, value: object, allowed: tuple[str, ...]) -> None:
        if value not in allowed:
            out.append(f"{where}: {key} {value!r} is not one of {', '.join(allowed)}")

    for n, q in enumerate(doc.get("questions") or [], 1):
        at = f"question {n}"
        if not q.get("question"):
            out.append(f"{at}: has no question")
        ours, theirs = q.get("ours") or {}, q.get("theirs") or []
        if not theirs:
            out.append(f"{at}: names no other effort")
        for who, side in [("ours", ours), *((t.get("effort", "?"), t) for t in theirs)]:
            word(f"{at}, {who}", "force", side.get("force"), FORCE)
            if not side.get("does"):
                out.append(f"{at}, {who}: needs `does`")
            if not side.get("at"):
                out.append(f"{at}, {who}: needs `at`, a coordinate, or where you looked")
        for t in theirs:
            who, rel = t.get("effort"), t.get("relation")
            where = f"{at}, {who}"
            if who not in efforts:
                out.append(f"{where}: is not listed under `efforts`")
            word(where, "relation", rel, RELATION)
            if rel in AGREE:
                word(where, "contact", t.get("contact"), CONTACT)
                if t.get("contact") not in (None, "unknown") and not t.get("contact_basis"):
                    out.append(f"{where}: needs `contact_basis`, what the contact was judged from")
            if rel in DIFFER:
                word(where, "reason", t.get("reason"), REASON)
                word(f"{at}, ours", "reason", ours.get("reason"), REASON)
            if rel == "only-ours" and t.get("force") != "silent":
                out.append(f"{where}: only-ours, yet they are not silent")
            if rel == "only-theirs" and ours.get("force") != "silent":
                out.append(f"{where}: only-theirs, yet we are not silent")
            if rel == "opposed" and not q.get("crux"):
                out.append(f"{at}: an opposition needs a `crux`")
        for m in q.get("moves") or []:
            word(at, "move kind", m.get("kind"), KIND)
            word(at, "move status", m.get("status"), STATUS)
            if m.get("to") not in efforts | {"us", "everyone"}:
                out.append(f"{at}: move to {m.get('to')!r}, who is not in the comparison")
            if not m.get("what"):
                out.append(f"{at}: a move needs `what`")
    return list(dict.fromkeys(out))


def voices(doc: dict, names: set[str]) -> int:
    """How many of the named efforts did not get there through another of them.

    One that learned from another named effort adds no voice. Two that taught the
    same third effort are still two. Efforts that learned from each other are one."""
    links = {side["name"]: set(side.get("learned_from") or []) for side in [doc["ours"], *(doc.get("efforts") or [])]}

    def sources(who: str) -> set[str]:
        seen, todo = set(), list(links.get(who, ()))
        while todo:
            name = todo.pop()
            if name not in seen:
                seen.add(name)
                todo += links.get(name, ())
        return seen

    taught = {n: sources(n) & names - {n} for n in names}
    first = [n for n in names if all(n in taught[m] for m in taught[n])]
    return len({frozenset(taught[n] | {n}) for n in first})


def table(doc: dict) -> str:
    def cell(text: object) -> str:
        return " ".join(str(text or "").split()).replace("|", "\\|")

    us, out = doc["ours"]["name"], []
    out += ["## Where answers meet", "", "| Question | Who agrees with us | Separate voices | Firmness: ours, theirs |", "|---|---|---|---|"]
    for q in doc["questions"]:
        same = [t for t in q["theirs"] if t["relation"] in AGREE]
        if same:
            apart = {t["effort"] for t in same if t["contact"] in ("separate-sources", "none-found")} | {us}
            sure = any(t["contact"] == "separate-sources" for t in same)
            out.append(f"| {cell(q['question'])} | {', '.join(t['effort'] + ' (' + t['relation'] + ')' for t in same)} | "
                       f"{voices(doc, apart)}{'' if sure else ', not shown to be independent'} | "
                       f"{q['ours']['force']}; {', '.join(t['force'] for t in same)} |")
    out += ["", "## Where they part", "", "| Question | Ours | Theirs | Crux |", "|---|---|---|---|"]
    for q in doc["questions"]:
        rest = [t for t in q["theirs"] if t["relation"] in ("opposed", "different-line", "different-route")]
        if rest:
            crux = q.get("crux", "") + (f" **Measured:** {q['crux_result']}" if q.get("crux_result") else "")
            out.append(f"| {cell(q['question'])} | {cell(q['ours']['does'])} | "
                       + cell("; ".join(f"{t['effort']} ({t['relation']}): {t['does']}" for t in rest)) + f" | {cell(crux)} |")
    for title, rel in (("Only ours", "only-ours"), ("Only theirs", "only-theirs"), ("Nobody has it", "nobody")):
        rows = [(q, [t["effort"] for t in q["theirs"] if t["relation"] == rel]) for q in doc["questions"]]
        rows = [(q, who) for q, who in rows if who]
        if rows:
            out += ["", f"## {title}", ""] + [f"- {cell(q['question'])} ({', '.join(who)})" for q, who in rows]
    moves = [(m, q) for q in doc["questions"] for m in q.get("moves") or []]
    if moves:
        out += ["", "## What should move", "", "| To | Kind | What | Cost | Status |", "|---|---|---|---|---|"]
        out += [f"| {cell(m['to'])} | {m['kind']} | {cell(m['what'])} | {cell(m.get('cost'))} | {m['status']} |"
                for m, _ in sorted(moves, key=lambda p: (p[0]["to"] != "us", p[0]["to"], KIND.index(p[0]["kind"])))]
    words = [(q["question"], q["words"]) for q in doc["questions"] if q.get("words")]
    if words:
        out += ["", "## Words that mislead", ""] + [f"- {cell(w)}" for _, w in words]
    return "\n".join(out) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("check", "table"))
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    doc = json.loads(args.file.read_text(encoding="utf-8"))
    bad = problems(doc)
    if bad:
        print("\n".join(bad), file=sys.stderr)
        print(f"{len(bad)} problem(s)", file=sys.stderr)
        return 1
    print(table(doc) if args.command == "table" else f"{len(doc.get('questions') or [])} question(s), no problems", end="\n" if args.command == "check" else "")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
