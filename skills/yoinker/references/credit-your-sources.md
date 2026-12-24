# Credit your sources

Use this when an adoption is finished, before a release, or when asked who a project owes. The aim is a
README that tells a reader whose ideas they are using, and that says nothing about a source that is not true.

## Decide whether there is a debt

A project owes a credit when something in it has its present shape because of a source: an idea, a form, a
vocabulary, a formula, code, or data. These alone are not debts:

- a dependency it installs and calls, which its manifest already names;
- a tool it was compared with, or that arrived at the same thing separately;
- a source that was assessed and not used. A record with no **borrow** is evidence that nothing is owed;
- a plan that names a source and never shipped.

Never infer a debt from resemblance. When the evidence stops short, say so to the user and leave it out of
the README.

## Find the ones nobody wrote down where readers look

1. Run the scan from the repository. It is in this skill's `scripts/` directory:

   ```bash
   python3 scripts/credits.py PATH
   ```

   It lists sources named beside a phrase such as "adapted from" or "inspired by" that no README, CREDITS,
   INFLUENCES or NOTICE file names. Each line is something to read. Some will be figures of speech.
2. Look where the scan cannot. It misses a debt that is described without one of those phrases. Read the
   decision records, design notes, specs and related-work pages, the commit messages of the change that
   brought the mechanism in, and any Yoinker records for the project.
3. Follow each candidate to what shipped. Specs change on the way to code, and a mechanism that kept its
   source's name may no longer work the way the source does. Credit only what is there now.
4. Compare the code when it could have been copied. Shared boilerplate is not copying. If expression was
   copied, the source's license decides what must travel with it: keep its notice in `NOTICE.md` or beside
   the copy, in every package that ships it. Bundled data counts. A README credit does not replace a notice.

## Write the credit

Put a `## Credits` section in the README, near the end and before the license. For each source, say:

- its name, linked, and who made it, linked if they have a page;
- **what it showed**: the specific mechanism, in words a user of this project would recognise;
- **what is this project's own**: what was changed, added, or left out;
- its license, when it states one.

For example:

> The report's shape comes from [example-tool](https://github.com/example-org/example-tool) by Example Author
> (MIT), which showed that a finding is easier to act on beside the command that produced it. This project
> writes that command from its own log. The idea is theirs; the code is its own.

State whether it was the idea or the code that was taken, and make sure that is right before saying "the code
is its own". Use the name and pronouns a person uses for themselves; when unstated, use their name or "they".
Do not suggest that a source endorses the project. Check that every link opens.

Put the revision examined and the longer account in the changelog or the decision record. A debt already
stated in a docstring or changelog stays there; the README is where a reader who will never open those looks.

## Correct what else is said about the source

Look for the source elsewhere in the project, above all in comparison tables. A project that borrowed from a
tool and then lists that tool as lacking things it has is not crediting it. Check each cell against the source
as it is today, and add a row where the source is the better choice.
