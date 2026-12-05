---
name: board
description: Open the project board in the browser - a guide to every skill, agent and hook, where each feature stands, and the repo's own tabs and buttons. Use when the owner asks for the board, the guide, or what the plugin can do.
---

# Open the board

1. Start the server as a background command, so it keeps running after this turn:
   `bash "${CLAUDE_PLUGIN_ROOT}/scripts/python.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/board.py"`.
   It picks a free port, prints `Board: http://127.0.0.1:<port>/?token=<token>` and opens the browser.
2. Read the command's output until that line appears, and give the owner the whole URL: the board refuses a
   visit without its token. If it prints `Python 3 is needed on the PATH for this.`, say that the board needs
   Python 3 on the PATH.
3. It runs until the session ends or the owner asks to stop it.

The board always shows **Guide**, **Features**, where each feature's page holds the questions and wording waiting
on the owner, to answer there, **To do** (open steps and `docs/todo.md`), **Changes** (uncommitted files and the branch's
commits) and **Not started** (`docs/backlog.md`'s epics with no feature yet). A repo turns on more in `.claude/flow/board/`:

| File | Does |
|---|---|
| `board.json` | `{ "tabs": ["tests", "usage"] }`, either or both: the features' manual tests and the usage report |
| `*.md` or `*.html` | A tab of the repo's own, titled from its first heading. A leading number orders them: `10-deploy.md` |
| `actions.json` | Buttons: `{ "actions": [{ "id", "label", "command", "tab", "confirm" }], "server": { "url", "status", "start" } }`. `command` runs from the repo root, up to two minutes; `tab` is where the button shows (default `guide`); `confirm` is a question asked first. `server` is the repo's button server, for test buttons with inputs (`board/CONTRACT.md`, **Button server**) |

When the owner asks for a tab or a button, add it there. Never change the plugin for one repo. A manual test
names its buttons in `buttons`, and they show beside it. If the server isn't answering, the page shows its `start`
command.
