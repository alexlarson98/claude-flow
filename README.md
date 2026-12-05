# flow

A Claude Code plugin for planning and building features across sessions, and for measuring what each
session costs.

## What it is

Each feature gets a folder of plain files under `docs/features/<name>/`, so work can stop in one session and
pick up in the next without losing its place. Every phase goes through the same five steps, with an agent that
scouts the code before the design and one that reviews it after the build. Each session is logged as counts,
and `/flow:ai-tune` reads that log to propose cheaper ways of working.

| Part | Does | Runs |
|---|---|---|
| `/flow:init` | Sets a repo up: CLAUDE.md, `.claude/flow/project.md`, `docs/system.md`, backlog, todo, settings, quiet test scripts | Once per repo, when you ask |
| `/flow:feature` | Plans a feature with you, then builds it one phase per session | When you start or resume a feature |
| `/flow:board` | Opens the project board in the browser: every skill, agent and hook, and where each feature stands | When you ask |
| `/flow:suggest` | Notes a change you want in the plugin itself in `.claude/flow/suggestions.md`, and sends the notes to the plugin's repo as GitHub issues | When you ask, or when the session start says notes are waiting |
| `/flow:ai-tune` | Reads the usage report and proposes changes to CLAUDE.md, skills, agents or hooks, each with its evidence | When you ask |
| `flow:code-scout` | Finds the code a change should reuse and everything it could reach. Read-only | Before each phase is designed |
| `flow:phase-reviewer` | Looks for breaking changes, missing tests and code in the wrong shape. Read-only | After each phase is built, and after a small change to a risk |
| SessionStart hook | Prints the branch's feature, its next step and its **Open** line; logs new sessions; reports the last one's size; suggests `/flow:init` if the repo isn't set up | Every session start |
| SessionEnd hook | Logs the session that ended | Every session end |
| `scripts/summarise.py` | Turns the log into a short report | Run by `/flow:ai-tune` |

The hooks need `bash` and `python` (or `python3`) on the PATH. On Windows, `bash` is Git Bash.

## Install

The repo is private, so the machine needs git access to GitHub, for example through `gh auth login`.

For yourself, inside Claude Code:

```
/plugin marketplace add alexlarson98/claude-flow
/plugin install flow@claude-flow
```

For a project, so teammates are prompted to install it when they open the repo:

```
claude plugin marketplace add alexlarson98/claude-flow --scope project
claude plugin install flow@claude-flow --scope project
```

This writes `extraKnownMarketplaces` and `enabledPlugins` into the repo's `.claude/settings.json`. Commit it.

Then add `"autoUpdate": true` to the `claude-flow` entry under `extraKnownMarketplaces` (`/flow:init` does
this). Third-party marketplaces don't update on their own otherwise. With it, Claude Code checks within ten
minutes of a session's first message, installs a new version and says "Plugin updated"; `/reload-plugins` loads
it at once, or the next session does. Every repo on the plugin then runs the same version.

## Update the plugin

1. `claude plugin marketplace update claude-flow`
2. `claude plugin update flow@claude-flow --scope project`
3. Restart Claude Code, or run `/reload-plugins`.

With `"autoUpdate": true` on the marketplace entry (above), none of this is needed: a new version arrives within
about ten minutes of a session's first message. The version is in `.claude-plugin/plugin.json`.

To change the plugin itself, don't edit its files in a repo: run `/flow:suggest`, which sends the change to the
plugin's repo as a GitHub issue.

## Set a repo up

Run `/flow:init`, in a new repo or an existing one. A plugin's own CLAUDE.md isn't loaded, so the standing
rules have to live in the repo's files, and this is what writes them. It reads what is there, shows each file
before writing it, and waits for your yes. It merges into files that exist and never overwrites them.

| File | Holds |
|---|---|
| `CLAUDE.md` | **Where to look**, how work gets done, code style, comments. An existing one gets only the sections and rows it lacks |
| `.claude/flow/project.md` | This repo's commands, risks and extra steps (below) |
| `docs/system.md` | The repo's parts and where their code lives |
| `docs/backlog.md`, `docs/todo.md` | Epics and their order; work put off until later |
| `.claude/flow/words.md` | Your words for things in this repo, which Claude uses with you (below) |
| `.claude/settings.json` | `CLAUDE_CODE_AUTO_COMPACT_WINDOW` at 250000, and empty commit and PR attribution |
| `.gitignore`, `.gitattributes` | Ignored: `.claude/settings.local.json`, the usage log (`docs/ai-usage/`), the suggestions notepad and `framework-paths`. Shell scripts kept with LF endings |
| `.claude/flow/board/` | `board.json` with the Tests tab on, and `actions.json` for the test buttons |
| `scripts/test`, `scripts/build` | Only if you want them: quiet scripts that print the failures, the totals and the log's path |

CLAUDE.md's **Git** section sets the rules: a branch per feature, commits only on your yes, a pull request you
merge, no credit to Claude, and nothing committed but what the project needs: no secrets, personal files or usage log.

Run it again at any time: it checks each piece, stops when everything is there, and otherwise offers only what
is missing. Until `.claude/flow/project.md` exists, the start-of-session hook suggests `/flow:init`.

## Our words

What makes Claude's writing hard to follow is usually not its length but its words: a label it made up, a class
name used as if it were a word, or its own name for something you call something else. So flow keeps your words
in `.claude/flow/words.md`:

| The owner says | Meaning | Not |
|---|---|---|
| dev tools | The local app with the test buttons | button server |

The session start prints it, and Claude uses your word and never one from **Not**. When Claude's word isn't
yours, say so: it adds the row and uses yours from then on. It adds rows itself when you ask what one of its
words means, or when you agree a name for a new part of a plan. The rules and examples are in
`skills/feature/writing.md`, and the phase review checks what each phase wrote against them.

## Working with it

Run `/flow:feature`, naming the feature or not. With none named it picks the one that matches the branch:
the part of the branch name after the slash, so `feat/leagues` is `docs/features/leagues/`.

A feature is planned first: goals, design, rules and phases in its README, with each decision you settle
logged with its reason. The plan ends with a "Built to last" review: what would force a rewrite later, and the
known limits. Then each phase, one per session, goes through five steps:

| Step | What happens |
|---|---|
| Designed | `flow:code-scout` reports what to reuse and what is affected; the design is set out and waits for your yes |
| Built | Code and tests on a `feat/<name>` branch. Wording goes to `wording-review.json`. Nothing is committed |
| Reviewed | `flow:phase-reviewer` runs; its checked findings go to `reviews.md`, get fixed and ticked |
| Tested by hand | Manual tests go to `manual-tests.json`, each saying exactly what to do and what to see |
| Shipped | The **Open** line says nothing, the suites pass, logs move to `history.md`, you're offered a commit |

Nothing is built, migrated or committed without your yes, and a yes to the plan isn't a yes to a phase.

| File in `docs/features/<name>/` | Holds |
|---|---|
| `README.md` | The plan: goals, design, rules, phases as checkboxes |
| `progress.md` | Current phase, the next step, and a dated log. The entry point |
| `history.md` | The log of finished phases |
| `reviews.md` | `flow:phase-reviewer`'s findings, as checkboxes |
| `decisions.md` | Dated decisions, newest first, each with its reason |
| `references/` | Outside facts the feature relies on, with source and whether checked |
| `manual-tests.json` | The manual tests |
| `wording-review.json` | Wording waiting on you |
| `questions.json` | Questions waiting on you, and your answers |

The **Open** line lists unticked review findings, manual tests with no `completedOn`, questions unanswered or
answered but not recorded in `decisions.md`, and wording unanswered or answered but not applied.

A bug fix or wording change needs no folder. If it touches a risk in project.md, `flow:phase-reviewer` runs
on it too.

## `.claude/flow/project.md`

What only fits this repo. The skill and both agents read it.

| Section | Holds |
|---|---|
| **Commands** | How to build and test, ideally the quiet scripts, how to run one suite, and the shell you type commands in |
| **Risks** | What a change can reach (routes, screens, jobs, stored data), and each area where going wrong is costly. The agents check these; a small change touching one gets a review |
| **Buttons** | Where the manual tests' buttons come from, how to start them, and where a new one goes |
| **Extra steps** | Anything the generic steps don't cover: how database changes are applied, where how-to docs live |

```markdown
## Commands

| Does | Run |
|---|---|
| Build | `bash scripts/build`, or `bash scripts/build api` for one |
| Test | `bash scripts/test`, or `bash scripts/test web` for one |

## Risks

- **Money:** a stake or payout lost, doubled or sent to the wrong wallet, including on retries.
- **The database:** a migration that loses data, or that the live code can't run against before the deploy.

## Extra steps

- **Migrations:** generate, check the order of the steps against existing data, then run `/migrate`.
```

## Measuring and tuning

| What | Where |
|---|---|
| The session log | `docs/ai-usage/sessions/`, one file per session: requests, tokens, peak context, compactions, files read, images. Counts and names only: never what was said, never a path outside the repo. Git-ignored: it stays on your machine |
| The last session's size | Printed at each start, with a warning past 450 requests or any compaction: keep to one phase per session |
| The report | `python scripts/summarise.py`, run by `/flow:ai-tune`, which never reads the raw log |
| Tuning history | `docs/ai-usage/tuning.md`: each change made, its framework version, and later whether it helped |

`/flow:ai-tune` proposes; you decide. Each proposal names the file, the evidence, the number it should move,
and whether it belongs in the plugin or this repo. It judges changes per request and per phase, not per
session.

Each session logs a **framework version**: a short hash of the plugin's version and the repo's `CLAUDE.md`,
`.claude/settings.json`, `.claude/skills`, `.claude/agents` and `.claude/flow`. Add other paths that shape a
session, one per line, to `.claude/flow/framework-paths`.

`python scripts/log_sessions.py --all` backfills sessions from other branches; `--all --refresh` logs every
session again after a new field.

## The board

`/flow:board` starts a small local server (Python, standard library, `127.0.0.1` only) and opens the board in
the browser. It runs until the session ends.

| Tab | Shows | On |
|---|---|---|
| Guide | Where to start, what runs each session and how to update the plugin, then every skill, agent and hook, from the plugin and the repo, read from their files each time, plus `project.md` | Always |
| Features | A queue of features, each marked with how much waits on you. A feature's page has its own tabs: **Overview** (next step and phases' steps), **Review** (what waits on you, then the code review findings), **Tests** when it has manual tests, and **Decisions**. Review holds questions, answered by picking an option or writing your own, and wording, with Keep, Use suggestion, Use old wording or Rewrite, each taking a note | Always |
| To do | Each feature's open steps, findings and what waits on you, then the unticked items of `docs/todo.md` under their headings | Always |
| Changes | The branch, its uncommitted files grouped by top folder, and its commits since it left the default branch | Always |
| Not started | The epics in `docs/backlog.md`'s **Order** table that have no feature folder yet | Always |
| Tests | The manual tests, each with its buttons and a Complete toggle that sets `completedOn` | `board.json` |
| Usage | The usage report from the session log | `board.json` |

A repo builds on it in `.claude/flow/board/`, never by changing the plugin:

| File | Does |
|---|---|
| `board.json` | `{ "tabs": ["tests", "usage"] }`, either or both |
| `*.md`, `*.html` | A tab of the repo's own, titled from its first heading. `10-deploy.md` sorts before `20-data.md`. An HTML tab is one self-contained file: the board serves it nothing else from the folder |
| `actions.json` | Buttons: `{ "actions": [{ "id": "seed", "label": "Seed LocalDB", "command": "bash scripts/seed", "tab": "guide", "confirm": "Wipe and reseed?" }] }`. A command runs from the repo root for up to two minutes, and its output shows under the button. Add `"server": { "url", "status", "start" }` for a button server |

### Test buttons

A manual test names the buttons it needs in its `buttons`, and they show beside it, ready to press. A button is a
command in `actions.json`, or comes from the repo's **button server**: its own dev tools, on this machine, answering
three requests.

| Request | Answers |
|---|---|
| `GET <url>` | The buttons: `[{ id, label, confirm?, inputs: [{ id, label, type, options? }] }]`, `type` one of `choice`, `number`, `text`, `datetime` |
| `POST <url>/<id>` | Presses one, with the inputs as `{ <input id>: value }`: `{ changes: [...] }`, or a 4xx `{ error, message }` |
| `GET <status>` | Optional. The app's state now, `{ items: [{ label, value }], buttons: [id] }`, shown above the tests |

```json
{ "server": { "url": "http://localhost:5199/api/test-actions",
              "status": "http://localhost:5199/api/test-actions/status",
              "start": "scripts\\dev-tools.cmd" } }
```

Any stack can serve this: a few routes in the app's own dev build is enough. What a button must do (local only,
safe twice, asks before throwing data away) is in [formats.md](skills/feature/formats.md#buttons). The board
keeps each input's last value, so a league picked once stays picked.

A repo with its own test tools leaves Tests off and keeps using those. Each run makes a token: the
link `/flow:board` prints carries it, and the page sends it with every request, so nothing without the link (another
site open in the browser, another program on the machine) can read the repo through the board, change files or run
buttons. The API is in [board/CONTRACT.md](board/CONTRACT.md); the file formats it reads are in
[skills/feature/formats.md](skills/feature/formats.md).

## Known limits

- Claude Code's records are local to the machine. Sessions on another machine or in the cloud aren't logged
  unless the hook runs there.
- SessionEnd hooks have a short time budget. A session not logged at its end is logged at the next start.
- Token counts are a cost signal, not a bill: they don't price each kind of token.
- `filesRead` counts the Read tool and simple shell reads. A glob, a path in a variable or a read inside a
  script isn't counted.
- Only the functions under "Claude Code's records" in `log_sessions.py` know the record format. If Claude Code
  changes it, fix them and rerun with `--all --refresh`.
- Few sessions make a small sample: early findings are hints.

## Developing the kit

From the repo root:

| Does | Run |
|---|---|
| Tests | `python -m unittest discover -s tests` |
| Check the manifests | `claude plugin validate .` |
| Try it in another repo without installing | `claude --plugin-dir <path to this repo>` |

Bump `version` in `.claude-plugin/plugin.json` with every change, however small: installs only update on a
new version, and the framework version only changes with it.
