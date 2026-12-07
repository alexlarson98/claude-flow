---
name: step-away
description: Build the rest of a feature while the owner is away - for the night or for an hour. Asks everything the run will need before they leave, runs the phases one after another, and reports how long it ran and where things stand when they come back. Use when the owner says they are going to bed, stepping out or leaving for a while and wants a feature carried on without them.
---

# Step away

When the owner leaves, the work stops at the first question: a run that hits one at 1am sits idle until
morning. So this skill's main job is the handoff. It asks every question the remaining phases will raise
**before** the owner leaves, follow-ups included, settles how the run behaves, and only then says "you can go".

It follows `/flow:feature`'s rules ([SKILL.md](../feature/SKILL.md)), with the owner's answers collected up
front instead of along the way. Every phase still gets its own design and its own yes; the owner gives them all
before leaving. It is the one exception to **one phase per session**: each step of the run is a fresh agent
with a small context, so the session itself stays small.

Read `.claude/flow/project.md` once at the start, as `/flow:feature` does. Its **Settings** give two defaults
the handoff asks about:

| Setting | Default | Changes |
|---|---|---|
| `Step away reach` | `every phase left` | `this phase`: only the current phase, or the next one if the current is shipped. For an hour away, not a night |
| `Step away commits` | `commit` | What happens to a phase that passes its review: `commit` (no push), `uncommitted`, or `commit and push` |

## Before the owner leaves: the handoff

Work through these in order. Don't say "you can go" until every one is settled. If the owner asks "can I go?"
before then, the answer is "not yet", with what is left.

1. **Where things stand.** Read the feature's `progress.md`. List every phase left and the first unticked step
   of each. Check `git status`: is there half-built work? Is another session working on this feature or branch?
   If so, ask whether the run finishes that work, or waits for that session (and stops if it never finishes).
   Two sessions must never edit the same files.
2. **Scout once for every phase left.** One `flow:code-scout` run over all the phases in reach, not one per
   phase, briefed as `/flow:feature` step 4 says. Keep its notes: they go to each build step, so no build step
   searches again.
3. **Every design, every question, at once.** Set out each phase's design in chat. Put every question in
   `questions.json` with options and a recommendation, as `/flow:feature` requires. Include the ones most likely
   to come up mid-build: wording and names on new screens, colours, empty states, what old or archived data
   does, and anything that would need a database change.
4. **A follow-up round.** Read the answers as soon as the owner gives them, on the board or in chat. Answers
   often raise new questions: a choice that turns out to need a database change, a name the owner dislikes, a
   note that widens the design. Ask those straight away, in one quick round (one dialog with a few questions),
   before the owner is gone.
5. **How the run behaves.** Ask each, with a recommendation, starting from the settings:
   - When a phase passes its review: commit without pushing (recommended: one commit per phase can be looked
     at or undone alone), leave it uncommitted, or commit and push.
   - How far to go: every phase left, this phase only, or up to phase N.
   - A time limit, if any. The run starts no new phase once the limit is near.
   - Whether to finish another session's half-built work (item 1).
6. **The yeses.** A yes to each phase's design, recorded in `decisions.md`.
7. **Can it run unattended?** Check the permission mode lets the run's commands through without a prompt: the
   test commands, the type check or build, a local database change if any, `git add` and `git commit`, and `git
   push` if chosen. If a prompt would stall the run, say which and how to allow it, or suggest auto mode. Remind
   the owner to leave the window open and the machine awake.
8. **Nothing in the way.** A dev server holding a port the tests need, a database the tests would wipe, another
   session on the branch. Fix it, or settle now what the run does about it (see the run's rules).
9. **Write the plan down.** Every answer recorded (`recordedOn` in `questions.json`, and `decisions.md`). Each
   phase's settled design written under that phase in the README, so every fresh agent reads the same plan from
   the files, not from the chat. Any new or renamed word in `.claude/flow/words.md`. `progress.md`'s **Next
   step** says a run is under way and what it will do.
10. **Start, then say "you can go".** Note the start time (`date`), then launch the run. Tell the owner in a few
    lines: what it will do, in what order; what it will never do; that the report will be the first thing in
    chat and a line in `progress.md`; and that they can go.

## The run

Asking to step away counts as the owner opting in to multi-agent orchestration, so a Workflow script fits; a
chain of Agent calls from this session does the same job.

- **One step at a time, never in parallel.** For each phase in reach: build, then `flow:phase-reviewer`, then
  fix, the full suites, and the commit if chosen. These are `/flow:feature` steps 5 and 6, and the commit of
  step 7. Each step is a fresh agent that reads `progress.md` and only the README section it needs. Give each
  build step the scout's notes. Start `flow:phase-reviewer` with the model its setting gives it.
- **Tick steps as `/flow:feature` does**: Built, then Reviewed, each the moment it is done. **Shipped** means
  committed, so tick it only when the phase was committed. Manual tests are written as usual (unless **Manual
  tests** is off) and wait for the owner.
- **Stop at the first phase that can't pass.** If a phase can't get its full suites passing, it isn't
  committed, and nothing more is built on top of it. Write where it stands to `progress.md`.
- **Never change an agreed design.** A review finding that would change it is put off with the reason, added
  to `docs/todo.md`, and flagged in the report.
- **Never** push (unless the owner chose to), deploy, merge, or touch a live database. A database change is
  applied to the local database only; the commit message and `progress.md` give the deploy order.
- **A server the owner left running** that blocks a check is not a failure. Don't stop it; record that the
  check wasn't run.
- **Respect the time limit.** Before each phase, check the time (`date`); start no new phase once the limit is
  near.

## When the owner comes back: the report

Note the end time (`date`) when the run finishes. Then, as the first thing in chat, and as a log line in
`progress.md`:

- **How long it ran:** start, end and time taken, e.g. "Ran 3h 12m, 00:41 to 03:53". If the owner comes back
  much later, also how long the work has sat finished.
- **Each phase:** what was built; the test totals; what the review found and what was fixed; what was put off;
  committed or not.
- **Where it stopped, and why**, if it stopped early.
- **What needs the owner:** pushing; the deploy order for any database change; flagged findings; the manual
  tests waiting in `manual-tests.json`; the final review, once every phase is shipped.
- **The next step.**

Write it in the owner's words, by [writing.md](../feature/writing.md).
