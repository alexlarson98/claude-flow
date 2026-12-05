# Board API

What `scripts/board.py` serves and `board/index.html` reads. Every response is JSON unless said otherwise.
Each run makes a token. The page needs it as the query `?token=` (the server prints and opens
`http://127.0.0.1:<port>/?token=<token>`); without it `GET /` answers 403 with a short HTML page. Every `/api/*`
request, GET or POST, needs it as the header `X-Flow-Token` (`window.FLOW_TOKEN`, written into `index.html` when
served), and every `/repo-tab/*` request as the query `?token=`; without it they answer 403 `bad-token`.
Failures answer `{ "error": "<code>", "message": "<for the user>" }`
with a 4xx or 5xx status.

| Request | Answers |
|---|---|
| `GET /?token=<token>` | `board/index.html`, with `window.FLOW_TOKEN` set |
| `GET /api/meta` | `{ repo, branch, pluginVersion, tabs: [{ id, title, kind }] }`. `kind` is `builtin` or `repo`. Always `guide` and `features`, then the optional tabs `.claude/flow/board/board.json` turns on (`{ "tabs": ["tests", "review", "usage"] }`), then one per repo tab |
| `GET /api/guide` | `{ skills: [Part], agents: [Part], hooks: [{ event, command, does }], project: string or null }`. `Part` is `{ name, invoke, source, description, body }`: `invoke` is `/flow:feature` for a plugin skill, `/migrate` for a repo skill, `flow:code-scout` for a plugin agent; `source` is `plugin` or `repo`; `body` is the Markdown after the frontmatter. `project` is `.claude/flow/project.md` as Markdown |
| `GET /api/features` | `[{ name, currentPhase, nextStep, phases: [{ title, done, steps: [{ label, done }] }], open: { reviews, tests, wording } }]`, from `docs/features/*/` |
| `GET /api/tests` | `[{ feature, plan }]`: each `manual-tests.json` as it is |
| `POST /api/tests/complete` | Body `{ feature, id, done }`. Sets the test's `completedOn` to today, or removes it. Answers the updated plan |
| `GET /api/review` | `[{ feature, entries }]`: each `wording-review.json`'s entries |
| `POST /api/review/answer` | Body `{ feature, id, choice, text?, note? }`, `choice` one of `keep`, `suggestion`, `old`, `rewrite`. Sets the entry's `answer` to `{ choice, text?, note?, answeredOn }`. Answers the updated entries |
| `GET /api/usage` | `{ sessions, first, last, versions: [...], long: [...], longShare, files: [...], images: {...}, outsideRepo, unused: [...] }`, from the same functions as `summarise.py` |
| `GET /api/tab/<id>` | A repo tab: `{ id, title, format, content }`. `format` is `markdown` or `html`; for `html`, `content` is the URL `/repo-tab/<file>`, which the page shows in a frame with `?token=` added |
| `GET /repo-tab/<file>?token=<token>` | The file from `.claude/flow/board/`, nothing outside it |
| `GET /api/actions` | `[{ id, label, tab, confirm }]` from `.claude/flow/board/actions.json`, never the command |
| `POST /api/actions/<id>` | Runs that action's command from the repo root, 120 second limit. Answers `{ exitCode, output }`, the last 200 lines |

`.claude/flow/board/actions.json`: `{ "actions": [{ "id", "label", "command", "tab"?, "confirm"? }] }`. `tab` is the
tab the button shows on (default `guide`); `confirm` is a question asked before running.

Repo tabs: each `.md` or `.html` file in `.claude/flow/board/` is a tab, titled from its first `#` heading or
`<title>`, ordered by file name. A leading number such as `10-deploy.md` orders them and is dropped from the id.
An id a built-in tab or an earlier repo tab already has gets a suffix: `tests-2`, `tests-3`.

JSON files are written back with two-space indent, their field order kept, non-ASCII as is, and the file's
own line endings, so a diff shows only what changed.
