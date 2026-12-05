# Feature folder formats

A project board can read these files, so their shape is a contract: add to them, never reshape them.

## The folder

`docs/features/<name>/`:

| File | Holds |
|---|---|
| `README.md` | The plan: goals, design, rules, phases as checkboxes |
| `progress.md` | Current phase, the next step, and a dated log of the current phase. The entry point |
| `history.md` | The log of finished phases. Rarely needed |
| `reviews.md` | What `flow:phase-reviewer` found, as checkboxes |
| `decisions.md` | Dated decisions, newest first, each with its reason. Reversals are new entries |
| `references/` | Outside facts the feature relies on, each with its source and whether it has been checked |
| `manual-tests.json` | The manual tests |
| `wording-review.json` | Wording waiting on the owner |

## What a board reads

| File in `docs/` | Shows as |
|---|---|
| `features/<name>/README.md`, the `# ` title and the paragraph under it | The feature's name and description |
| `features/<name>/README.md`, the checkboxes under `## Phases` | Phases, steps and percentages; the text after a phase's bold title, and after a step's name, as their notes |
| `features/<name>/progress.md`, **Next step** | The preview in the list, and what to do next |
| `features/<name>/progress.md`, the newest date under `## Log` | When the feature last moved |
| `features/<name>/reviews.md`, the checkboxes | Review findings to settle: the bold kind, then the text |
| `features/<name>/manual-tests.json` | The feature's manual tests |
| `features/<name>/wording-review.json` | The feature's wording, and what is unanswered |
| `backlog.md`, the **Order** table | Features not started |
| `todo.md`, the checkboxes | Work put off until later |

## README phases

Under `## Phases`, each phase with its five steps:

```
- [ ] **2. The week runs itself.** What the phase adds.
      - [x] Designed
      - [x] Built
      - [ ] Reviewed
      - [ ] Tested by hand
      - [ ] Shipped
```

A step that doesn't apply is ticked with the reason after it: `- [x] Tested by hand (dropped by the owner)`.

## progress.md

```
# Progress

**Current phase:** 2, the week runs itself.

**Next step:** one sentence, what the next session does first.

## Log

- 2026-12-05: one line per session.
```

## reviews.md

A dated heading per review, then one checkbox per finding, ticked once fixed:
`- [ ] **Breaking change.** …`, `- [ ] **Missing test.** …` or `- [ ] **Structure.** …`. Only
`flow:phase-reviewer`'s findings go here.

## decisions.md and references/

`decisions.md`: `## <date>: <the decision> (<who settled it>)`, newest first, each with its reason.

A file in `references/` names its source and date, then a table of facts with a `Checked` column: `[x]` with
how it was checked, or `[ ]` when it comes from memory.

## manual-tests.json

| Field | Holds |
|---|---|
| `setup` | What to start first, as a list of strings |
| `groups` | One per phase or part of one: a `title` and its `tests` |
| `notes` | What can't be tested yet, and what a problem usually means, as a list of strings |

A test:

| Field | Holds |
|---|---|
| `id` | Short, and never reused in the same file |
| `title` | What it checks |
| `why` | Optional |
| `steps` | Exactly what to do, one action each. Text between backticks shows as code |
| `expect` | Exactly what to see |
| `buttons` | The buttons it needs, by name, where the repo has a board with buttons. `[]` if none |
| `completedOn` | The date the owner marked it complete. Set by the board, or by Claude only when the owner says it passed |

## wording-review.json

`{ "entries": [ … ] }`. Every piece of wording a phase adds or changes waits on the owner's answer.

1. Claude adds an entry per piece of wording: the screen, where on it, the text in the code now, and a
   suggestion or notes when it has them.
2. The owner picks **Keep**, **Use suggestion**, **Use old wording** (when the entry replaced the owner's) or
   **Rewrite** with their own text, and can leave a note. A board saves the answer to the same file; with no
   board, Claude writes the owner's answer from chat.
3. Claude changes the wording to match, checks it in the app, and sets `appliedOn`. An applied entry is
   settled. Edit the file in place, keeping its field order and formatting.

| Field | Holds |
|---|---|
| `id` | Short, and never reused in the same file |
| `screen`, `place` | Where it shows |
| `current` | The text in the code now. Update it if the code changes before the answer |
| `before` | Optional: the owner's wording that `current` replaced. Only ever the owner's own |
| `suggestion`, `notes` | Optional |
| `files` | Where the text lives, from the repo root |
| `answer` | `choice` (`Keep`, `UseSuggestion`, `UseBefore` or `Rewrite`), `text` for a rewrite, `note`, `answeredOn` |
| `appliedOn` | Set by Claude once the answer is in the code |

Dates are `YYYY-MM-DD`. A note with no choice still needs an answer. Wording entries are not review findings.

## Open items

A feature's **Open** line lists, or says `nothing`:

- unticked checkboxes in `reviews.md`
- tests in `manual-tests.json` with no `completedOn`
- wording entries with no `answer.choice` (waiting on the owner), or answered with no `appliedOn`
