# Decision brief

Use only the sections that help the reader make or inspect the decision.

## Bottom line

What the evidence supports now, in ordinary language.

## Question and context

- Candidate or question:
- Original artifact, revision or version, license or terms:
- Discovery path:
- Decision context and owner:
- Current baseline:
- Evidence snapshot date:

## Material claims

| Claim | State | Evidence coordinate | Authority for this claim | Counterevidence or limit |
|---|---|---|---|---|

States may include `observed`, `source claim`, `analyst inference`, `unknown`, and `contradicted`.

## Transfer decisions

| Mechanism | Local task and owner | Adaptation | Cost / risk / reversibility | Verdict |
|---|---|---|---|---|

Verdicts: `borrow`, `try`, `track`, or `reject`. One mechanism per row, one verdict word per Verdict
cell (bold it), and name the repository as `lavallee/<repo>` in the owner cell when one will carry the
work. The head's `transfers` mirrors this table; `record.py transfers --write` refreshes it, and
routers read it from there.

## Smallest useful test

- Hypothesis:
- Same-task baseline and variant:
- Held-out check:
- Grader and threshold:
- Stop condition and rollback:
- Owner and expiry:

## Adoption record

Only when implementation was authorized and done.

| Mechanism | What changed, and where | Evidence it works | Credit given |
|---|---|---|---|

- Comparison cases, before and after:
- Local checks run, and any required step that could not be:
- Left alone, and why:

## What would change the decision

Name unresolved evidence, counterevidence, or a future event. Do not turn the brief into an unbounded
backlog.

## Outcome log

Append one dated line when something happens to a decision above: a borrow that landed and where, a
test result against its threshold, an expiry, a reversal. Keep earlier lines, including failures.

- YYYY-MM-DD —
