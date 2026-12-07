# Changes

What each version changed, newest first. `/flow:update` reads this to say what a new version brings.

## 0.12.0

- **Manual tests off.** A new setting, `Manual tests: off`, for repos that don't test by hand: Claude writes no
  manual tests, ticks each phase's **Tested by hand** as off, and the session start and the board list none as
  open.
- **Commit phases: auto.** A phase that passes its review is committed and pushed without asking. A design and a
  database change still wait for your yes. `ask`, the default, keeps the old way.

## 0.11.0

- **`/flow:step-away`.** For when you go to bed or step out and want a feature carried on. Before you leave it
  settles everything the run will need: one scout run for every phase left, every design and question at once, a
  follow-up round for what your answers raise, how far to go, whether to commit, and that nothing will stall on a
  permission prompt. Only then does it say you can go. It builds and reviews the phases one at a time, each step a
  fresh agent, stops at the first phase that can't pass, and never pushes unless you said so. When you're back it
  says how long it ran, what each phase got, and what waits on you.
- **Two settings for it:** Step away reach (`every phase left` or `this phase`) and Step away commits (`commit`,
  `uncommitted` or `commit and push`).

## 0.10.0

- **Settings.** `.claude/flow/project.md` gets a `## Settings` table, and the board a Settings tab that changes
  it: which model each agent runs on, whether a small phase gets its own code-scout run, which questions go on
  the board, wording review on or off, and low token mode. A setting left out has its default. The session
  start prints those changed from their defaults.
- **Cheaper agents.** flow:code-scout and flow:phase-reviewer run on Sonnet unless the settings say otherwise.
  code-scout starts from the files and lines its brief names, reads no file of over 200 lines whole, and stops at
  400 words. A small phase skips it, and Claude searches the code itself.
- **Low token mode.** When on, every agent runs on Sonnet and Claude suggests `/model sonnet` for the session.
  It is turned on by hand; the plugin can't see how much of the usage limit is used.
- **Every question on the board.** Each question Claude asks is written to the feature's `questions.json` when
  it is asked, so it shows on the board even when answered in chat. `Questions on the board: later only` keeps
  the old way.
- **Wording review off.** With it off, Claude writes no wording for review, and the session start, the final
  review and the board leave wording out.
- **Suggestions get titles.** A line in `suggestions.md` is `- [ ] **Short title.** The sentence.`, and the
  title becomes the issue's. `/flow:suggest` finds the GitHub CLI in its usual install folders when it isn't on
  the PATH.
- **`/flow:update`** updates the plugin and says what changed.

## 0.9.0

- Checks happen at two gates only: the full suites and flow:phase-reviewer before a commit, and manual tests,
  questions and wording by the feature's final review. Steps are Designed, Built, Reviewed, Shipped, Tested by
  hand.
- The final review runs the new flow:release-check (deploy order, stored data, settings, rolling back) and
  `/security-review` only when the branch touches what they cover.
- No agent can start another, and each reports in under 500 words.
- The usage log, its report and `/flow:ai-tune` are gone. The session start still says how big the last session
  got.
- The board refreshes itself when a file it reads changes.

## 0.8.0

- Each repo keeps the owner's words in `.claude/flow/words.md`, printed at the session start, and Claude uses them.

## 0.7.0

- Manual tests show the buttons they need, from `actions.json` or the repo's own dev tools.
- CLAUDE.md gets a Git section; `/flow:init` adds flow's git ignores and stops when the repo is set up.

## Before 0.7.0

The board (0.4.0), its feature queue and look (0.5.0), and its To do, Changes, Not started and review tabs
(0.6.x). See the git history for more.
