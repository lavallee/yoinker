#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RECORD="${ROOT}/skills/yoinker/scripts/record.py"
ASSESSMENT="${ROOT}/skills/yoinker/schemas/examples/assessment.md"
LEAD="${ROOT}/skills/yoinker/schemas/examples/lead.json"

TMPDIR_WORK="$(mktemp -d)"
trap 'rm -rf "${TMPDIR_WORK}"' EXIT

export YOINKER_HOME="${TMPDIR_WORK}/yoinker-home"

echo "==> 1. Version check"
python3 "${RECORD}" --version

echo "==> 2. Validate shipped example records"
python3 "${RECORD}" validate "${ASSESSMENT}" "${LEAD}"

echo "==> 3. Preview transfer decisions mirror"
python3 "${RECORD}" transfers --projects-dir "" "${ASSESSMENT}"

echo "==> 4. Open, update, and validate a fresh record in a temp workspace"
mkdir -p "${TMPDIR_WORK}/demo-project/.git"
NEW_RECORD="$(python3 "${RECORD}" new https://github.com/example-org/demo-tool \
  --title "example-org/demo-tool" \
  --no-pin \
  --project "${TMPDIR_WORK}/demo-project")"
python3 "${RECORD}" set "${NEW_RECORD}" --disposition track --reopen-when "v1.0 release adds benchmarks"
python3 "${RECORD}" validate "${NEW_RECORD}"

echo "==> 5. Generate static decision timeline (Markdown, JSON, HTML)"
python3 "${RECORD}" timeline --format markdown "${ASSESSMENT}" "${NEW_RECORD}" > "${TMPDIR_WORK}/timeline.md"
python3 "${RECORD}" timeline --format json --out "${TMPDIR_WORK}/timeline.json" "${ASSESSMENT}" "${NEW_RECORD}"
python3 "${RECORD}" timeline --format html --out "${TMPDIR_WORK}/timeline.html" "${ASSESSMENT}" "${NEW_RECORD}"
grep -q "flowchart LR" "${TMPDIR_WORK}/timeline.md"
grep -q "<!doctype html>" "${TMPDIR_WORK}/timeline.html"

echo "Yoinker examples smoke test passed."
