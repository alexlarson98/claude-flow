# <Project> for the flow plugin

What `/flow:feature`, `flow:code-scout` and `flow:phase-reviewer` need to know about this repo, beyond the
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
well as the generic list; a small change that touches one gets `flow:phase-reviewer` too.

- **<Area>:** what going wrong looks like, and when.

## Extra steps

- **<Step>:** what to do, and when. For example: how a database change is applied, where manual tests are
  run, where how-to docs live.
