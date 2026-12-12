# Yoinker Examples

Self-contained, offline walkthroughs of the Yoinker decision record format and the stdlib-only
`skills/yoinker/scripts/record.py` helper. Nothing here clones, installs, or executes external code.

## 1. Validate the shipped example records

```bash
python3 skills/yoinker/scripts/record.py --version
python3 skills/yoinker/scripts/record.py validate \
  skills/yoinker/schemas/examples/assessment.md \
  skills/yoinker/schemas/examples/lead.json
```

Expected output:

```text
record.py 0.5.0
checked 2, problems 0
```

## 2. Inspect parsed Transfer decisions

Preview how `record.py transfers` mirrors the Markdown `## Transfer decisions` table into the
structured `transfers` front-matter array:

```bash
python3 skills/yoinker/scripts/record.py transfers --projects-dir "" \
  skills/yoinker/schemas/examples/assessment.md
```

Expected output (two JSON lines: per-record detail and summary):

```json
{"record": "skills/yoinker/schemas/examples/assessment.md", "changed": false, "transfers": [{"mechanism": "Review skill with a rubric file", "verdict": "track", "project": "spindle", "owner_hint": "Spindle catalog (`lavallee/spindle`)", "routed": [{"at": "2026-12-05T09:00:00Z", "to": "spindle", "ref": null}]}, {"mechanism": "Bundled installer", "verdict": "reject", "project": null, "owner_hint": "none"}]}
{"files": 1, "parsed": 1, "with_borrow_or_try": 0, "unparseable": 0, "transfers": 2, "with_project": 1, "written": 0}
```

## 3. Run the end-to-end smoke script

`examples/smoke.sh` runs the checks above plus opens, updates, and validates a fresh record in an
isolated temporary directory (leaving your repository untouched):

```bash
bash examples/smoke.sh
```
