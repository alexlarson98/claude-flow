---
name: init
description: Set a repo up for the flow plugin, new or existing - CLAUDE.md, .claude/flow/project.md, docs/system.md, the backlog and todo files, settings, git ignores, test buttons and quiet test scripts. Safe to run again - it only offers what is missing. Use when the user asks to set up, adopt or install flow in a repo.
---

# Set a repo up for flow

The flow plugin brings the feature workflow (`/flow:feature`), its agents (`flow:code-scout`,
`flow:phase-reviewer`, `flow:release-check`) and the board (`/flow:board`). A plugin's own CLAUDE.md is not loaded, so the
standing rules have to live in the repo's files. This skill writes them.

The templates are in `${CLAUDE_PLUGIN_ROOT}/templates/`.

## Rules

- **Write nothing without the user's yes.** Before each file, show what it will hold. One yes can cover the
  whole set, if the user has seen it all.
- **Never clobber.** Merge into a file that exists; skip a file that already does the job.
- Fill in what you can find, and ask for the rest. Leave no `<placeholder>` behind without saying so.

## 0. Already set up?

Check each piece in step 2's table, the git lines in step 2's **Git** and the board files in step 4: does it
exist, and does it hold what the template asks for? Compare by meaning, not wording.

Some pieces are optional, and a choice already made counts as done:

| Piece | Done when |
|---|---|
| `scripts/test`, `scripts/build` | project.md's **Commands** names the build and test commands, quiet or not |
| `board.json` | It exists, or project.md says the repo runs manual tests in its own tool |
| `actions.json` | It exists, or project.md's **Buttons** says there are none yet |
| `.gitattributes`'s `scripts/` lines | There are no `scripts/test` or `scripts/build` |
| A settings value the owner chose to keep | It is set at all |
| project.md's **Settings** | Always: a setting left out has its default |

- **Every piece is done:** say the repo is already set up, list what was checked, and stop. Write nothing.
- **Some are:** list what is done, then go through step 1 for what the missing pieces need, and offer only those.
- **None are:** carry on from step 1.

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
| `.claude/flow/project.md` | `templates/project.md`, filled in: the quiet commands, the risks found, the extra steps (how database changes are applied, where manual tests run, where how-to docs live), and the **Settings** at their defaults unless the user wants others | Add what is missing. A missing **Settings** section is optional: every setting then has its default |
| `docs/system.md` | `templates/system.md`, with the parts and areas found | Leave it, and add a **Where to look** table if it has none |
| `docs/backlog.md`, `docs/todo.md` | `templates/backlog.md`, `templates/todo.md` | Leave them |
| `.claude/flow/words.md` | `templates/words.md`, with a row for each word the user has used for a part of the repo that the code or docs name differently | Add the rows it lacks |
| `.claude/settings.json` | Merge `"env": { "CLAUDE_CODE_AUTO_COMPACT_WINDOW": "250000" }` and `"attribution": { "commit": "", "pr": "" }`, so no commit or pull request credits Claude. If `extraKnownMarketplaces` has the plugin's marketplace, set `"autoUpdate": true` on it, so every repo picks up new versions | Keep every other key. If a value is already set, ask before changing it |
| `.gitignore`, `.gitattributes` | The lines in **Git** below | Add only the lines it lacks, under a `# flow` comment |
| `scripts/test`, `scripts/build` | Only if the user wants them: see step 3 | Leave them |

The compact window makes a long session compact at 250k tokens instead of the model's much larger default,
so a session doesn't carry its whole history into every turn.

### Git

Claude Code doesn't ignore its own personal files, and flow's suggestions notepad belongs to the machine, not
the project, so `.gitignore` gets:

```
# flow
.claude/settings.local.json
.claude/flow/suggestions.md
```

and `.gitattributes`, so the shell scripts keep working when checked out on Windows:

```
# flow
*.sh text eol=lf
scripts/test text eol=lf
scripts/build text eol=lf
```

Leave out the `scripts/` lines when the repo has no quiet scripts. If any of these is already tracked, say so and
offer `git rm -r --cached` for it, which keeps it on disk; never delete the file itself. The git rules
themselves are CLAUDE.md's **Git** section.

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
- Say what `.claude/flow/words.md` is for: when Claude's word for something isn't theirs, they say so, and
  Claude adds a row and uses their word from then on.
- Suggest `/flow:board` to see every skill, agent and hook, and ask whether the repo has its own tool for
  manual tests. If not, write `.claude/flow/board/board.json` turning on `tests`.
- Ask what the manual tests' buttons will be, and fill in project.md's **Buttons**:
  - **The app has dev tools, or will:** they serve the buttons as the board's button server
    (`${CLAUDE_PLUGIN_ROOT}/board/CONTRACT.md`, **Button server**). Write `.claude/flow/board/actions.json` with
    its `server`: the URL that lists them, the status URL if it has one, and the command that starts it.
  - **Scripts will do:** each button is an `actions` entry in `actions.json`, its `command` a script.
  - **None yet:** leave the section saying so; `/flow:feature` adds them when a test first needs one.
- Copy `${CLAUDE_PLUGIN_ROOT}/templates/suggestions.md` to `.claude/flow/suggestions.md`, and say it is the
  place to note changes wanted in the plugin itself; `/flow:suggest` sends them to the plugin's repo.
- Suggest `/flow:feature` to plan the first feature.
