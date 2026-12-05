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
| `questions.json` | Questions for the owner, with their answers |

The repo's word list, `.claude/flow/words.md`, is shared by every feature: [writing.md](writing.md#the-word-list).
Everything in these files that the owner reads is written in the owner's words.

## What a board reads

| File in `docs/` | Shows as |
|---|---|
| `features/<name>/README.md`, the `# ` title and the paragraph under it | The feature's name and description |
| `features/<name>/README.md`, the checkboxes under `## Phases` | Phases, steps and percentages; the text after a phase's bold title, and after a step's name, as their notes |
| `features/<name>/progress.md`, **Next step** | The preview in the list, and what to do next |
| `features/<name>/progress.md`, the newest date under `## Log` | When the feature last moved |
| `features/<name>/reviews.md`, the checkboxes | Code review findings, on the feature's Review tab: the bold kind, then the text |
| `features/<name>/manual-tests.json` | The feature's manual tests |
| `features/<name>/wording-review.json` | The feature's wording, and what is unanswered |
| `features/<name>/questions.json` | The questions waiting on the owner, answered on the board or in chat |
| `features/<name>/decisions.md`, each dated `## ` heading and its list | The feature's decisions, newest first |
| `backlog.md`, the **Order** table | Epics not started (below) |
| `todo.md`, the checkboxes under each heading | Work put off until later (below) |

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
`flow:phase-reviewer`'s findings go here. Each says what goes wrong for the owner and when, in their words,
then where in the code.

## decisions.md and references/

`decisions.md`: `## <date>: <the decision> (<who settled it>)`, newest first, then one list item per point
settled, each with its reason. A board shows the items under their heading.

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
| `buttons` | The buttons it needs, by id, shown beside the test on the board. `[]` if none |
| `completedOn` | The date the owner marked it complete. Set by the board, or by Claude only when the owner says it passed |

### Buttons

A button changes or forces what a test needs: moves the clock, adds data, finishes a game. It comes from
`.claude/flow/board/actions.json`, as a command or from the repo's button server (`board/CONTRACT.md`). Every
button:

- **Only touches local things.** It refuses to run against a real database or service, and says why.
- **Is safe to press twice.** A second press does nothing harmful: it adds another, or says it's already done.
- **Asks first** when it throws data away, with `confirm`.
- **Says what it did,** in a line or two: what changed, or why it refused.
- **Finishes within two minutes.**
- **Has a test** that it exists, so a test plan never names a button that's gone.

An input the button asks for (a league, a score, a time) is an input on the button, not a step to type.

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

## questions.json

`{ "questions": [ … ] }`. Everything Claude needs the owner to settle that wording doesn't cover: a design
choice, a finding that changes the plan, anything outside the agreed plan.

1. Claude adds the question, with its options and a recommendation, and asks it in chat too.
2. The owner picks an option or **Other** with their own answer, on a board or in chat, and can leave a note. A
   board saves `via: "board"`; Claude writes an answer given in chat with `via: "chat"`.
3. Claude records the answer in `decisions.md`, dated and with its reason, and sets `recordedOn`. A recorded
   question is settled; change it with a new decision, not a new answer.

| Field | Holds |
|---|---|
| `id` | `Q1`, `Q2` and on, never reused in the same file |
| `asked` | The date it was asked |
| `phase` | The phase it came up in, as a string |
| `question` | The question, one sentence, in the owner's words |
| `context` | What the owner needs to answer it. Markdown |
| `options` | Each `{ id, label, detail? }`: `id` a short letter, `label` the choice, `detail` what it means |
| `recommended` | The id of the option Claude recommends |
| `answer` | `choice` (an option's `id`, or `other`), `text` for other, `note`, `answeredOn`, `via` (`board` or `chat`) |
| `recordedOn` | Set by Claude once the answer is in `decisions.md` |

## Open items

A feature's **Open** line lists, or says `nothing`:

- unticked checkboxes in `reviews.md`
- tests in `manual-tests.json` with no `completedOn`
- questions in `questions.json` with no `answer.choice` (waiting on the owner), or answered with no `recordedOn`
- wording entries with no `answer.choice` (waiting on the owner), or answered with no `appliedOn`

## backlog.md and todo.md

Both sit in `docs/`, outside any feature. `backlog.md`'s `## Order` heading (anything after `Order` is ignored)
holds a table, one epic a row:

```
| # | Epic | Why now |
|---|---|---|
| 0 | [Odds pipeline](features/odds-pipeline/README.md) | The foundation |
| 1 | [Leagues](#1-leagues) | The growth engine |
| 2 | Dark mode | Players asked |
```

The epic is a link to its `## <number>. <Title>` section, a link into its feature folder, or a bare title. A board
lists it under **Not started** until a feature folder has its name, its link's folder, or a README titled the
same. A row with no number is skipped.

`todo.md` is checklists under `## ` headings. Each item at the margin is one thing put off, its bold text the
title and the rest why; indented lines continue it. A board lists the unticked ones under **To do**, by heading,
and hides the ticked.
