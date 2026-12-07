---
schema: "yoinker.assessment/v1"
id: "github-example-org-agent-skills"
title: "example-org/agent-skills"
source: "https://github.com/example-org/agent-skills"
kind: "artifact"
revision: "0123456789abcdef0123456789abcdef01234567"
package_digest: null
custody: []
opened: "2026-12-04"
updated: "2026-12-04"
disposition: "track"
reopen_when: "A release adds evaluation results for the review skill."
reopen_markers: []
leads: ["lead:3f1c2a9b8e7d6c5b4a39281706f5e4d3"]
transfers: [{"mechanism": "Review skill with a rubric file", "verdict": "track", "project": "spindle", "owner_hint": "Spindle catalog (`lavallee/spindle`)", "routed": [{"at": "2026-12-05T09:00:00Z", "to": "spindle", "ref": null}]}, {"mechanism": "Bundled installer", "verdict": "reject", "project": null, "owner_hint": "none"}]
---
# example-org/agent-skills

- Source: https://github.com/example-org/agent-skills
- Pinned revision: `0123456789abcdef0123456789abcdef01234567`
- Record opened: 2026-12-04
- Status: track

## Bottom line

An illustrative record for the schema check.

## Transfer decisions

| Mechanism | Local task and owner | Adaptation | Cost / risk / reversibility | Verdict |
|---|---|---|---|---|
| Review skill with a rubric file | Spindle catalog (`lavallee/spindle`) | Watch for evaluation results | None until it moves | **track** |
| Bundled installer | none | none | Writes global agent config | **reject** |
