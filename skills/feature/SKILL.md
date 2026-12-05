---
name: feature
description: Plan and build a feature in this project, from idea to shipped phases, with its own knowledge base under docs/features/. Use when the user wants to start, plan, resume or build a feature, or names one from docs/backlog.md.
---

# Develop a feature

Features are planned with the owner before anything is built, and each one keeps its own knowledge base so
work can stop and resume across sessions without losing its place. The folder and its file formats are in
[formats.md](formats.md); skeletons are in
`${CLAUDE_PLUGIN_ROOT}/templates/feature/`.

Read `.claude/flow/project.md` once at the start. Its **Commands**, **Risks** and **Extra steps** add to the
steps below wherever they apply, and win where they disagree with this skill or formats.md. If it is missing, ask the owner how to build and test, and suggest
`/flow:init`.

## Rules

- **Nothing is built, migrated or committed without the owner's yes.** A yes to the plan is not a yes to
  a phase; each phase's design gets its own.
- **Write in the owner's words** ([writing.md](writing.md)): in chat, the docs, questions, findings and tests.
  Use `.claude/flow/words.md`, never a word from its **Not** column, and add a row the moment the owner's word
  and yours differ. No made-up labels; an id follows a description, never replaces it. Tables over prose.
- **Anything the owner has to settle goes to `questions.json` as well as chat**
  ([formats.md](formats.md#questionsjson)): a design choice, a finding that changes the plan, anything outside
  the agreed plan. Give it options and a recommendation. When the owner answers in chat, write the answer with
  `via: "chat"`. Wording keeps its own file.
- Record every settled question in `decisions.md` with its reason, the day it is settled, and set the
  question's `recordedOn`.
- Mark anything taken from memory rather than checked as unverified in `references/`.
- Keep each fact in one home: how-to steps in the repo's own docs (linked from the README), reasons in
  `decisions.md`, and one line per session in `progress.md`'s log.
- **Tick a step the moment it is done**, and keep **Next step** current, in the formats in
  [formats.md](formats.md). Tools may read them, so never change their shape.
- **One phase per session.** When a phase reaches a stopping point, bring the files up to date and tell the
  owner to start a new session for the next one.

## Resuming

With no feature named, use the one that matches the branch; if none does, list the features with their next
steps and ask which.

Read its `progress.md`, then only the README section its **Next step** needs. Find the phase's first unticked
step and carry on from there:

| First unticked step | Go to |
|---|---|
| Designed | 4 |
| Built | 5 |
| Reviewed | 6 |
| Tested by hand | 7 |
| Shipped | 8 |

Open with the same lines every time: the feature and phase, the steps done, what happens next, and an
**Open** line (see [formats.md](formats.md#open-items)): unticked review findings, incomplete manual tests,
questions unanswered or answered but not recorded, and wording unanswered or answered but not applied. The
plugin's session-start status prints it; work it out from the files when it is missing or stale. Answered
questions and wording come first, whatever the phase's step: record each question in `decisions.md`, and apply
the wording by step 5's rule.

## 1. Understand

1. Read the feature's epic in `docs/backlog.md`, and search `docs/todo.md` for related deferred items.
2. Read the code the feature touches before proposing anything. Note what is already built, and anything
   in the current model that would get in the way.
3. Ask the owner what they want it to achieve, if that is not already clear. Their goals become the
   README's **Goals**.

## 2. Plan

Write `docs/features/<name>/` from the templates:

- `README.md`: goals, design (parts and what each does), rules, phases as checkboxes. Each phase should
  leave the app working and be small enough to review, and has the five steps beneath it: Designed, Built,
  Reviewed, Tested by hand, Shipped.
- `progress.md`: current phase, next step, dated log.
- `decisions.md`: dated, newest first.
- `references/`: outside facts the plan relies on, with source and a verified box each.

Name the design's parts in the owner's words. A part that needs a new name gets one the owner agrees to, and
a row in `.claude/flow/words.md`.

Link it from its epic in `docs/backlog.md`. Then summarise the plan in chat and list the decisions the
owner has to make, each with a recommendation, and write them to `questions.json`.

## 3. Review with the owner

Loop until the owner is happy:

- Answer each question directly, then update the README so it reads as the current plan, not a history.
- When the owner's question shows a flaw in the plan, say so plainly and fix it.
- Each question you put to the owner goes in `questions.json` too. When they answer in chat, write it there
  with `via: "chat"`; either way, log the settled point in `decisions.md` and set the question's `recordedOn`.
- Log each round in `progress.md`.

Before calling the plan ready, do a **durability review** and add a "Built to last" section:

- What in today's model would force a rewrite later? Fix it in an early phase rather than build on it.
- For each plan in the backlog, what would this feature need to change: nothing, an addition, or a
  rewrite? Put the answer in a table.
- Known limits: write them down rather than build for them.
- Question every new table, setting and part: does it resolve something, or only add moving parts?

## 4. Design each phase

Run the `flow:code-scout` agent with the phase's goal, and design around what it finds. Then set out the
design in chat (and each choice it leaves the owner in `questions.json`, recorded once settled): data and its shape, classes and their roles, tests, data changes, docs, branch name, and what
existing behaviour it affects. Wait for a yes.

## 5. Build the phase

- Branch from the main branch, named `feat/<short-name>`. Leave unrelated local changes out of it.
- Follow CLAUDE.md's code style. Tests for every behaviour the phase adds.
- Build and test with the quiet commands in project.md's **Commands**.
- Follow project.md's **Extra steps** for anything they cover, such as changes to a database.
- Run the full test suites once at the end. A phase isn't built until they pass.
- Add every piece of wording the phase adds or changes to `docs/features/<name>/wording-review.json`
  ([formats.md](formats.md#wording-reviewjson)). Once the owner answers, apply it and set `appliedOn`. Never in
  a spreadsheet or Markdown table.
- Do not commit.

## 6. Review the phase

1. Run the `flow:phase-reviewer` agent with the phase's goal, its README section, and the files or commits it
   covers.
2. Check each finding in the code yourself. Drop the ones that are wrong.
3. Add the rest to `reviews.md` under a dated heading, as `- [ ] **Breaking change.** …`,
   `- [ ] **Missing test.** …` or `- [ ] **Structure.** …`. Rewrite each in the owner's words: what goes
   wrong for them, and when. The code names go after, for finding it.
4. Fix them, run the tests they affect, and tick them. Ask the owner about any that change the agreed design.
5. Check what the phase wrote for the owner against [writing.md](writing.md): its docs, questions, tests and
   wording notes. Fix any made-up label, code name used as a word, or word from the **Not** column.

Then report what changed, the test results, what the review found, and anything not verified.

## 7. Manual test plan

Add the phase's tests to `docs/features/<name>/manual-tests.json` ([formats.md](formats.md#manual-testsjson)).
Assume nothing:

- If a test needs something changed or forced, give it a button rather than hand edits, and name it in the
  test's `buttons`. Use one that exists if it fits; otherwise add one where project.md's **Buttons** say,
  meeting [formats.md](formats.md#buttons)'s standard. A repo with no buttons uses a script or tool instead.
- Every test says exactly what to do and exactly what to see.
- A step the owner has to type is a command you have confirmed runs on this machine, in the owner's shell.
- Put free tests first. A test that costs money says so.
- `notes` says what the tests can't cover and what a problem usually means.
- Once every test of the phase is complete and its wording is applied, tick "Tested by hand" in the README.

## 8. Close the phase

Ready to close when `bash "${CLAUDE_PLUGIN_ROOT}/scripts/session-status.sh" < /dev/null` says **Open: nothing**, and the full
suites have passed since the last change.

- Tick the phase once every step under it is ticked, and update `progress.md`: what was done, and the next step.
- Move the finished phase's log entries from `progress.md` to `history.md`.
- Add anything deferred to `docs/todo.md`.
- Update any docs the phase changes.
- Offer to commit, and say what the deploy order is if the phase changes stored data.

## Small changes

A bug fix or wording change doesn't need a feature folder: change it, run the tests that cover it, report.
If it touches anything in project.md's **Risks**, run `flow:phase-reviewer` on it too.
