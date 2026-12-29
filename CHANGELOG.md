# Changelog

All notable changes to Yoinker will be documented here. Versions follow semantic versioning.

## [Unreleased]

### Changed

- The site uses the shared Lyra Forge header, footer, type and colours on both pages. The repository check covers
  the version shown in each page's header.

## [0.7.0] - 2026-12-26

### Added

- `references/compare-both-ways.md`: comparing the user's effort with others in both directions. The unit is a
  question every side had to answer. It gives separate words for how firmly each side holds an answer, how the
  answers relate, whether the sides learned from each other, why they differ, what observation would settle an
  opposition, and what should move to whom.
- `scripts/compare.py check|table FILE.json`: refuses an opposition without a crux, an agreement without its
  contact, and words outside the vocabulary; counts separate voices, so an effort that learned a rule from
  another adds none. Standard library only; it changes nothing.

### Evidence

- A first draft was tried on ten public projects by three readers who did not see each other's work, giving 130
  rows. All three reported the same faults in it: no word for how firmly a rule is held, efforts that credit each
  other counted as separate agreement, independence that could not be shown from a single-commit copy, and
  one word meaning different things in two projects. They had also filled free-text fields in incompatible ways.
  The published vocabulary and the checker answer those faults. The revised version was then used for one
  consolidated comparison of thirteen questions by its author, so it had not then been tested by a fresh reader.
- **A small paired test showed no improvement.** Four fresh readers of one model compared four small invented
  projects with ten planted facts, two using 0.6.0 and two using this version. A fifth, not told which was
  which, graded the reports. The 0.6.0 readers scored 9.5 and 9.5 out of 10; readers of this version scored 9 and
  9.5. They used about 17% more tokens and took about 40% longer. Nearly every fact was found by everyone, so the
  case was too easy to separate the two. It was written by this version's author and is not a held-out set. This
  does not meet the promotion gate in `evaluation/protocol.md`; the owner chose to release with the result stated.

## [0.6.0] - 2026-12-24

### Added

- `references/credit-your-sources.md`: how to decide whether a project owes a source, find debts that were
  never written where readers look, and state them in a README `Credits` section. Adoption now ends there.
- `scripts/credits.py PATH [--strict] [--ignore NAME] [--json]`: lists sources named beside a phrase such as
  "adapted from" that no README, CREDITS, INFLUENCES or NOTICE file names. Standard library only; it reads
  files and changes nothing.

### Evidence

- The scan was tuned and checked on the same ten public repositories, all with known debts, so this is not a
  held-out result. It listed at least one known debt in four (eno, cub, artoo, somm), including one a manual
  search had missed. It listed none in the other six, whose debts were worded without a borrowing phrase or
  already named in the README. The reference therefore treats the scan as the first of four steps.

## [0.5.0] - 2026-12-06

### Added

- An optional `transfers` array in the assessment record head (still `yoinker.assessment/v1`; additive).
  It mirrors the body's Transfer decisions table, one item per mechanism: `mechanism`, `verdict`
  (`borrow|try|track|reject|set-aside`), `project` when the owner cell names an estate repository
  explicitly, the raw `owner_hint`, and `routed` markers that a downstream router appends. Routers read
  per-mechanism verdicts from here instead of scraping Markdown.
- `record.py transfers PATH... [--write]` derives `transfers` from the table. It previews JSON per file
  by default; `--write` merges into the head without touching the body, is idempotent, and keeps
  `routed` markers for mechanisms whose row is unchanged. Tables it cannot read are reported per file.
- `record.py new` writes `transfers: []`; the decision brief and `keep-a-record.md` describe the mirror.

### Evidence

- A read-only dry run over a live per-user store of 302 records: 287 parsed, 136 with at least one
  `borrow` or `try`, 15 reported unparseable (12 verdict cells with no verdict word, such as "already
  have"; 2 unescaped `|` in a cell; 1 with no Transfer decisions section), and 25 of 1,920 transfers
  with a non-null `project`.

## [0.4.0] - 2026-12-04

### Added

- A machine-readable head on every decision record: source, pinned revision, package digest, custody
  ids, disposition (now including `set-aside` and `mixed`), reopen condition, reopen markers and linked
  lead ids. `record.py new` writes it.
- Two published JSON Schemas under `skills/yoinker/schemas/`: the assessment record head and the lead
  record (one observation of a candidate: where it was seen, why it was followed, and the primary source
  and revision when resolved). Examples ship beside them.
- `record.py validate`, `migrate`, `set`, `link-lead` and `reopen`. `reopen` reads the JSON output of
  `spindle catalog update --json` and marks records whose upstream moved past the assessed revision.
  All remain standard-library only and never fetch or run the assessed artifact.
- Repository checks validate the schemas, the examples and the output of `record.py new`.

### Changed

- Records written before 0.4.0 have no head and fail `validate` until `migrate --write` derives one;
  `validate --allow-legacy` accepts them meanwhile.

### Evidence

- Unit tests cover the new commands. `migrate` was previewed on nine existing records from three
  stores; each produced a valid head. The held-out behavioral comparison has still not been run.

## [0.3.0] - 2026-11-23

### Added

- Decision records. An assessment worth finding again is kept with the project it concerns
  (`docs/yoinker/` by default) or in a per-user store (`$YOINKER_HOME`, else the XDG data directory).
  Records stay out of public repositories unless the user asks otherwise.
- `scripts/record.py`, a dependency-free helper that finds an earlier record, opens a new one with a
  stable name, and pins a forge repository to its default-branch commit without cloning it.
- An append-only outcome log in the decision brief, so a borrow that landed, a test result, an expiry,
  or a reversal stays attached to the decision.
- Guidance for finding candidate projects when none is named, and for requesting authorization before a
  trial runs an artifact.

### Evidence

- These changes come from retiring a private service that had been the only place assessments were
  kept: agents kept returning to it because the skill said nothing about where a decision lives. Its
  63 assessments were moved into the projects they concern using this layout. The helper has unit
  tests. The paired held-out comparison in `evaluation/protocol.md` has not been run for this release,
  as it had not been for 0.1.0 or 0.2.0.

## [0.2.0] - 2026-11-23

### Added

- **Adoption mode.** A new reference, `adopt-what-was-decided.md`, for requests that authorize
  implementation: adopt only what the assessment supports, prefer the mechanism to the code, repeat the
  comparison after the change, credit what was taken wherever a later reader would look, and follow the
  target project's own contribution and release rules.
- **Compare outputs on the same input.** Artifact assessment now says to run a candidate's example
  inputs through the local system and put the results side by side, to run the local project's own check
  on its result, and to treat a check that passes a worse result as a finding.
- Assessment across several local projects: judge each mechanism for each owner, and say when a project
  already has it.
- An optional adoption record in the decision brief, and three cases and one grading line in the
  evaluation protocol for the new behavior.

### Changed

- **Invocation scope.** The skill no longer excludes requests that already authorize implementation: it
  assesses first, then adopts. This widens when the skill applies. `RELEASING.md` counts a scope change
  as major; this is released as a minor version because the project is before 1.0 and nothing an
  existing request relied on is removed.
- A looked-for local decision comes before calling a difference a defect: a trade-off an owner made on
  purpose is a question for them.
- Reworked the public site around a source-linked example, direct GitHub and release routes,
  copyable Codex and Claude Code installation, and usable mobile layouts.

### Evidence

- These changes come from one real session, in which the skill was asked to assess a diagram library
  against a canvas tool with implementation authorized. Reading both codebases suggested the local tool
  already did the same things; drawing the candidate's examples with the local tool showed a result its
  own check scored 98 of 100 with an arrow through a panel. The paired held-out comparison in
  `evaluation/protocol.md` has not been run for this release, as it had not been for 0.1.0.

## [0.1.0] - 2026-08-30

### Added

- Initial release-candidate skill with artifact-assessment and open-question modes.
- Evidence, authority, transfer, and human-approval boundaries.
- Optional decision brief and a held-out evaluation protocol.
- Public repository documentation, static landing page, CI, and release checks.
