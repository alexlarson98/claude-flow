# Board API

What `scripts/board.py` serves and `board/index.html` reads. Every response is JSON unless said otherwise.
Each run makes a token. The page needs it as the query `?token=` (the server prints and opens
`http://127.0.0.1:<port>/?token=<token>`); without it `GET /` answers 403 with a short HTML page. Every `/api/*`
request, GET or POST, needs it as the header `X-Flow-Token` (`window.FLOW_TOKEN`, written into `index.html` when
served), and every `/repo-tab/*` request and every other file under `board/` as the query `?token=`; without it they
answer 403 `bad-token`. The one exception is `GET /fonts/<file>`, the files in `board/fonts/`, since `@font-face`
requests can't carry the token.
Failures answer `{ "error": "<code>", "message": "<for the user>" }`
with a 4xx or 5xx status.

| Request | Answers |
|---|---|
| `GET /?token=<token>` | `board/index.html`, with `window.FLOW_TOKEN` set |
| `GET /api/meta` | `{ repo, branch, pluginVersion, tabs: [{ id, title, kind }] }`. `kind` is `builtin` or `repo`. Always `guide`, `features`, `todo`, `changes` and `not-started`, then the optional tabs `.claude/flow/board/board.json` turns on (`{ "tabs": ["tests", "usage"] }`), then one per repo tab |
| `GET /api/guide` | `{ skills: [Part], agents: [Part], hooks: [{ event, command, does }], project: string or null }`. `Part` is `{ name, invoke, source, description, body }`: `invoke` is `/flow:feature` for a plugin skill, `/migrate` for a repo skill, `flow:code-scout` for a plugin agent; `source` is `plugin` or `repo`; `body` is the Markdown after the frontmatter. `project` is `.claude/flow/project.md` as Markdown |
| `GET /api/features` | `[Feature]`, from `docs/features/*/`, by folder name. See below |
| `GET /api/tests` | `[{ feature, plan }]`: each `manual-tests.json` as it is |
| `POST /api/tests/complete` | Body `{ feature, id, done }`. Sets the test's `completedOn` to today, or removes it. Answers the updated plan |
| `GET /api/review` | `[{ feature, entries }]`: each `wording-review.json`'s entries |
| `POST /api/review/answer` | Body `{ feature, id, choice, text?, note? }`, `choice` one of `keep`, `suggestion`, `old`, `rewrite`. Sets the entry's `answer` to `{ choice, text?, note?, answeredOn }`. Answers the updated entries. `400 bad-text` when `text` or `note` isn't a string |
| `GET /api/questions` | `[{ feature, questions }]`, which the Features tab shows in each feature's pane with `/api/review`'s wording: each `questions.json`'s questions, answered and recorded ones too |
| `POST /api/questions/answer` | Body `{ feature, id, choice, text?, note? }`, `choice` one of the question's option ids or `other`. Sets the question's `answer` to `{ choice, text?, note?, answeredOn, via: "board" }`; `text` only for `other`. Answers the updated questions. `400 bad-choice` for another choice, `400 missing-text` for `other` without text, `400 bad-text` when `text` or `note` isn't a string, `404 unknown-question`, `404 unknown-feature`, `404 no-file`, `409 already-recorded` once it has a `recordedOn` |
| `GET /api/todo` | `{ sections: [{ title, items: [{ title, detail }] }] }`: `docs/todo.md`'s unticked items at the margin under each `## ` heading, in file order. `title` is the item's bold text, else all of it, without a trailing `.` or `:`; `detail` the rest. Both keep their inline Markdown. A heading with nothing open is left out. No file is `{ sections: [] }` |
| `GET /api/changes` | `{ branch, base, uncommitted: [{ name, files: [{ path, change }] }], commits: [{ hash, date, message }] }`. `uncommitted` is `git status --porcelain --untracked-files=all` grouped by top folder (`Root` for files at the top), areas by name; `change` is `new`, `deleted` or `changed`, a rename showing its new path. `base` is the default branch's name without `origin/` (from `origin/HEAD`, else `origin/main`, `origin/master`, `main`, `master`); off it, `commits` are the branch's since it left `base`, up to 100. On it, or with no default branch, `base` is empty and `commits` the latest 12. git runs without the index lock and with a 10 second limit; outside a repo everything is empty |
| `GET /api/backlog` | `{ epics: [{ number, title, why, body }] }`: the rows of `docs/backlog.md`'s `## Order` table whose epic has no feature yet, that is no feature folder or README title matching the epic's title, or the folder its link points into. `why` keeps its inline Markdown; `body` is the Markdown under the `## ` heading the row links to (or `## <number>. <title>`), empty when there is none. No file is `{ epics: [] }` |
| `GET /api/usage` | `{ sessions, first, last, versions: [...], long: [...], longShare, files: [...], images: {...}, outsideRepo, unused: [...] }`, from the same functions as `summarise.py` |
| `GET /api/tab/<id>` | A repo tab: `{ id, title, format, content }`. `format` is `markdown` or `html`; for `html`, `content` is the URL `/repo-tab/<file>`, which the page shows in a frame with `?token=` added |
| `GET /repo-tab/<file>?token=<token>` | The file from `.claude/flow/board/`, nothing outside it |
| `GET /api/actions` | `[{ id, label, tab, confirm }]` from `.claude/flow/board/actions.json`, never the command |
| `POST /api/actions/<id>` | Runs that action's command from the repo root, 120 second limit. Answers `{ exitCode, output }`, the last 200 lines |

`Feature` is:

```
{ name, title, description, status, percent, updated, isBranch, currentPhase, nextStep,
  phases: [{ title, done, description, steps: [{ label, done, note }] }],
  open: { reviews, tests, wording, questions, waiting },
  reviews: [{ kind, text }],
  tests: [{ id, title, steps, expect, group }],
  questions: [Question],
  decisions: [{ date, title, by, items: [text] }] }
```

- `title` is README's `# ` heading, else the folder name; `description` its first paragraph after it, as plain text.
- `status` is `done` when every phase is ticked, `not-started` when no phase and no step is, else `in-progress`.
- `percent` averages the phases, a phase's share being 1 when ticked, else its ticked steps over its steps, else 0;
  rounded down, so 100 means every phase is done.
- `updated` is the newest date starting a list item (`- 2026-12-05:` or `- **2026-12-05:**`) or a `###` heading under progress.md's `## Log`, else the file's
  modified date (README's when there is no progress.md), as `YYYY-MM-DD`.
- `isBranch` is true when the branch name after its first slash is the feature's name.
- A phase's `description` is the text after its bold title; a step's `label` is its bold text or one of the five
  step names, and its `note` what follows, unwrapped from brackets. Both keep their inline Markdown.
- `reviews` are reviews.md's unticked findings: `kind` the bold text, `text` the rest.
- `tests` are manual-tests.json's tests with no `completedOn`, each with its group's title; empty when the file is
  missing or not valid JSON. They are listed whether or not the Tests tab is on.
- `open.wording` counts wording unanswered or not applied; `open.questions` the unanswered questions;
  `open.waiting` what waits on the owner: unanswered questions and unanswered wording.
- `questions` are questions.json's unanswered questions, oldest `asked` first, each as in the file
  (formats.md's `questions.json`); empty when the file is missing or not valid JSON.
- `decisions` are decisions.md's dated `## YYYY-MM-DD: Title (who)` headings in file order. `title` and `by` are
  empty or null when the heading has none. `items` are the list items under each, or its paragraphs when it has
  no list, with wrapped lines joined and inline Markdown kept. Text before the first dated heading is skipped.

`.claude/flow/board/actions.json`: `{ "actions": [{ "id", "label", "command", "tab"?, "confirm"? }] }`. `tab` is the
tab the button shows on (default `guide`); `confirm` is a question asked before running.

Repo tabs: each `.md` or `.html` file in `.claude/flow/board/` is a tab, titled from its first `#` heading or
`<title>`, ordered by file name. A leading number such as `10-deploy.md` orders them and is dropped from the id.
An id a built-in tab or an earlier repo tab already has, or `review` (a built-in tab until 0.6.1), gets a suffix: `tests-2`, `review-2`.

JSON files are written back with two-space indent, their field order kept, non-ASCII as is, and the file's
own line endings, so a diff shows only what changed.
