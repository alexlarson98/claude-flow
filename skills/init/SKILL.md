---
name: init
description: Set a repo up for the flow plugin, new or existing - CLAUDE.md, .claude/flow/project.md, docs/system.md, the backlog and todo files, settings and quiet test scripts. Use when the user asks to set up, adopt or install flow in a repo.
---

# Set a repo up for flow

The flow plugin brings the feature workflow (`/flow:feature`), its agents (`flow:code-scout`,
`flow:phase-reviewer`), the usage log and `/flow:ai-tune`. A plugin's own CLAUDE.md is not loaded, so the
standing rules have to live in the repo's files. This skill writes them.

The templates are in `${CLAUDE_PLUGIN_ROOT}/templates/`.

## Rules

- **Write nothing without the user's yes.** Before each file, show what it will hold. One yes can cover the
  whole set, if the user has seen it all.
- **Never clobber.** Merge into a file that exists; skip a file that already does the job.
- Fill in what you can find, and ask for the rest. Leave no `<placeholder>` behind without saying so.

## 1. Read what's there

Keep it short: search, don't read everything.

| Look for | To learn |
|---|---|
| `CLAUDE.md`, `.claude/settings.json`, `.claude/flow/project.md`, `docs/` | What is set up already |
| Build files (`package.json`, `*.sln`, `pyproject.toml`, `Makefile`, `go.mod`, ...), CI workflows, scripts | The build and test commands, and the suites |
| Top-level folders and their entry points | The parts, for `docs/system.md` |
| Database migrations, payments, auth, public APIs, saved client data | The risks |

A new, empty repo has little to find: ask the user what it will be, and what stack.

## 2. Propose the files

Set out each file and what it will hold, then wait for a yes.

| File | From | When it exists |
|---|---|---|
| `CLAUDE.md` | `templates/CLAUDE.md` | Add the sections it lacks and the **Where to look** rows it lacks. Keep its own rules; where one clashes with the template, ask |
| `.claude/flow/project.md` | `templates/project.md`, filled in: the quiet commands, the risks found, the extra steps (how database changes are applied, where manual tests run, where how-to docs live) | Add what is missing |
| `docs/system.md` | `templates/system.md`, with the parts and areas found | Leave it, and add a **Where to look** table if it has none |
| `docs/backlog.md`, `docs/todo.md` | `templates/backlog.md`, `templates/todo.md` | Leave them |
| `.claude/settings.json` | Merge `"env": { "CLAUDE_CODE_AUTO_COMPACT_WINDOW": "250000" }` and `"attribution": { "commit": "", "pr": "" }`, so no commit or pull request credits Claude. If `extraKnownMarketplaces` has the plugin's marketplace, set `"autoUpdate": true` on it, so every repo picks up new versions | Keep every other key. If a value is already set, ask before changing it |
| `scripts/test`, `scripts/build` | Only if the user wants them: see step 3 | Leave them |

The compact window makes a long session compact at 250k tokens instead of the model's much larger default,
so a session doesn't carry its whole history into every turn.

## 3. Quiet test and build scripts

A test run's full output can cost more context than the change it checks. A quiet script runs the suite,
writes everything to a log file in the temp folder, and prints only the failures, the totals and the log's
path. Claude reads the log only when the summary isn't enough.

Offer one when the build or tests print more than a screen. Start from `templates/quiet-test.sh`: one block
per suite, each with its command, a pattern for its failure lines and one for its totals. Run it once with a
failing test and once passing, and show the user both outputs. A build script is the same shape, printing
errors and a warning count.

Put the commands, quiet or not, in project.md's **Commands**.

## 4. Finish

- Say what was written, and what was left for the user to fill in.
- Say to commit `docs/ai-usage/sessions/` as sessions are logged there: it is what `/flow:ai-tune` reads to
  measure what the workflow costs.
- Suggest `/flow:board` to see every skill, agent and hook, and ask whether the repo has its own tool for
  manual tests and wording. If not, write `.claude/flow/board/board.json` turning on `tests` and `review`.
- Copy `${CLAUDE_PLUGIN_ROOT}/templates/suggestions.md` to `.claude/flow/suggestions.md`, and say it is the
  place to note changes wanted in the plugin itself; `/flow:suggest` sends them to the plugin's repo.
- Suggest `/flow:feature` to plan the first feature.
