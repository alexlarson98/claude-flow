---
name: feature
description: Plan and build a feature in this project, from idea to shipped phases, with its own knowledge base under docs/features/. Use when the user wants to start, plan, resume or build a feature, or names one from docs/backlog.md.
---

# Develop a feature

Features are planned with the owner before anything is built, and each one keeps its own knowledge base so
work can stop and resume across sessions without losing its place. The folder and its file formats are in
[formats.md](formats.md); skeletons are in `${CLAUDE_PLUGIN_ROOT}/templates/feature/`.

Read `.claude/flow/project.md` once at the start. Its **Commands**, **Risks** and **Extra steps** add to the
steps below wherever they apply, and win where they disagree with this skill or formats.md. If it is missing,
ask the owner how to build and test, and suggest `/flow:init`.

## Rules

- **Nothing is built, migrated or committed without the owner's yes.** A yes to the plan is not a yes to
  a phase; each phase's design gets its own.
- **Check at the gates, not along the way.** While a phase is being built, run only the tests the change
  touches. The full suites and the code review come once, before the commit (step 6). Manual tests, questions
  and wording are settled by the final review (step 8). None of them stops the next phase.
- **Write in the owner's words**, by [writing.md](writing.md).
- **A question for the owner goes in chat** with its options and a recommendation. Once it's settled, record it
  in `decisions.md` with its reason. Put it in `questions.json` as well only when the owner will answer it
  later, on the board ([formats.md](formats.md#questionsjson)).
- Keep each fact in one home: how-to steps in the repo's own docs (linked from the README), reasons in
  `decisions.md`, and one line per session in `progress.md`'s log.
- **Tick a step the moment it is done**, and keep **Next step** current, in the formats in
  [formats.md](formats.md). The board reads them, so keep their shape.
- **One phase per session.** When a phase is shipped, bring the files up to date and tell the owner to start
  a new session for the next one.

## Resuming

With no feature named, use the one that matches the branch; if none does, list the features with their next
steps and ask which.

Read its `progress.md`, then only the README section its **Next step** needs. Carry on from the first phase
whose **Shipped** is unticked, at its first unticked step:

| First unticked step | Go to |
|---|---|
| Designed | 4 |
| Built | 5 |
| Reviewed | 6 |
| Shipped | 7 |

When every phase is shipped, go to 8. An unticked **Tested by hand** never holds up the next phase.

Open with the same lines every time: the feature and phase, the steps done, what happens next, and what is
open ([formats.md](formats.md#open-items)). The session-start status prints it; work it out from the files
when it is missing or stale. If the owner has answered anything on the board since, record it first.

## 1. Understand

1. Read the feature's epic in `docs/backlog.md`, and search `docs/todo.md` for related deferred items.
2. Read the code the feature touches before proposing anything. Note what is already built, and anything
   in the current model that would get in the way.
3. Ask the owner what they want it to achieve, if that is not already clear. Their goals become the
   README's **Goals**.

## 2. Plan

Write `docs/features/<name>/` from the templates:

- `README.md`: goals, design (parts and what each does), rules, phases as checkboxes, and **References**:
  outside facts the plan relies on, with their source, each marked checked or from memory. Each phase should
  leave the app working and be small enough to review, and has five steps beneath it: Designed, Built,
  Reviewed, Shipped, Tested by hand.
- `progress.md`: current phase, next step, dated log.
- `decisions.md`: dated, newest first.

Name the design's parts in the owner's words. A part that needs a new name gets one the owner agrees to, and
a row in `.claude/flow/words.md`.

Link it from its epic in `docs/backlog.md`. Then summarise the plan in chat and ask the decisions the owner has
to make, each with a recommendation.

## 3. Settle the plan with the owner

Loop until the owner is happy:

- Answer each question directly, then update the README so it reads as the current plan, not a history.
- When the owner's question shows a flaw in the plan, say so plainly and fix it.
- Record each settled point in `decisions.md`, and log each round in `progress.md`.

Before calling the plan ready, add a **Built to last** section:

- What in today's model would force a rewrite later? Fix it in an early phase rather than build on it.
- For each plan in the backlog, what would this feature need to change: nothing, an addition, or a
  rewrite? Put the answer in a table.
- Known limits: write them down rather than build for them.
- Question every new table, setting and part: does it resolve something, or only add moving parts?

## 4. Design the phase

Run the `flow:code-scout` agent with the phase's goal, unless the phase changes no code, and design around what
it finds. Then set out the design in chat: data and its shape, classes and their roles, tests, data changes,
docs, branch name, and what existing behaviour it affects. Wait for a yes.

## 5. Build the phase

Build without stopping for checks:

- Branch from the main branch, named `feat/<short-name>`. Leave unrelated local changes out of it.
- Follow CLAUDE.md's code style. Tests for every behaviour the phase adds.
- Run only the tests the change touches, with the quiet commands in project.md's **Commands**.
- Follow project.md's **Extra steps** for anything they cover, such as changes to a database.
- Write the phase's manual tests as you go (below).
- When the phase changes wording on a screen the owner has asked to see, add it to `wording-review.json`
  ([formats.md](formats.md#wording-reviewjson)). Other wording needs no entry.
- Do not commit.

### Manual tests

Add the phase's tests to `docs/features/<name>/manual-tests.json` ([formats.md](formats.md#manual-testsjson)),
for the owner to run any time before the final review. Assume nothing:

- Every test says exactly what to do and exactly what to see.
- A step the owner has to type is a command you have confirmed runs on this machine, in the owner's shell.
- If a test needs something changed or forced, use a button that exists, or add one where project.md's
  **Buttons** say ([formats.md](formats.md#buttons)). A repo with no buttons uses a script or tool instead.
- Put free tests first. A test that costs money says so.
- `notes` says what the tests can't cover and what a problem usually means.

A phase with nothing to test by hand ticks **Tested by hand** with the reason after it.

## 6. Review before the commit

1. Run the full test suites. Fix what fails.
2. If the phase changed code that runs, run the `flow:phase-reviewer` agent. Give it the phase's goal, its README
   section, and the list of changed files from `git status`. Skip it for docs, wording and test-only phases, and
   say so in the log.
3. Check each finding yourself, reading only the lines it cites, and drop the ones that are wrong.
4. Add the rest to `reviews.md` under a dated heading ([formats.md](formats.md#reviewsmd)), each in the owner's
   words. Fix them, run the tests that cover them, and tick them. One the owner agrees to put off is ticked
   with the reason after it, and goes in `docs/todo.md`. Ask the owner about any that change the agreed design.
5. If the phase wrote docs, tests or questions for the owner, read them once against
   [writing.md](writing.md).

Tick **Reviewed** once nothing in `reviews.md` is unticked and the full suites pass. Then report what changed,
the test results, what the review found, and anything not verified.

## 7. Ship the phase

- Ask to commit. Say what the deploy order is if the phase changes stored data.
- Once committed, push. The first push opens the feature's pull request as a draft; it stays a draft until the
  final review passes.
- Tick **Shipped**, and update `progress.md`: what was done, and the next step.
- Add anything deferred to `docs/todo.md`, and update any docs the phase changes.
- Tick the phase itself once all five of its steps are ticked, which may be after later phases ship.

Don't run `/code-review` on top of a phase that `flow:phase-reviewer` already reviewed, unless the owner asks.

## 8. Final review

Once per feature, when every phase is shipped, before the draft pull request is marked ready. Each phase was
reviewed before its commit; this looks at the branch as a whole, for production.

1. Decide which agents the branch needs, from `git diff --stat` against the main branch and project.md's
   **Risks**. Say which and why in one line each; the owner can add or drop one.

   | The branch… | Run, side by side |
   |---|---|
   | Touches nothing in **Risks** | No agent. The phases' reviews and the full suites are enough |
   | Changes stored data, settings or secrets a deploy needs, or parts deployed at different times | `flow:release-check`, with the feature's goal and the main branch's name |
   | Touches sign-in, permissions, payments, secrets, or input from outside at a public entry point | Claude Code's `/security-review` as well |

2. Check each finding, reading only the lines it cites. Add the rest to `reviews.md` under a dated
   **Final review** heading, fix them, and tick them. One the owner agrees to put off is ticked with the reason.
   Commit the fixes with the owner's yes.
3. Check that:
   - `bash "${CLAUDE_PLUGIN_ROOT}/scripts/session-status.sh" < /dev/null` says **Open: nothing**: no review
     finding unticked, every manual test complete, every question answered and recorded, every piece of wording
     answered and applied.
   - **Tested by hand** is ticked on every phase, and so is every phase.
   - The full suites pass on the branch as it will merge.

Then, with the owner's yes, mark the pull request ready, and tell them it is theirs to merge. Report which agents
ran, what they found, and what was put off.

## Small changes

A bug fix or wording change doesn't need a feature folder: change it, run the tests that cover it, report.
If it touches anything in project.md's **Risks**, run `flow:phase-reviewer` on it too.
