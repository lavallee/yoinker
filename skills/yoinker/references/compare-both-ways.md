# Compare efforts in both directions

Use this when the user wants to know how their work and someone else's relate, not only what to take. It
answers four questions an assessment does not: where both arrived at the same answer, where they disagree
and who is likely right, what each has that the other lacks, and what neither has.

An assessment asks "what of theirs should we use?". That question makes the other side a parts bin and our
side the standard. A comparison can find that ours is the worse of the two, or that the most useful move is
something of ours that would help them.

## Compare answers to a question

The unit is a **question every side had to answer**, such as "when may a search that found nothing be
written down?" It is never a feature list. Two tools with no feature in common may answer the same
question, and a shared feature may answer different ones.

Draw the questions from all sides. A list written from one side finds only that side's concerns.

For each side, record what it does, with a coordinate and revision, and how firmly:

| Force | Meaning |
|---|---|
| `silent` | no answer found; say where you looked |
| `described` | the documentation says so and nothing carries it out |
| `advised` | an instruction to a person or an agent |
| `warned` | code notices and carries on |
| `enforced` | code refuses |

Two sides that hold the same rule at different force do not do the same thing. This is often the main
difference and the easiest to miss. If a side's words and its code disagree, record what the code does and
note the disagreement.

## Say how the answers relate

| Relation | Meaning |
|---|---|
| `same` | the same answer at the same unit (a person, a link, a file) |
| `wider-ours`, `wider-theirs` | one contains the other; say what the rest is |
| `each-has-a-part` | they overlap and each holds a piece the other lacks |
| `different-route` | same aim, different means, and both can stand |
| `different-line` | same rule, different number or threshold |
| `opposed` | for the same case they tell you to do different things |
| `only-ours`, `only-theirs` | the other side is silent |
| `nobody` | every side needs an answer and none has a sound one |

Check the words before calling anything `same` or `opposed`. Record **same word, different thing** ("verified"
may mean "the source exists" in one project and "two sources agree" in another) and **different word, same
thing**. Some oppositions dissolve here. That is a result, and a shared term is often what both need most.

## Do not count one voice twice

Agreement means something only when the sides did not learn it from each other. For each agreement record
the contact between them:

| Contact | Evidence it needs |
|---|---|
| `separate-sources` | each names a different origin for the idea |
| `none-found` | looked at credits, links, dates and distinctive wording, and found nothing |
| `shared-source` | both took it from a third; name it |
| `learned` | one took it from the other; say who |
| `unknown` | not looked, or the history is not available |

Only `separate-sources` supports the word **convergence**: a sign that the problem itself pushes people to that
answer. `none-found` is agreement. A single-commit copy of a repository hides when an idea arrived, so it can
rarely do better than `unknown`.

Record contact among the others too. If B credits C, their agreement is one voice. And agreement is not
proof: everyone may share an error that nobody has tested.

## Explain each difference

Give each side its own reason, because they may differ:

- `evidence`: it has seen something the other has not
- `circumstances`: other users, scale, or tools
- `chosen`: a deliberate choice; quote it
- `refused`: considered and turned down; quote it
- `not-reached`: no sign it was considered
- `unknown`

For everything `opposed`, and for `different-line` when it matters, name the **crux**: the observation that would show
who is right, or in which cases each is. "It depends" is not a crux. If the crux is cheap to observe with
what the user already has, observe it now. A measured crux is worth more than ten further rows.

## Say what should move

For each question, list what would move, and to whom. `to: us` and `to: them` have equal standing. For the second,
think as the other author, with their users and limits.

| Kind | Meaning |
|---|---|
| `idea` | a mechanism or rule |
| `fix` | a plain defect, found by looking from the other side |
| `caution` | a mistake one side made that the other can avoid |
| `shared` | worth building once, together |

Give the cost to the receiver and whether it is `new`, `under-way` or `done`. A `fix` is not a borrowed idea; keep the two
apart when crediting. Reproduce a `fix` before reporting it.

What moves to us then goes through [assess-an-artifact.md](assess-an-artifact.md) for a verdict. What would move to them is a draft for
the user. Do not open issues, post, or write to an author unless the user asks for that.

## Keep it fair

- Describe each effort so that its author would recognise it.
- Be as sceptical of our side as of theirs. Read our code too; do not describe it from memory.
- Pin our revision as well. Ours moves while the comparison is being written.
- Popularity, polish and a project's own results do not show that a mechanism works.
- When several readers share the work, give them the same questions and let none of them see your opinion.

## Write it down and check it

Keep the rows as JSON and let the helper check the vocabulary and write the tables:

```bash
python3 scripts/compare.py check comparison.json
python3 scripts/compare.py table comparison.json
```

`check` refuses a word outside the tables above, an opposition without a crux, an agreement without its contact, and a
difference without a reason. `table` counts voices, so efforts that learned from each other are one. The format is in the script's
help. Keep the file beside the record described in [keep-a-record.md](keep-a-record.md), under the same rules about public repositories.

## Report

Lead with what changes a decision:

1. where we are probably wrong, or were until now
2. the sharpest disagreements, each with its crux and any measurement made
3. convergences, with the number of separate voices
4. what we should take, and what we could offer
5. what nobody has
6. words that mislead when the efforts talk to each other
