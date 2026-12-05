---
name: ai-tune
description: Read the usage log's report, find what makes sessions here cost the most, and propose changes to CLAUDE.md, the skills, the agents or the hooks, each with its evidence. Use when the owner asks to tune the framework, or asks what sessions cost.
---

# Tune the framework

Proposes; never applies without the owner's yes.

## 1. Read the numbers

1. Run `bash "${CLAUDE_PLUGIN_ROOT}/scripts/python.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/summarise.py"`. Never read `docs/ai-usage/sessions/` yourself.
2. Read `docs/ai-usage/tuning.md`. For each change still marked **Open**, compare the sessions on its framework
   version with the ones before it, per request and per phase, not per session. Fill in its result, or leave it
   open if there are fewer than three sessions since.

What the numbers can't see:

- `filesRead` counts the Read tool and simple shell reads (`cat`, `head`, `tail`, `sed`, `Get-Content` naming a
  file). A glob, a path in a variable or a read inside a script isn't counted, so check a row in **Unused rows**
  before proposing to drop it. A shell command that prints several files shares its output between them evenly.
- An image's characters are its encoded size, far more than the tokens it costs. Judge images by count.
- Token counts are a cost signal, not a bill.
- Sessions logged before phase 1 have no framework version and share the `(none)` row.

## 2. Find the costs

Look for, largest cost first:

| Sign | Usually means |
|---|---|
| Long sessions holding most of the tokens | Sessions not split at stopping points. Every request re-reads the whole context |
| Tokens per request rising across versions | Something loads every turn that didn't before: CLAUDE.md, a hook, a skill |
| A file read again in the same session | Read whole when part was needed, or forgotten after a compaction |
| Many large images | Screenshots taken or read more than once |
| A **Where to look** row no session used | A row that costs every turn and saves nothing |

## 3. Propose

For each proposal give:

| | |
|---|---|
| Change | The file and what changes in it |
| Evidence | The numbers from the report |
| Expected | Which number should move, and which way |
| Belongs to | **The plugin**, which every repo gets, or **this repo** |

A proposal to add something to the plugin needs evidence that it helped here first. Prefer removing to adding.

Wait for the owner's yes on each one.

## 4. Record

For each change made, add an entry to `docs/ai-usage/tuning.md`, newest first. The framework version is the one
the next session will log: run `bash "${CLAUDE_PLUGIN_ROOT}/scripts/python.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/log_sessions.py" --framework-version`
after the change.
