"""Tests for board.py, feature_files.py and feature_status.py, against a made-up repo and a server on a free port."""

import http.client
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

SCRIPTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
sys.path.insert(0, SCRIPTS)
import board  # noqa: E402
import button_server  # noqa: E402
import feature_files  # noqa: E402
import feature_status  # noqa: E402

README = """# Leagues

Friends compete on [picks](../x.md) with **paper**
money.

More about it.

## Phases

- [x] **1. Leagues exist.** Create and join.
      - [x] Designed
      - [x] Built
      - [x] Reviewed
      - [x] Tested by hand (dropped by the owner)
      - [x] Shipped
- [ ] **2. The week runs itself.** What the phase adds,
      over two lines.
      - [x] Designed
      - [ ] **Built.** API first,
            then the screens.
      - [ ] Reviewed
      - [ ] Tested by hand
      - [ ] Shipped
- [ ] **3. Later**, with no steps yet.

## Notes

- [ ] not a phase
"""

PROGRESS = """# Progress

**Current phase:** 2, the week runs itself.

**Next step:** build the weekly job,
then its tests.

## Log

- 2026-12-05: planned.
"""

REVIEWS = "## 2026-12-05\n\n- [ ] **Missing test.** one\n- [x] **Structure.** two\n"

TESTS = {
    "setup": ["Start the app"],
    "groups": [{"title": "Phase 1", "tests": [
        {"id": "t1", "title": "Joins", "steps": ["Click `Join`"], "expect": "Joined", "buttons": []},
        {"id": "t2", "title": "Leaves – é", "steps": [], "expect": "Left", "buttons": [],
         "completedOn": "2026-12-01"},
    ]}],
    "notes": [],
}

WORDING = {"entries": [
    {"id": "w1", "screen": "Home", "place": "Title", "current": "Welcome", "files": ["a.ts"]},
    {"id": "w2", "screen": "Home", "place": "Button", "current": "Go", "files": ["a.ts"],
     "answer": {"choice": "Keep", "answeredOn": "2026-12-01"}},
]}

QUESTIONS = {"questions": [
    {"id": "Q2", "asked": "2026-12-04", "phase": "2", "question": "Which job?", "context": "Two ways.",
     "options": [{"id": "a", "label": "Timer", "detail": "Every 15 minutes"}, {"id": "b", "label": "Queue"}],
     "recommended": "a"},
    {"id": "Q1", "asked": "2026-12-01", "phase": "2", "question": "Name – é?", "context": "",
     "options": [{"id": "a", "label": "Leagues"}], "recommended": "a"},
    {"id": "Q3", "asked": "2026-12-01", "phase": "1", "question": "Answered", "context": "",
     "options": [{"id": "a", "label": "Yes"}], "recommended": "a",
     "answer": {"choice": "a", "answeredOn": "2026-12-02", "via": "chat"}},
    {"id": "Q4", "asked": "2026-11-30", "phase": "1", "question": "Recorded", "context": "",
     "options": [{"id": "a", "label": "Yes"}], "recommended": "a",
     "answer": {"choice": "a", "answeredOn": "2026-12-01", "via": "board"}, "recordedOn": "2026-12-01"},
]}

# The shapes real decisions.md files take: a preamble, `(owner)` or no one named, a date with no title, wrapped
# list items, paragraphs where an entry has no list, and a heading that is not a decision.
DECISIONS = """# Decisions

Newest first. A reversal is a new entry.

## 2026-12-05: League settings, phase 3 (owner)

- **S1. The commissioner can change the name** mid-league.
  Why: matchups are drawn at the start.
- **S2. Only the commissioner sees the form**, beside `Remove`.

## 2026-11-28: Templates keep `*ngIf` for now

Angular 21 converts them automatically. The owner kept
the new syntax out of this phase.

So the conversion was undone.

## 2026-11-23

* **Phases 4 and 5 become one.** The MVP needs odds.

## Open questions

- not a decision
"""

ACTIONS = {"actions": [
    {"id": "hello", "label": "Say hi", "command": "python -c \"print('hi')\"", "confirm": "Sure?"},
    {"id": "tests", "label": "Run tests", "command": "echo tests", "tab": "tests"},
]}


def write(root, relative, text, newline="\n"):
    path = os.path.join(root, relative)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline=newline) as f:
        f.write(text)


def as_json(content):
    return json.dumps(content, indent=2, ensure_ascii=False) + "\n"


def make_repo():
    root = tempfile.mkdtemp()
    subprocess.run(["git", "init", "-q", root], check=True)
    subprocess.run(["git", "-C", root, "symbolic-ref", "HEAD", "refs/heads/feat/leagues"], check=True)
    feature = "docs/features/leagues/"
    write(root, feature + "README.md", README)
    write(root, feature + "progress.md", PROGRESS)
    write(root, feature + "reviews.md", REVIEWS)
    write(root, feature + "manual-tests.json", as_json(TESTS), newline="\r\n")
    write(root, feature + "wording-review.json", as_json(WORDING))
    write(root, feature + "questions.json", as_json(QUESTIONS), newline="\r\n")
    write(root, feature + "decisions.md", DECISIONS)
    write(root, "docs/features/no-readme/progress.md", PROGRESS)
    write(root, ".claude/flow/project.md", "# Project\n\nCommands here.\n")
    write(root, ".claude/flow/board/board.json", json.dumps({"tabs": ["usage", "review", "tests", "nonsense"]}))
    write(root, ".claude/flow/board/actions.json", json.dumps(ACTIONS))
    write(root, ".claude/flow/board/20-notes.md", "Intro\n\n# Release notes\n\nText.\n")
    write(root, ".claude/flow/board/10-deploy.html", "<html><head><title>Deploy &amp; run</title></head></html>")
    write(root, ".claude/skills/migrate/SKILL.md", "---\nname: migrate\ndescription: \"Apply migrations.\"\n---\n\n# Migrate\n")
    write(root, ".claude/agents/helper.md", "---\nname: helper\ndescription: Helps.\n---\nBody.\n")
    write(root, ".claude/secret.txt", "secret")
    write(root, "docs/todo.md", TODO)
    write(root, "docs/backlog.md", BACKLOG)
    return root


class BoardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = make_repo()
        cls.server = board.BoardServer(cls.root)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.root, ignore_errors=True)

    def request(self, method, path, body=None, token=True, host=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.port, timeout=30)
        headers = {"Host": host or f"127.0.0.1:{self.server.port}"}
        if token:
            headers["X-Flow-Token"] = self.server.token
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        connection.request(method, path, body=data, headers=headers)
        response = connection.getresponse()
        raw = response.read()
        connection.close()
        is_json = response.getheader("Content-Type", "").startswith("application/json")
        return response.status, json.loads(raw) if is_json else raw

    def feature_file(self, name):
        return os.path.join(self.root, "docs", "features", "leagues", name)

    def test_meta_lists_the_builtin_tabs_then_the_chosen_optional_ones_then_the_repo_tabs(self):
        status, meta = self.request("GET", "/api/meta")

        self.assertEqual(status, 200)
        self.assertEqual(meta["branch"], "feat/leagues")
        self.assertEqual(meta["repo"], os.path.basename(self.root))
        self.assertRegex(meta["pluginVersion"], r"^\d+\.\d+\.\d+$")
        self.assertEqual([(tab["id"], tab["kind"]) for tab in meta["tabs"]], [
            ("guide", "builtin"), ("features", "builtin"), ("todo", "builtin"),
            ("changes", "builtin"), ("not-started", "builtin"), ("settings", "builtin"), ("tests", "builtin"),
            ("deploy", "repo"), ("notes", "repo")])
        self.assertEqual([tab["title"] for tab in meta["tabs"][2:6]], ["To do", "Changes", "Not started", "Settings"])
        self.assertEqual(meta["tabs"][7]["title"], "Deploy & run")
        self.assertEqual(meta["tabs"][8]["title"], "Release notes")

    def test_todo_changes_and_backlog_answer_with_the_token_only(self):
        for path in ("/api/todo", "/api/changes", "/api/backlog"):
            status, error = self.request("GET", path, token=False)
            self.assertEqual((status, error["error"]), (403, "bad-token"), path)

        _, todo = self.request("GET", "/api/todo")
        _, changes = self.request("GET", "/api/changes")
        _, backlog = self.request("GET", "/api/backlog")

        self.assertEqual([section["title"] for section in todo["sections"]], ["Azure", "Frontend (`web/`)"])
        self.assertEqual(changes["branch"], "feat/leagues")
        self.assertIn("docs", [area["name"] for area in changes["uncommitted"]])
        self.assertEqual([epic["title"] for epic in backlog["epics"]],
                         ["Odds pipeline", "Data collection", "Training bettor (paid)", "Dark mode"])

    def test_the_stamp_changes_when_a_file_the_board_reads_changes(self):
        status, error = self.request("GET", "/api/stamp", token=False)
        self.assertEqual((status, error["error"]), (403, "bad-token"))
        _, first = self.request("GET", "/api/stamp")
        _, again = self.request("GET", "/api/stamp")
        self.assertEqual(first, again)

        path = self.feature_file("progress.md")
        with open(path, encoding="utf-8") as f:
            original = f.read()
        try:
            with open(path, "a", encoding="utf-8") as f:
                f.write("\nOne more line.\n")
            _, changed = self.request("GET", "/api/stamp")
        finally:
            with open(path, "w", encoding="utf-8") as f:
                f.write(original)
        self.assertNotEqual(first["stamp"], changed["stamp"])

    def test_guide_lists_plugin_and_repo_parts_with_how_to_invoke_them(self):
        _, guide = self.request("GET", "/api/guide")

        skills = {skill["name"]: skill for skill in guide["skills"]}
        self.assertEqual(skills["feature"]["invoke"], "/flow:feature")
        self.assertEqual(skills["feature"]["source"], "plugin")
        self.assertEqual(skills["migrate"]["invoke"], "/migrate")
        self.assertEqual(skills["migrate"]["source"], "repo")
        self.assertEqual(skills["migrate"]["description"], "Apply migrations.")
        self.assertTrue(skills["migrate"]["body"].startswith("# Migrate"))

        agents = {agent["name"]: agent for agent in guide["agents"]}
        self.assertEqual(agents["code-scout"]["invoke"], "flow:code-scout")
        self.assertEqual(agents["helper"]["invoke"], "helper")

        self.assertEqual({hook["event"] for hook in guide["hooks"]}, {"SessionStart"})
        self.assertTrue(all(hook["does"] != hook["command"] for hook in guide["hooks"]))
        self.assertIn("Commands here.", guide["project"])

    def test_features_read_phases_steps_progress_and_open_counts(self):
        _, features = self.request("GET", "/api/features")

        self.assertEqual([feature["name"] for feature in features], ["leagues"])
        leagues = features[0]
        self.assertEqual(leagues["currentPhase"], "2, the week runs itself.")
        self.assertEqual(leagues["nextStep"], "build the weekly job, then its tests.")
        self.assertEqual([(phase["title"], phase["done"]) for phase in leagues["phases"]],
                         [("1. Leagues exist.", True), ("2. The week runs itself.", False), ("3. Later", False)])
        self.assertEqual(leagues["phases"][0]["steps"][3],
                         {"label": "Tested by hand", "done": True, "note": "dropped by the owner"})
        self.assertEqual([step["done"] for step in leagues["phases"][1]["steps"]],
                         [True, False, False, False, False])
        self.assertEqual(leagues["open"], {"reviews": 1, "tests": 1, "wording": 2, "questions": 2, "waiting": 3})

    def test_a_feature_reads_its_title_description_status_percent_date_and_branch(self):
        _, features = self.request("GET", "/api/features")

        leagues = features[0]
        self.assertEqual(leagues["title"], "Leagues")
        self.assertEqual(leagues["description"], "Friends compete on picks with paper money.")
        self.assertEqual(leagues["status"], "in-progress")
        self.assertEqual(leagues["percent"], 40)
        self.assertEqual(leagues["updated"], "2026-12-05")
        self.assertTrue(leagues["isBranch"])

    def test_phases_carry_their_description_and_steps_their_note(self):
        _, features = self.request("GET", "/api/features")

        first, second, third = features[0]["phases"]
        self.assertEqual(first["description"], "Create and join.")
        self.assertEqual(second["description"], "What the phase adds, over two lines.")
        self.assertEqual(second["steps"][1], {"label": "Built", "done": False, "note": "API first, then the screens."})
        self.assertEqual(second["steps"][0]["note"], "")
        self.assertEqual(third, {"title": "3. Later", "done": False, "description": "with no steps yet.", "steps": []})

    def test_a_feature_lists_its_unticked_findings_and_incomplete_tests(self):
        _, features = self.request("GET", "/api/features")

        leagues = features[0]
        self.assertEqual(leagues["reviews"], [{"kind": "Missing test", "text": "one"}])
        self.assertEqual(leagues["tests"], [{"id": "t1", "title": "Joins", "steps": ["Click `Join`"],
                                             "expect": "Joined", "buttons": [], "group": "Phase 1"}])

    def test_a_feature_lists_its_unanswered_questions_oldest_first_and_its_decisions(self):
        _, features = self.request("GET", "/api/features")

        leagues = features[0]
        self.assertEqual([question["id"] for question in leagues["questions"]], ["Q1", "Q2"])
        self.assertEqual(leagues["questions"][1], QUESTIONS["questions"][0])
        self.assertEqual([(decision["date"], decision["by"]) for decision in leagues["decisions"]],
                         [("2026-12-05", "owner"), ("2026-11-28", None), ("2026-11-23", None)])

    def test_questions_answer_with_every_feature_file(self):
        _, questions = self.request("GET", "/api/questions")

        self.assertEqual([item["feature"] for item in questions], ["leagues"])
        self.assertEqual([question["id"] for question in questions[0]["questions"]], ["Q2", "Q1", "Q3", "Q4"])

    def test_answering_a_question_changes_only_its_lines(self):
        path = self.feature_file("questions.json")
        with open(path, "rb") as f:
            before = f.read()
        try:
            status, questions = self.request("POST", "/api/questions/answer",
                                             {"feature": "leagues", "id": "Q1", "choice": "a", "note": "Fine"})
            with open(path, "rb") as f:
                after = f.read()
        finally:
            with open(path, "wb") as f:
                f.write(before)

        self.assertEqual(status, 200)
        answer = {"choice": "a", "note": "Fine", "answeredOn": date.today().isoformat(), "via": "board"}
        self.assertEqual(questions[1]["answer"], answer)
        expected = json.loads(json.dumps(QUESTIONS))
        expected["questions"][1]["answer"] = answer
        self.assertEqual(after, as_json(expected).replace("\n", "\r\n").encode("utf-8"))

    def test_other_takes_the_owners_text(self):
        path = self.feature_file("questions.json")
        with open(path, "rb") as f:
            before = f.read()
        try:
            status, questions = self.request("POST", "/api/questions/answer",
                                             {"feature": "leagues", "id": "Q2", "choice": "other", "text": "Both"})
        finally:
            with open(path, "wb") as f:
                f.write(before)

        self.assertEqual(status, 200)
        self.assertEqual(questions[0]["answer"],
                         {"choice": "other", "text": "Both", "answeredOn": date.today().isoformat(), "via": "board"})

    def test_a_question_answer_the_files_cannot_take_is_refused(self):
        refused = [
            ({"feature": "leagues", "id": "Q2", "choice": "other"}, 400, "missing-text"),
            ({"feature": "leagues", "id": "Q2", "choice": "other", "text": "  "}, 400, "missing-text"),
            ({"feature": "leagues", "id": "Q2", "choice": "a", "note": {"evil": 1}}, 400, "bad-text"),
            ({"feature": "leagues", "id": "Q2", "choice": "c"}, 400, "bad-choice"),
            ({"feature": "leagues", "id": "Q9", "choice": "a"}, 404, "unknown-question"),
            ({"feature": "nope", "id": "Q1", "choice": "a"}, 404, "unknown-feature"),
            ({"feature": "leagues", "id": "Q4", "choice": "a"}, 409, "already-recorded"),
        ]
        path = self.feature_file("questions.json")
        with open(path, "rb") as f:
            before = f.read()
        for body, expected_status, expected_error in refused:
            with self.subTest(body=body):
                status, error = self.request("POST", "/api/questions/answer", body)
                self.assertEqual((status, error["error"]), (expected_status, expected_error))
                self.assertTrue(error["message"])
        with open(path, "rb") as f:
            self.assertEqual(f.read(), before)

    def test_fonts_are_served_without_the_token_and_nothing_else_is(self):
        status, font = self.request("GET", "/fonts/rubik-variable.woff2", token=False)
        self.assertEqual(status, 200)
        self.assertTrue(font.startswith(b"wOF2"))

        status, _ = self.request("GET", "/fonts/../index.html", token=False)
        self.assertEqual(status, 404)
        status, _ = self.request("GET", "/fonts/..%2Findex.html", token=False)
        self.assertEqual(status, 404)
        status, error = self.request("GET", "/fonts.txt", token=False)
        self.assertEqual((status, error["error"]), (403, "bad-token"))

    def test_completing_a_test_changes_only_its_line(self):
        path = self.feature_file("manual-tests.json")
        with open(path, "rb") as f:
            before = f.read()

        status, plan = self.request("POST", "/api/tests/complete", {"feature": "leagues", "id": "t1", "done": True})
        with open(path, "rb") as f:
            completed = f.read()
        self.request("POST", "/api/tests/complete", {"feature": "leagues", "id": "t1", "done": False})
        with open(path, "rb") as f:
            undone = f.read()

        self.assertEqual(status, 200)
        today = date.today().isoformat()
        self.assertEqual(plan["groups"][0]["tests"][0]["completedOn"], today)
        added_line = f',\r\n          "completedOn": "{today}"'.encode()
        self.assertEqual(completed.count(added_line), 1)
        self.assertEqual(completed.replace(added_line, b""), before)
        self.assertEqual(undone, before)

    def test_answering_wording_saves_the_answer(self):
        path = self.feature_file("wording-review.json")
        with open(path, "rb") as f:
            before = f.read()
        try:
            status, entries = self.request("POST", "/api/review/answer", {"feature": "leagues", "id": "w1",
                                                                          "choice": "rewrite", "text": "Hi", "note": "n"})
            with open(path, encoding="utf-8") as f:
                saved = json.load(f)
        finally:
            with open(path, "wb") as f:
                f.write(before)

        self.assertEqual(status, 200)
        self.assertEqual(entries[0]["answer"],
                         {"choice": "Rewrite", "text": "Hi", "note": "n", "answeredOn": date.today().isoformat()})
        self.assertEqual(saved["entries"][0]["answer"]["choice"], "Rewrite")

        status, error = self.request("POST", "/api/review/answer", {"feature": "leagues", "id": "w1", "choice": "maybe"})
        self.assertEqual((status, error["error"]), (400, "bad-choice"))

    def test_a_rewrite_without_text_is_refused(self):
        status, error = self.request("POST", "/api/review/answer", {"feature": "leagues", "id": "w1", "choice": "rewrite"})

        self.assertEqual((status, error["error"]), (400, "missing-text"))

    def test_a_feature_name_that_leads_outside_the_features_is_unknown(self):
        status, error = self.request("POST", "/api/tests/complete", {"feature": "../..", "id": "t1", "done": True})

        self.assertEqual((status, error["error"]), (404, "unknown-feature"))

    def test_a_file_that_is_not_valid_json_is_left_alone(self):
        folder = os.path.join(self.root, "docs", "features", "broken")
        write(self.root, "docs/features/broken/README.md", README)
        write(self.root, "docs/features/broken/manual-tests.json", "{bad")
        try:
            status, error = self.request("POST", "/api/tests/complete", {"feature": "broken", "id": "t1", "done": True})
            with open(os.path.join(folder, "manual-tests.json"), encoding="utf-8") as f:
                after = f.read()
        finally:
            shutil.rmtree(folder, ignore_errors=True)

        self.assertEqual((status, error["error"]), (409, "invalid-json"))
        self.assertEqual(after, "{bad")

    def test_a_post_without_the_token_is_refused(self):
        status, error = self.request("POST", "/api/tests/complete", {"feature": "leagues", "id": "t1", "done": True},
                                     token=False)

        self.assertEqual(status, 403)
        self.assertEqual(error["error"], "bad-token")
        self.assertIn("message", error)

    def test_an_api_get_without_the_token_is_refused(self):
        status, error = self.request("GET", "/api/meta", token=False)

        self.assertEqual((status, error["error"]), (403, "bad-token"))

    def test_the_page_needs_the_token_in_its_link(self):
        status, page = self.request("GET", f"/?token={self.server.token}", token=False)
        self.assertEqual(status, 200)
        self.assertIn(f'window.FLOW_TOKEN="{self.server.token}"'.encode(), page)

        for path in ("/", "/index.html", "/?token=wrong", "/index.html?token="):
            with self.subTest(path=path):
                status, page = self.request("GET", path, token=False)
                self.assertEqual(status, 403)
                self.assertIn(b"Open the board from the link /flow:board printed.", page)
                self.assertNotIn(self.server.token.encode(), page)

    def test_a_request_for_another_host_is_refused(self):
        status, error = self.request("GET", "/api/meta", host=f"evil.example:{self.server.port}")

        self.assertEqual((status, error["error"]), (403, "bad-host"))

    def test_repo_tab_files_are_served_and_nothing_outside_the_folder(self):
        token = f"?token={self.server.token}"
        status, page = self.request("GET", "/repo-tab/10-deploy.html" + token)
        self.assertEqual(status, 200)
        self.assertIn(b"<title>", page)

        for path in ("/repo-tab/../secret.txt", "/repo-tab/..%2Fsecret.txt", "/repo-tab/..%5Csecret.txt"):
            with self.subTest(path=path):
                status, _ = self.request("GET", path + token)
                self.assertIn(status, (403, 404))
        status, _ = self.request("GET", "/repo-tab/actions.json" + token)
        self.assertEqual(status, 404)

        status, error = self.request("GET", "/repo-tab/10-deploy.html")
        self.assertEqual((status, error["error"]), (403, "bad-token"))

    def test_a_repo_tab_answers_markdown_or_a_frame_url(self):
        _, notes = self.request("GET", "/api/tab/notes")
        _, deploy = self.request("GET", "/api/tab/deploy")

        self.assertEqual(notes["format"], "markdown")
        self.assertIn("# Release notes", notes["content"])
        self.assertEqual(deploy, {"id": "deploy", "title": "Deploy & run", "format": "html",
                                  "content": "/repo-tab/10-deploy.html"})

    def test_actions_are_listed_without_their_commands_and_run(self):
        _, actions = self.request("GET", "/api/actions")
        self.assertEqual(actions, {"server": None, "actions": [
            {"id": "hello", "label": "Say hi", "tab": "guide", "confirm": "Sure?", "inputs": [], "source": "command"},
            {"id": "tests", "label": "Run tests", "tab": "tests", "confirm": None, "inputs": [], "source": "command"},
        ]})

        status, result = self.request("POST", "/api/actions/hello")
        self.assertEqual(status, 200)
        self.assertEqual(result, {"exitCode": 0, "output": "hi"})

    def test_an_action_past_the_limit_is_stopped(self):
        command = f'"{sys.executable}" -c "import time; time.sleep(30)"'
        with mock.patch.object(board, "ACTION_TIMEOUT", 1):
            result = board.run_command(command, self.root)

        self.assertIsNone(result["exitCode"])
        self.assertIn("Stopped after 1 seconds.", result["output"])

    def test_an_unknown_action_answers_404_with_the_error_shape(self):
        status, error = self.request("POST", "/api/actions/nope")

        self.assertEqual(status, 404)
        self.assertEqual(error["error"], "unknown-action")
        self.assertTrue(error["message"])

    def test_tests_and_review_answer_and_usage_is_gone(self):
        _, tests = self.request("GET", "/api/tests")
        _, review = self.request("GET", "/api/review")
        status, _ = self.request("GET", "/api/usage")

        self.assertEqual([item["feature"] for item in tests], ["leagues"])
        self.assertEqual(tests[0]["plan"]["setup"], ["Start the app"])
        self.assertEqual(review[0]["entries"][1]["id"], "w2")
        self.assertEqual(status, 404)


class BoardSettingsTests(unittest.TestCase):
    """The Settings tab, and wording review turned off, against a repo of their own."""

    @classmethod
    def setUpClass(cls):
        cls.root = make_repo()
        cls.server = board.BoardServer(cls.root)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.root, ignore_errors=True)

    def setUp(self):
        write(self.root, ".claude/flow/project.md", "# Project\r\n\r\nCommands here.\r\n", newline="")

    request = BoardTests.request

    def project_text(self):
        with open(os.path.join(self.root, ".claude", "flow", "project.md"), "rb") as f:
            return f.read().decode("utf-8")

    def test_every_setting_has_its_default_when_project_md_has_none(self):
        status, answer = self.request("GET", "/api/settings")

        self.assertEqual(status, 200)
        self.assertTrue(answer["project"])
        by_id = {setting["id"]: setting for setting in answer["settings"]}
        self.assertEqual(by_id["wording"]["value"], "on")
        self.assertEqual(by_id["scout-model"]["value"], "sonnet")
        self.assertEqual(by_id["release-model"]["options"], ["sonnet", "opus", "haiku", "main"])

    def test_a_change_writes_the_settings_table_in_the_files_own_line_endings(self):
        self.assertEqual(self.request("POST", "/api/settings", {"id": "wording", "value": "off"})[0], 200)
        self.assertEqual(self.request("POST", "/api/settings", {"id": "questions", "value": "later only"})[0], 200)
        status, answer = self.request("POST", "/api/settings", {"id": "wording", "value": "on"})

        by_id = {setting["id"]: setting["value"] for setting in answer["settings"]}
        self.assertEqual((by_id["wording"], by_id["questions"]), ("on", "later only"))
        text = self.project_text()
        self.assertIn("Commands here.\r\n\r\n## Settings\r\n", text)
        self.assertIn("| Setting | Value |\r\n|---|---|\r\n| Wording review | on |\r\n"
                      "| Questions on the board | later only |\r\n", text)
        self.assertNotIn("\r\r", text)
        self.assertEqual(text.count("Wording review"), 1)

    def test_a_setting_or_value_it_cannot_take_is_refused(self):
        self.assertEqual(self.request("POST", "/api/settings", {"id": "nope", "value": "on"})[1]["error"],
                         "unknown-setting")
        self.assertEqual(self.request("POST", "/api/settings", {"id": "wording", "value": "maybe"})[1]["error"],
                         "bad-value")
        self.assertNotIn("Settings", self.project_text())

    def test_wording_review_off_leaves_wording_out(self):
        features = self.request("GET", "/api/features")[1]
        leagues = [feature for feature in features if feature["name"] == "leagues"][0]
        self.assertGreater(leagues["open"]["wording"], 0)

        self.request("POST", "/api/settings", {"id": "wording", "value": "off"})

        features = self.request("GET", "/api/features")[1]
        leagues = [feature for feature in features if feature["name"] == "leagues"][0]
        self.assertEqual(leagues["open"]["wording"], 0)
        self.assertEqual(leagues["open"]["waiting"], leagues["open"]["questions"])
        self.assertEqual(self.request("GET", "/api/review")[1], [])

    def test_manual_tests_off_leaves_the_tests_out(self):
        features = self.request("GET", "/api/features")[1]
        leagues = [feature for feature in features if feature["name"] == "leagues"][0]
        self.assertGreater(leagues["open"]["tests"], 0)

        self.request("POST", "/api/settings", {"id": "manual-tests", "value": "off"})

        features = self.request("GET", "/api/features")[1]
        leagues = [feature for feature in features if feature["name"] == "leagues"][0]
        self.assertEqual((leagues["open"]["tests"], leagues["tests"]), (0, []))
        self.assertEqual(self.request("GET", "/api/tests")[1], [])


class FakeButtonServer(BaseHTTPRequestHandler):
    """A repo's button server: lists two buttons, reports the app's state, runs one and refuses the other."""
    received = []

    def log_message(self, format, *args):
        pass

    def reply(self, status, content):
        body = json.dumps(content).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/buttons":
            self.reply(200, [
                {"id": "FinishGame", "label": "Finish the game", "confirm": None, "inputs": [
                    {"id": "gameId", "label": "Game", "type": "choice", "options": [{"value": 7, "label": "Bears at Packers"}]},
                    {"id": "homeScore", "label": "Home", "type": "number"},
                    {"id": "odd", "label": "Odd", "type": "colour"}]},
                {"id": "EmptyDatabase", "label": "Start empty", "confirm": "Sure?"},
                {"label": "No id, so left out"}])
        elif self.path == "/state":
            self.reply(200, {"items": [{"label": "Clock", "value": "Tue 3:00 PM ET"}], "buttons": ["EmptyDatabase", 4]})
        else:
            self.reply(404, {"error": "not-found", "message": "Nothing here."})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeButtonServer.received.append((self.path, body))
        if self.path == "/buttons/FinishGame":
            self.reply(200, {"changes": ["Game 7 finished 21-14.", "2 bets settled."]})
        elif self.path == "/buttons/away":
            self.send_response(302)
            self.send_header("Location", "/buttons/FinishGame")
            self.send_header("Content-Length", "0")
            self.end_headers()
        else:
            self.reply(400, {"error": "test_action_refused", "message": "Pick a league first."})


class ButtonServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), FakeButtonServer)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root, True)
        FakeButtonServer.received = []

    def use_server(self, url, status=None, actions=()):
        server = {"url": url, "start": "scripts\\dev-tools.cmd"}
        if status:
            server["status"] = status
        write(self.root, ".claude/flow/board/actions.json", json.dumps({"actions": list(actions), "server": server}))

    def test_the_commands_list_without_calling_the_server(self):
        self.use_server("http://127.0.0.1:9/buttons", status="http://127.0.0.1:9/state",
                        actions=[{"id": "EmptyDatabase", "label": "Mine", "command": "echo"}])

        listed = board.action_list(self.root)

        self.assertEqual(listed["server"], {"start": "scripts\\dev-tools.cmd", "hasStatus": True, "error": None})
        self.assertEqual([(a["id"], a["source"]) for a in listed["actions"]], [("EmptyDatabase", "command")])

    def test_the_server_buttons_come_with_their_inputs_and_skip_a_command_id(self):
        self.use_server(self.base + "/buttons", actions=[{"id": "EmptyDatabase", "label": "Mine", "command": "echo"}])

        listed = board.server_button_list(self.root)

        self.assertTrue(listed["reachable"])
        self.assertEqual([b["id"] for b in listed["buttons"]], ["FinishGame"])
        self.assertEqual(listed["buttons"][0]["inputs"], [
            {"id": "gameId", "label": "Game", "type": "choice", "options": [{"value": 7, "label": "Bears at Packers"}]},
            {"id": "homeScore", "label": "Home", "type": "number", "options": []},
            {"id": "odd", "label": "Odd", "type": "text", "options": []}])

    def test_a_server_button_runs_with_its_inputs_and_shows_the_changes(self):
        self.use_server(self.base + "/buttons")

        result = board.run_action(self.root, "FinishGame", {"inputs": {"gameId": 7, "homeScore": 21}})

        self.assertEqual(result, {"exitCode": 0, "output": "Game 7 finished 21-14.\n2 bets settled."})
        self.assertEqual(FakeButtonServer.received, [("/buttons/FinishGame", {"gameId": 7, "homeScore": 21})])

    def test_a_refusal_shows_its_message(self):
        self.use_server(self.base + "/buttons")

        self.assertEqual(board.run_action(self.root, "AddTestPlayer", {}), {"exitCode": 1, "output": "Pick a league first."})

    def test_a_redirect_is_not_followed(self):
        self.use_server(self.base + "/buttons")

        result = board.run_action(self.root, "away", {})

        self.assertEqual(result["exitCode"], 1)
        self.assertEqual([path for path, _ in FakeButtonServer.received], ["/buttons/away"])

    def test_inputs_that_are_not_an_object_are_refused(self):
        self.use_server(self.base + "/buttons")

        with self.assertRaises(board.ApiError) as raised:
            board.run_action(self.root, "FinishGame", {"inputs": [1]})

        self.assertEqual(raised.exception.error, "bad-inputs")
        self.assertEqual(FakeButtonServer.received, [])

    def test_a_proxy_in_the_environment_is_not_used(self):
        self.use_server(self.base + "/buttons")

        with mock.patch.dict(os.environ, {"HTTP_PROXY": "http://127.0.0.1:9", "http_proxy": "http://127.0.0.1:9"}):
            result = board.run_action(self.root, "FinishGame", {"inputs": {}})

        self.assertEqual(result["exitCode"], 0)

    def test_a_server_that_is_down_is_reported_not_raised(self):
        self.use_server("http://127.0.0.1:9/buttons", status="http://127.0.0.1:9/state")

        with self.assertRaises(board.ApiError) as raised:
            board.run_action(self.root, "FinishGame", {})

        self.assertEqual(board.server_button_list(self.root), {"buttons": [], "reachable": False})
        self.assertEqual(board.server_status(self.root), {"items": [], "buttons": [], "reachable": False})
        self.assertEqual(raised.exception.error, "server-unreachable")

    def test_a_server_that_speaks_no_http_is_unreachable(self):
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        self.addCleanup(listener.close)

        def answer_garbage():
            connection, _ = listener.accept()
            connection.recv(4096)
            connection.sendall(b"garbage\r\n")
            connection.close()

        threading.Thread(target=answer_garbage, daemon=True).start()
        self.use_server(f"http://127.0.0.1:{listener.getsockname()[1]}/buttons")

        self.assertEqual(board.server_button_list(self.root), {"buttons": [], "reachable": False})

    def test_the_state_lists_its_items_and_buttons(self):
        self.use_server(self.base + "/buttons", status=self.base + "/state")

        self.assertEqual(board.server_status(self.root), {
            "items": [{"label": "Clock", "value": "Tue 3:00 PM ET"}], "buttons": ["EmptyDatabase"], "reachable": True})

    def test_only_a_local_server_is_called(self):
        for url in ("https://localhost/buttons", "http://example.com/buttons", "http://localhost.example.com/b",
                    "http://evil@example.com/b", "http://localhost:5199@evil.com/b", "http://[::1]@evil.com/b",
                    "http://localhost@localhost/b", "http://[::1", "http://localhost:port/b"):
            self.use_server(url)
            with self.assertRaises(board.ApiError) as raised:
                board.server_button_list(self.root)
            self.assertEqual(raised.exception.error, "bad-server-url", url)

    def test_a_bad_server_url_leaves_the_commands_listed(self):
        self.use_server("http://example.com/buttons", actions=[{"id": "seed", "label": "Seed", "command": "echo"}])

        listed = board.action_list(self.root)

        self.assertEqual([a["id"] for a in listed["actions"]], ["seed"])
        self.assertIn("http://localhost", listed["server"]["error"])

    def test_the_local_hosts_in_any_case_are_allowed(self):
        for url in ("http://[::1]:5199/b", "HTTP://LOCALHOST:5199/b", "http://127.0.0.1/b"):
            self.assertEqual(button_server.local_url(url, "url"), url)

    def test_the_board_needs_its_token_for_the_state_and_passes_the_inputs_on(self):
        self.use_server(self.base + "/buttons", status=self.base + "/state")
        server = board.BoardServer(self.root)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        def call(method, path, body=None, token=True):
            connection = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=30)
            headers = {"Host": f"127.0.0.1:{server.server_address[1]}", "Content-Type": "application/json"}
            if token:
                headers["X-Flow-Token"] = server.token
            connection.request(method, path, body=None if body is None else json.dumps(body), headers=headers)
            response = connection.getresponse()
            content = json.loads(response.read() or b"null")
            connection.close()
            return response.status, content

        self.assertEqual(call("GET", "/api/state", token=False)[0], 403)
        self.assertEqual(call("GET", "/api/state")[1]["reachable"], True)
        status, result = call("POST", "/api/actions/FinishGame", {"inputs": {"gameId": 7}})

        self.assertEqual((status, result["exitCode"]), (200, 0))
        self.assertEqual(FakeButtonServer.received, [("/buttons/FinishGame", {"gameId": 7})])


class MetaWithoutBoardFileTests(unittest.TestCase):
    def test_the_builtin_tabs_are_on_without_a_board_json(self):
        root = tempfile.mkdtemp()
        try:
            subprocess.run(["git", "init", "-q", root], check=True)
            tabs = [(tab["id"], tab["title"]) for tab in board.meta(root)["tabs"]]
        finally:
            shutil.rmtree(root, ignore_errors=True)

        self.assertEqual(tabs, [("guide", "Guide"), ("features", "Features"), ("todo", "To do"), ("changes", "Changes"),
                                ("not-started", "Not started"), ("settings", "Settings")])


class TokenInjectionTests(unittest.TestCase):
    def test_the_token_goes_before_the_end_of_head(self):
        original = board.BOARD_FOLDER
        folder = tempfile.mkdtemp()
        try:
            write(folder, "index.html", "<html><head><title>x</title></HEAD><body></body></html>")
            board.BOARD_FOLDER = folder
            page = board.board_page("tok")
        finally:
            board.BOARD_FOLDER = original
            shutil.rmtree(folder, ignore_errors=True)

        self.assertIn('<title>x</title><script>window.FLOW_TOKEN="tok"</script></HEAD>', page)


class RepoTabIdTests(unittest.TestCase):
    def test_an_id_a_builtin_or_earlier_tab_has_gets_a_suffix(self):
        root = tempfile.mkdtemp()
        try:
            write(root, ".claude/flow/board/10-tests.md", "# First\n")
            write(root, ".claude/flow/board/20-tests.html", "<title>Second</title>")
            write(root, ".claude/flow/board/30-guide.md", "# Third\n")
            write(root, ".claude/flow/board/notes.md", "# Fourth\n")
            write(root, ".claude/flow/board/review.md", "# Fifth\n")

            ids = [(tab["id"], tab["file"]) for tab in board.repo_tabs(root)]
            second = board.repo_tab(root, "tests-3")
        finally:
            shutil.rmtree(root, ignore_errors=True)

        self.assertEqual(ids, [("tests-2", "10-tests.md"), ("tests-3", "20-tests.html"), ("guide-2", "30-guide.md"),
                               ("notes", "notes.md"), ("review-2", "review.md")])
        self.assertEqual((second["title"], second["content"]), ("Second", "/repo-tab/20-tests.html"))


class FeatureReaderTests(unittest.TestCase):
    def test_a_readme_without_a_title_has_no_title_or_description(self):
        self.assertIsNone(feature_files.readme_title("Text\n"))
        self.assertEqual(feature_files.readme_description("Text\n"), "")

    def test_a_feature_without_a_title_takes_its_folder_name_and_the_file_date(self):
        root = tempfile.mkdtemp()
        try:
            write(root, "docs/features/plain/README.md", "No title.\n\n## Phases\n\n- [ ] One\n")
            write(root, "docs/features/plain/progress.md", "# Progress\n\n## Log\n\nNothing dated.\n")
            os.utime(os.path.join(root, "docs/features/plain/progress.md"), (1795000000, 1795000000))
            feature = board.feature_summary(root, "plain", "main")
        finally:
            shutil.rmtree(root, ignore_errors=True)

        self.assertEqual(feature["title"], "plain")
        self.assertEqual(feature["updated"], date.fromtimestamp(1795000000).isoformat())
        self.assertEqual(feature["status"], "not-started")
        self.assertFalse(feature["isBranch"])
        self.assertEqual(feature["tests"], [])
        self.assertEqual(feature["phases"], [{"title": "One", "done": False, "description": "", "steps": []}])

    def test_status_is_done_only_when_every_phase_is(self):
        def phase(done, steps=()):
            return {"done": done, "steps": [{"done": step} for step in steps]}

        self.assertEqual(feature_files.feature_status([phase(True), phase(True)]), "done")
        self.assertEqual(feature_files.feature_status([phase(True), phase(False)]), "in-progress")
        self.assertEqual(feature_files.feature_status([phase(False, [True, False])]), "in-progress")
        self.assertEqual(feature_files.feature_status([phase(False, [False])]), "not-started")
        self.assertEqual(feature_files.feature_status([]), "not-started")

    def test_the_newest_log_date_counts_in_any_of_the_log_styles(self):
        progress = ("**Next step:** 2027-01-01 is not in the log.\n\n## Log\n\n### 2026-11-24\n\n"
                    "- **2026-11-30:** bold.\n- 2026-11-28: plain.\n\n## Later\n\n- 2026-12-31: not the log.\n")
        self.assertEqual(feature_files.last_logged(progress), "2026-11-30")
        self.assertIsNone(feature_files.last_logged("# Progress\n"))

    def test_decisions_read_each_dated_heading_with_its_items(self):
        decisions = feature_files.parse_decisions(DECISIONS)

        self.assertEqual(decisions, [
            {"date": "2026-12-05", "title": "League settings, phase 3", "by": "owner", "items": [
                "**S1. The commissioner can change the name** mid-league. Why: matchups are drawn at the start.",
                "**S2. Only the commissioner sees the form**, beside `Remove`."]},
            {"date": "2026-11-28", "title": "Templates keep `*ngIf` for now", "by": None, "items": [
                "Angular 21 converts them automatically. The owner kept the new syntax out of this phase.",
                "So the conversion was undone."]},
            {"date": "2026-11-23", "title": "", "by": None, "items": [
                "**Phases 4 and 5 become one.** The MVP needs odds."]},
        ])
        self.assertEqual(feature_files.parse_decisions("# Decisions\n\nNothing yet.\n"), [])

    def test_a_finding_without_a_bold_kind_keeps_its_text(self):
        reviews = "- [ ] plain finding\n  carried on.\n- [x] **Done.** gone\n"
        self.assertEqual(feature_files.open_findings(reviews), [{"kind": "", "text": "plain finding carried on."}])


class ByteOrderMarkTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.path = os.path.join(self.folder, "manual-tests.json")
        with open(self.path, "wb") as f:
            f.write(feature_files.BOM + as_json(TESTS).encode("utf-8"))

    def tearDown(self):
        shutil.rmtree(self.folder, ignore_errors=True)

    def test_a_file_with_a_bom_reads(self):
        self.assertEqual(feature_status.read_json(self.path), TESTS)
        self.assertEqual(feature_status.open_counts(self.folder)["tests"], 1)

    def test_writing_keeps_the_bom(self):
        feature_files.complete_test(self.path, "t1", True)

        with open(self.path, "rb") as f:
            raw = f.read()
        self.assertTrue(raw.startswith(feature_files.BOM))
        self.assertFalse(raw[3:].startswith(feature_files.BOM))
        self.assertEqual(json.loads(raw.decode("utf-8-sig"))["groups"][0]["tests"][0]["completedOn"],
                         date.today().isoformat())


    def test_answering_a_question_keeps_the_bom(self):
        path = os.path.join(self.folder, "questions.json")
        with open(path, "wb") as f:
            f.write(feature_files.BOM + as_json(QUESTIONS).encode("utf-8"))

        feature_files.answer_question(path, "Q2", "b", via="chat")

        with open(path, "rb") as f:
            raw = f.read()
        self.assertTrue(raw.startswith(feature_files.BOM))
        answer = json.loads(raw.decode("utf-8-sig"))["questions"][0]["answer"]
        self.assertEqual(answer, {"choice": "b", "answeredOn": date.today().isoformat(), "via": "chat"})


class SessionStatusTests(unittest.TestCase):
    """The start-of-session status reads the Open line from feature_status.py; its wording must not drift."""

    def run_status(self, root, branch):
        subprocess.run(["git", "-C", root, "symbolic-ref", "HEAD", f"refs/heads/{branch}"], check=True)
        env = dict(os.environ, CLAUDE_PROJECT_DIR=root, CLAUDE_CONFIG_DIR=os.path.join(root, "no-config"))
        result = subprocess.run([shutil.which("bash"), os.path.join(SCRIPTS, "session-status.sh")], env=env, capture_output=True,
                                text=True, stdin=subprocess.DEVNULL)
        return result.stdout

    @unittest.skipUnless(shutil.which("bash"), "needs bash")
    def test_the_status_prints_the_same_open_line(self):
        root = make_repo()
        try:
            write(root, "docs/features/broken/README.md", README)
            write(root, "docs/features/broken/progress.md", PROGRESS)
            write(root, "docs/features/broken/manual-tests.json", "{bad")
            write(root, "docs/features/broken/wording-review.json", "{bad")
            write(root, "docs/features/broken/questions.json", "{bad")

            leagues = self.run_status(root, "feat/leagues")
            broken = self.run_status(root, "feat/broken")
        finally:
            shutil.rmtree(root, ignore_errors=True)

        self.assertIn("Branch: feat/leagues\nFeature status, from docs/features/leagues/progress.md:\n"
                      "**Current phase:** 2, the week runs itself.\n\n", leagues)
        self.assertIn("\nOpen before a commit: 1 review findings unticked\n"
                      "Open before the final review: manual tests not complete: t1; "
                      "questions waiting on the owner: Q2, Q1; questions answered, not recorded: Q3; "
                      "wording waiting on the owner: w1; wording answered, not applied yet: w2\n", leagues)
        self.assertIn("\nOpen before the final review: manual-tests.json is not valid JSON; questions.json is not valid JSON; "
                      "wording-review.json is not valid JSON\n", broken)

    def test_wording_left_out_is_not_open(self):
        folder = tempfile.mkdtemp()
        try:
            write(folder, "wording-review.json", as_json(WORDING))
            self.assertEqual(feature_status.open_counts(folder, wording=False)["wording"], 0)
            self.assertEqual(feature_status.open_line(folder, wording=False),
                             "Open: nothing (reviews, manual tests, questions).")
            self.assertIn("wording waiting on the owner", feature_status.open_line(folder))
        finally:
            shutil.rmtree(folder, ignore_errors=True)

    def test_manual_tests_left_out_are_not_open(self):
        folder = tempfile.mkdtemp()
        try:
            write(folder, "manual-tests.json", "{bad")
            self.assertEqual(feature_status.open_counts(folder, tests=False)["tests"], 0)
            self.assertEqual(feature_status.open_line(folder, tests=False),
                             "Open: nothing (reviews, questions, wording).")
            self.assertIn("manual-tests.json is not valid JSON", feature_status.open_line(folder))
        finally:
            shutil.rmtree(folder, ignore_errors=True)

    def test_nothing_open_says_so(self):
        folder = tempfile.mkdtemp()
        try:
            self.assertEqual(feature_status.open_counts(folder),
                             {"reviews": 0, "tests": 0, "wording": 0, "questions": 0, "waiting": 0})
            self.assertEqual(feature_status.open_line(folder),
                             "Open: nothing (reviews, manual tests, questions, wording).")
        finally:
            shutil.rmtree(folder, ignore_errors=True)


# The shape of a real docs/todo.md: a preamble, wrapped items, bold titles ending in `.` or `:`, a bold title
# joined by a comma, an item with no bold, ticked items, a heading with only ticked items, and an indented item.
TODO = """# Later

Work deliberately put off. Tick an item when it is done.

## Azure

- [ ] **Rotate the SQL admin password.** It sat in plain text. Steps:
      [secrets.md](secrets.md#rotate).
- [x] **Turn off basic auth.** Done.
- [ ] **Data protection:** backup retention, a delete lock.
- [ ] **Application Insights for the API**, with a daily cap.

## Repository

- [x] **One repo.** Done 2026-11-23.

## Frontend (`web/`)

- [ ] Decide whether to offer NBA and NHL. Both are in `oddsapi.json`.
- [ ] **Templates to `@if`.** Deprecated since Angular 20.
      - [ ] an indented step, not an item of its own
"""

# The shape of a real docs/backlog.md: a strategy section before the order, a first epic linked to its feature
# folder, the rest to their sections, `---` between sections, and a row whose epic is a bare title.
BACKLOG = """# Backlog

Product epics.

## Strategy

1. **Leagues among friends** bring users in.

## Order

| # | Epic | Why now |
|---|---|---|
| 0 | [Odds pipeline](features/odds-pipeline/README.md) | The foundation. Everything depends on it |
| 1 | [Leagues](#1-leagues) | The growth engine |
| 2 | [Data collection](#2-data-collection) | Closing lines can't be **backfilled** |
| 7 | [Training bettor (paid)](#7-training-bettor-paid) | After leagues prove out |
| 9 | Dark mode | Players asked |

---

## 1. Leagues

Friends compete.

---

## 2. Data collection

Capture closing lines.

### Stories

- Store the closing line.

---

## 7. Training bettor (paid)

About $25 a year.
"""


class TodoReaderTests(unittest.TestCase):
    def test_lists_the_open_items_under_each_heading_with_their_markdown(self):
        sections = feature_files.todo_sections(TODO)

        self.assertEqual([section["title"] for section in sections], ["Azure", "Frontend (`web/`)"])
        self.assertEqual(sections[0]["items"], [
            {"title": "Rotate the SQL admin password", "detail": "It sat in plain text. Steps: [secrets.md](secrets.md#rotate)."},
            {"title": "Data protection", "detail": "backup retention, a delete lock."},
            {"title": "Application Insights for the API", "detail": "with a daily cap."},
        ])
        self.assertEqual(sections[1]["items"], [
            {"title": "Decide whether to offer NBA and NHL. Both are in `oddsapi.json`", "detail": ""},
            {"title": "Templates to `@if`", "detail": "Deprecated since Angular 20."},
        ])

    def test_a_missing_todo_md_is_empty(self):
        root = tempfile.mkdtemp()
        try:
            self.assertEqual(board.todo(root), {"sections": []})
        finally:
            shutil.rmtree(root, ignore_errors=True)


class BacklogReaderTests(unittest.TestCase):
    def test_lists_the_order_table_without_epics_that_have_a_feature(self):
        epics = feature_files.backlog_epics(BACKLOG, {"odds-pipeline", "leagues"})

        self.assertEqual([(epic["number"], epic["title"]) for epic in epics],
                         [(2, "Data collection"), (7, "Training bettor (paid)"), (9, "Dark mode")])
        self.assertEqual(epics[0]["why"], "Closing lines can't be **backfilled**")
        self.assertEqual(epics[0]["body"], "Capture closing lines.\n\n### Stories\n\n- Store the closing line.")
        self.assertEqual(epics[1]["body"], "About $25 a year.")
        self.assertEqual(epics[2]["body"], "")

    def test_an_epic_is_started_when_a_feature_has_its_title_or_its_folder(self):
        root = tempfile.mkdtemp()
        try:
            write(root, "docs/backlog.md", BACKLOG)
            write(root, "docs/features/odds-pipeline/README.md", "# Odds\n")
            write(root, "docs/features/league-mvp/README.md", "# Leagues\n")
            titles = [epic["title"] for epic in board.backlog(root)["epics"]]
        finally:
            shutil.rmtree(root, ignore_errors=True)

        self.assertEqual(titles, ["Data collection", "Training bettor (paid)", "Dark mode"])

    def test_the_template_backlog_lists_its_one_epic(self):
        with open(os.path.join(os.path.dirname(SCRIPTS), "templates", "backlog.md"), encoding="utf-8") as f:
            epics = feature_files.backlog_epics(f.read(), set())

        self.assertEqual([(epic["number"], epic["title"]) for epic in epics], [(1, "<Epic>")])

    def test_a_missing_backlog_md_is_empty(self):
        root = tempfile.mkdtemp()
        try:
            self.assertEqual(board.backlog(root), {"epics": []})
        finally:
            shutil.rmtree(root, ignore_errors=True)


def git_in(root, *args):
    subprocess.run(["git", "-C", root, "-c", "user.name=Test", "-c", "user.email=test@example.com",
                    "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)


class ChangesTests(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        git_in(self.root, "init", "-q", "-b", "main")
        write(self.root, "README.md", "one\n")
        write(self.root, "docs/old.md", "old\n")
        git_in(self.root, "add", ".")
        git_in(self.root, "commit", "-q", "-m", "First on main")

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_a_remote_main_ahead_of_the_local_one_is_the_base(self):
        clone = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, clone, True)
        git_in(clone, "clone", "-q", self.root, ".")
        write(self.root, "later.md", "later\n")
        git_in(self.root, "add", ".")
        git_in(self.root, "commit", "-q", "-m", "Later on main")
        git_in(clone, "fetch", "-q")
        git_in(clone, "checkout", "-q", "-b", "feat/thing", "origin/main")
        write(clone, "thing.md", "thing\n")
        git_in(clone, "add", ".")
        git_in(clone, "commit", "-q", "-m", "The thing")

        changes = board.changes(clone)

        self.assertEqual(changes["base"], "main")
        self.assertEqual([commit["message"] for commit in changes["commits"]], ["The thing"])

    def test_a_branch_lists_its_uncommitted_files_by_area_and_its_commits_since_main(self):
        git_in(self.root, "checkout", "-q", "-b", "feat/leagues")
        write(self.root, "web/src/app.ts", "app\n")
        git_in(self.root, "add", ".")
        git_in(self.root, "commit", "-q", "-m", "Leagues: the app")
        write(self.root, "README.md", "two\n")
        write(self.root, "web/src/new file.ts", "new\n")
        os.remove(os.path.join(self.root, "docs", "old.md"))

        changes = board.changes(self.root)

        self.assertEqual((changes["branch"], changes["base"]), ("feat/leagues", "main"))
        self.assertEqual(changes["uncommitted"], [
            {"name": "Root", "files": [{"path": "README.md", "change": "changed"}]},
            {"name": "docs", "files": [{"path": "docs/old.md", "change": "deleted"}]},
            {"name": "web", "files": [{"path": "web/src/new file.ts", "change": "new"}]},
        ])
        self.assertEqual([commit["message"] for commit in changes["commits"]], ["Leagues: the app"])
        self.assertRegex(changes["commits"][0]["date"], r"^\d{4}-\d\d-\d\d$")

    def test_the_default_branch_lists_its_latest_commits(self):
        changes = board.changes(self.root)

        self.assertEqual((changes["branch"], changes["base"], changes["uncommitted"]), ("main", "", []))
        self.assertEqual([commit["message"] for commit in changes["commits"]], ["First on main"])

    def test_a_folder_that_is_not_a_repo_has_no_changes(self):
        folder = tempfile.mkdtemp()
        try:
            self.assertEqual(board.changes(folder), {"branch": "", "base": "", "uncommitted": [], "commits": []})
        finally:
            shutil.rmtree(folder, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
