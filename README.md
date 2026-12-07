# flow

A Claude Code plugin for planning and building features across sessions.

## What it is

Each feature gets a folder of plain files under `docs/features/<name>/`, so work can stop in one session and
pick up in the next without losing its place. Every phase goes through the same five steps, with an agent that
scouts the code before the design and one that reviews it before the commit. Checks happen at two gates only,
before a commit and at the feature's final review, so nothing stops the work while a phase is being built.

| Part | Does | Runs |
|---|---|---|
| `/flow:init` | Sets a repo up: CLAUDE.md, `.claude/flow/project.md`, `docs/system.md`, backlog, todo, settings, quiet test scripts | Once per repo, when you ask |
| `/flow:feature` | Plans a feature with you, then builds it one phase per session | When you start or resume a feature |
| `/flow:step-away` | Before you go to bed or step out, asks everything the rest of a feature will need, then builds its phases one after another while you're away, and reports how long it ran and where things stand | When you're leaving and want a feature carried on |
| `/flow:board` | Opens the project board in the browser: every skill, agent and hook, and where each feature stands | When you ask |
| `/flow:suggest` | Notes a change you want in the plugin itself in `.claude/flow/suggestions.md`, and sends the notes to the plugin's repo as GitHub issues | When you ask, or when the session start says notes are waiting |
| `/flow:update` | Updates the plugin to its newest version and says what changed | When you ask |
| `flow:code-scout` | Finds the code a change should reuse and everything it could reach. Read-only | Before each phase that changes code is designed |
| `flow:phase-reviewer` | Looks for breaking changes, missing tests and code in the wrong shape. Read-only | Before a phase that changed code that runs is committed, and after a small change to a risk |
| `flow:release-check` | Looks at the whole branch for production: deploy order, stored data, settings, rolling back. Read-only | At a feature's final review, when the branch changes stored data, settings or parts deployed at different times |

No agent can start another agent, and each reports in under 500 words, so what comes back into a session stays
small however large the repo.
| SessionStart hook | Prints the branch's feature, its next step and what is open, and settings changed from their defaults; reports the last session's size; suggests `/flow:init` if the repo isn't set up | Every session start |

The hook needs `bash` and `python` (or `python3`) on the PATH. On Windows, `bash` is Git Bash.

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

Run `/flow:update`, or by hand:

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
| `.gitignore`, `.gitattributes` | Ignored: `.claude/settings.local.json` and the suggestions notepad. Shell scripts kept with LF endings |
| `.claude/flow/board/` | `board.json` with the Tests tab on, and `actions.json` for the test buttons |
| `scripts/test`, `scripts/build` | Only if you want them: quiet scripts that print the failures, the totals and the log's path |

CLAUDE.md's **Git** section sets the rules: a branch per feature, commits only on your yes, a pull request you
merge, no credit to Claude, and nothing committed but what the project needs: no secrets or personal files.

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
`skills/feature/writing.md`, and the review before each commit checks what the phase wrote for you against them.

## Working with it

Run `/flow:feature`, naming the feature or not. With none named it picks the one that matches the branch:
the part of the branch name after the slash, so `feat/leagues` is `docs/features/leagues/`.

A feature is planned first: goals, design, rules and phases in its README, with each decision you settle
logged with its reason. The plan ends with a "Built to last" review: what would force a rewrite later, and the
known limits. Then each phase, one per session, goes through five steps:

| Step | What happens |
|---|---|
| Designed | `flow:code-scout` reports what to reuse and what is affected; the design is set out and waits for your yes |
| Built | Code, its tests and the manual tests, on a `feat/<name>` branch. Only the tests the change touches run. Nothing stops the work for checks, and nothing is committed |
| Reviewed | Before the commit: the full suites pass and, if the phase changed code that runs, `flow:phase-reviewer` runs. Its checked findings go to `reviews.md`, get fixed or put off, and are ticked |
| Shipped | Committed with your yes. The next phase can start |
| Tested by hand | You run the manual tests and tick them, any time before the final review |

The first push opens the pull request as a draft. Once every phase is shipped, the **final review** runs once
and looks at the branch as a whole, for production. The agents it starts depend on what the branch touches:

| The branch… | Final review runs |
|---|---|
| Touches nothing in project.md's **Risks** | No agent: each phase was already reviewed |
| Changes stored data, settings or secrets a deploy needs, or parts deployed at different times | `flow:release-check` |
| Touches sign-in, permissions, payments, secrets, or outside input at a public entry point | `/security-review` as well |

Claude says which it will run and why, and you can add or drop one. Their findings go to `reviews.md` under
**Final review**, and get fixed or put off with your yes. Once every manual test is complete, every question and
piece of wording settled and the full suites pass, the pull request is marked ready for you to merge.

Nothing is built, migrated or committed without your yes, and a yes to the plan isn't a yes to a phase.

| File in `docs/features/<name>/` | Holds |
|---|---|
| `README.md` | The plan: goals, design, rules, references, phases as checkboxes |
| `progress.md` | Current phase, the next step, and a dated log. The entry point |
| `reviews.md` | `flow:phase-reviewer`'s findings, as checkboxes |
| `decisions.md` | Dated decisions, newest first, each with its reason |
| `manual-tests.json` | The manual tests |
| `wording-review.json` | Only for screens you asked to see the wording of, while wording review is on: that wording, waiting on you |
| `questions.json` | Every question Claude asks you, and your answers, whether given on the board or in chat |

The session start says what is open. Unticked review findings block a commit. Manual tests not complete, and
questions and wording not settled, block only the final review.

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
| **Settings** | Choices about how flow works here (below) |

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

## Settings

Under `## Settings` in `.claude/flow/project.md`, or on the board's Settings tab, which writes the same table. A
setting left out has its default. The session start prints those changed from their defaults.

| Setting | Default | Does |
|---|---|---|
| code-scout model | `sonnet` | The model `flow:code-scout` runs on: `sonnet`, `opus`, `haiku`, or `main` for the session's own |
| phase-reviewer model | `sonnet` | The same, for `flow:phase-reviewer` |
| release-check model | `main` | The same, for `flow:release-check`, which runs once per feature |
| code-scout on small phases | `skip` | `skip`: a small phase that touches no risk gets no scout run, and Claude searches the code itself. `run`: every phase that changes code gets one |
| Questions on the board | `all` | `all`: every question Claude asks goes in `questions.json`, so it shows on the board. `later only`: only those you'll answer there |
| Wording review | `on` | `off`: Claude puts no wording up for review, and nothing about wording is listed as open |
| Manual tests | `on` | `off`: Claude writes no manual tests, ticks each phase's **Tested by hand** as off, and none are listed as open |
| Commit phases | `ask` | `auto`: a phase that passes its review is committed and pushed without asking. Designs and database changes still wait for your yes |
| Low token mode | `off` | `on`: every agent runs on Sonnet, and Claude suggests `/model sonnet` for the session |
| Step away reach | `every phase left` | How far `/flow:step-away` goes: `every phase left`, or `this phase` for an hour away. You can still name another before you leave |
| Step away commits | `commit` | What `/flow:step-away` does with a phase that passes its review: `commit` (never pushed), `uncommitted`, or `commit and push` |

Low token mode is switched by hand. A plugin can't see how much of the usage limit is used (only the status line
is told), and can't change the session's model, so it can't switch at a mark such as 50% on its own.

## Session size

Each session start prints the last session's size: its requests, peak context and compactions, read from
Claude Code's own records of this folder's sessions. Past 450 requests or any compaction it warns: keep to one
phase per session. Nothing is written.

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
| Settings | Each setting from project.md, with a list to change it | Always |
| Tests | The manual tests, each with its buttons and a Complete toggle that sets `completedOn` | `board.json` |

A repo builds on it in `.claude/flow/board/`, never by changing the plugin:

| File | Does |
|---|---|
| `board.json` | `{ "tabs": ["tests"] }` |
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

- The session size comes from Claude Code's records on this machine, in the folder the session runs in. A
  session in another worktree, on another machine or in the cloud isn't seen.
- Only `scripts/last_session.py` knows the record format. If Claude Code changes it, fix it there.

## Developing the kit

From the repo root:

| Does | Run |
|---|---|
| Tests | `python -m unittest discover -s tests` |
| Check the manifests | `claude plugin validate .` |
| Try it in another repo without installing | `claude --plugin-dir <path to this repo>` |

Bump `version` in `.claude-plugin/plugin.json` with every change, however small: installs only update on a
new version.
