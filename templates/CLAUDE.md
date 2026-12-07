# Project Conventions

## Where to look

Read a doc when its row applies, and only the part you need.

| Doc | Read it when |
|---|---|
| [docs/system.md](docs/system.md) | You need to find the code for an area, or see what a change could affect |
| [.claude/flow/project.md](.claude/flow/project.md) | You are building, testing, or changing something risky |
| `docs/features/<name>/progress.md` | You are working on that feature. Start here |
| `docs/features/<name>/README.md` | You need a feature's rules. Read the section for the current phase |
| `docs/features/<name>/decisions.md` | You are about to question or change something already settled |
| [docs/backlog.md](docs/backlog.md) | You are starting a new feature. Read its epic |
| [docs/todo.md](docs/todo.md) | You are checking whether something was put off, or putting something off |
| [.claude/flow/words.md](.claude/flow/words.md) | The owner calls something by a word you didn't use, or asks what one of yours means. Add the row |

## How work gets done

- Features go through `/flow:feature`, so every session follows the same steps.
- When a session opens without a task, say where the branch's feature stands and what its next step is.
- Run the `flow:code-scout`, `flow:phase-reviewer` and `flow:release-check` agents at the steps that name them,
  without being asked each time. After a small change to anything `.claude/flow/project.md` lists under
  **Risks**, run `flow:phase-reviewer` too. Don't also run `/code-review` on changes it already reviewed, unless
  the owner asks.
- **Check at the gates, not along the way.** While building, run only the tests the change touches. The full
  suites and the review come once, before a commit.
- **Keep the context small.** Search before opening a file, read only the lines you need, and don't read a
  file again unless it has changed. Build and test with the quiet commands in `.claude/flow/project.md`,
  which print only the failures and the totals.

## Our words

Write everything for the owner in their words: replies, plans, decisions, findings, questions, tests and pull
requests. Use `.claude/flow/words.md`, printed when a session starts, and never a word from its **Not** column.
No made-up labels, and no class, file or field name in place of saying what the thing does. Say it straight:
yes or no, done or not, and what you didn't check. Examples are in the flow plugin's `skills/feature/writing.md`.

## Git

- Work on a branch, `feat/<short-name>`, from the default branch. Never commit to it directly.
- Commit only when the owner says yes, or, with **Commit phases** at `auto` in `.claude/flow/project.md`, once a
  phase passes its review. Then push, and open the pull request as a draft; it is marked ready once the
  feature's final review passes, and the owner merges. Never force-push.
- No commit or pull request credits Claude: no `Co-Authored-By` trailer, no "Generated with" line.
- Look at `git status` before committing, and stage files by name. Leave out changes the work didn't make.
- Never commit secrets or personal files: `.env*`, keys, `.claude/settings.local.json`,
  `.claude/flow/suggestions.md`. If one is staged, stop and say so.
- Commit only what the project needs from flow: `docs/features/`, `.claude/settings.json`,
  `.claude/flow/project.md`, `.claude/flow/words.md` and `.claude/flow/board/`.

## Code style

Readability and efficiency come first. Line count loses to both.

- **Readability over brevity.** Never collapse logic into fewer lines when it makes it harder to follow.
  Write a branch as a branch, not a ternary picking which object to mutate. Pull arithmetic out of call
  arguments and name it. Break up a chain that groups, flattens and projects in one breath.
- **Name things well.** Good names beat comments.
- **Match the surrounding code.** Follow the idioms already in the file.

## Comments

Comment only where the code is genuinely confusing without it — a non-obvious constraint, a workaround, a
reason you cannot read from the code. Never restate the next line. Never talk to the reviewer.

**Keep them proportionate.** A comment is measured against the code it explains: one or two lines is the
norm. If it needs a paragraph, the code probably needs the work instead.

## Deferred work

`docs/todo.md` tracks what has been put off until later. When something gets deferred, add it there. When an
item is done, tick it.

`docs/backlog.md` holds the product epics and strategy. Check a feature's epic before starting it.

## Feature docs

Every feature large enough to span sessions gets a folder, `docs/features/<feature-name>/`, laid out as
`/flow:feature` describes: `README.md` (the plan and its phases), `progress.md` (the entry point),
`reviews.md`, `decisions.md` and `manual-tests.json`, and `questions.json` and `wording-review.json` when needed.

- Before working on a feature, read its `progress.md`, then only what the next step needs.
- Update `progress.md` at the end of every session that moves the feature, and add to `decisions.md`
  whenever the owner settles something.
- Link the feature from its epic in `docs/backlog.md`.
