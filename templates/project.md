# <Project> for the flow plugin

What `/flow:feature` and its agents need to know about this repo, beyond the
generic steps.

## Commands

| Does | Run |
|---|---|
| Build | `<quiet build command>` |
| Test | `<quiet test command>`, and how to run one suite |

<What the commands print, and anything that trips them up: a locked folder, a missing install step.>

Commands for the owner to type run in `<shell>` from the repo root.

## Risks

A change reaches `<the entry points: routes, screens, jobs, commands>` and `<the stored data>`. Check these as
well as the generic list; a small change that touches one gets `flow:phase-reviewer` too. A feature branch that
touches one gets more checks at its final review: `flow:release-check` for stored data, settings and deploy
order, and `/security-review` for sign-in, permissions, payments, secrets and outside input.

- **<Area>:** what going wrong looks like, and when.

## Buttons

The manual tests' buttons, which change or force what a test needs: `<the repo's dev tools, or scripts, or
none>`. Start them with `<start command>`; the board lists them from `.claude/flow/board/actions.json`.

- A new button goes in `<where the buttons' code lives>`, with a test that it exists.

## Extra steps

- **<Step>:** what to do, and when. For example: how a database change is applied, where manual tests are
  run, where how-to docs live.

## Settings

Change one here or on the board's Settings tab. A setting left out has its default; these are the defaults.

| Setting | Value |
|---|---|
| code-scout model | sonnet |
| phase-reviewer model | sonnet |
| release-check model | main |
| code-scout on small phases | skip |
| Questions on the board | all |
| Wording review | on |
| Manual tests | on |
| Commit phases | ask |
| Low token mode | off |
| Step away reach | every phase left |
| Step away commits | commit |
