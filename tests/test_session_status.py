"""The start-of-session status, and the last session's size it ends with."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
sys.path.insert(0, SCRIPTS)
import last_session  # noqa: E402


def assistant(request_id, branch="feat/thing", input_tokens=1000, timestamp="2026-12-05T10:00:00Z"):
    return {
        "type": "assistant", "requestId": request_id, "gitBranch": branch, "timestamp": timestamp,
        "message": {"usage": {"input_tokens": input_tokens, "cache_creation_input_tokens": 0,
                              "cache_read_input_tokens": 0, "output_tokens": 5}},
    }


def write_session(folder, name, records):
    path = os.path.join(folder, name + ".jsonl")
    with open(path, "w", encoding="utf-8") as f:
        for record in records:
            f.write(json.dumps(record) + "\n")
    return path


class LastSessionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.records = self.temp.name

    def tearDown(self):
        self.temp.cleanup()

    def test_a_request_is_counted_once_across_its_records(self):
        path = write_session(self.records, "a", [assistant("r1", input_tokens=3000), assistant("r1"),
                                                 assistant("r2", input_tokens=9000)])

        size = last_session.session_size(path)

        self.assertEqual((size["requests"], size["peakContext"], size["compactions"]), (2, 9000, 0))
        self.assertEqual(size["branch"], "feat/thing")

    def test_compactions_and_a_half_written_line_are_handled(self):
        path = write_session(self.records, "a", [assistant("r1"),
                                                 {"type": "system", "subtype": "compact_boundary"}])
        with open(path, "a", encoding="utf-8") as f:
            f.write('{"type": "assist')

        self.assertEqual(last_session.session_size(path)["compactions"], 1)

    def test_the_last_session_is_the_newest_other_one(self):
        older = write_session(self.records, "older", [assistant("r1")])
        newer = write_session(self.records, "newer", [assistant("r1")])
        current = write_session(self.records, "current", [])
        os.utime(older, (1, 1))
        os.utime(newer, (2, 2))

        self.assertEqual(last_session.last_session(current), newer)
        os.remove(older)
        os.remove(newer)
        self.assertIsNone(last_session.last_session(current))

    def test_report_warns_past_the_limits(self):
        quiet = {"requests": 10, "peakContext": 120_000, "compactions": 0, "branch": "feat/a",
                 "end": "2026-12-05T10:00:00Z"}
        long = dict(quiet, compactions=1)

        self.assertIn("10 requests, context peaked at 120k, 0 compactions.", last_session.report(quiet))
        self.assertNotIn("Warning", last_session.report(quiet))
        self.assertIn("Warning", last_session.report(long))

    def test_the_hook_prints_the_last_session(self):
        write_session(self.records, "earlier", [assistant("r1"), assistant("r2")])
        current = os.path.join(self.records, "current.jsonl")
        hook = json.dumps({"session_id": "current", "transcript_path": current})

        run = subprocess.run([sys.executable, os.path.join(SCRIPTS, "last_session.py")], input=hook,
                             capture_output=True, text=True, timeout=30)

        self.assertEqual((run.returncode, run.stderr), (0, ""))
        self.assertIn("feat/thing): 2 requests", run.stdout)

    def test_run_by_hand_with_stdin_left_open_still_finishes(self):
        run = subprocess.Popen([sys.executable, os.path.join(SCRIPTS, "last_session.py")],
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            run.wait(timeout=15)
        finally:
            run.kill()
            run.stdin.close()
            run.stdout.close()
            run.stderr.close()
        self.assertEqual(run.returncode, 0)


@unittest.skipUnless(shutil.which("bash"), "needs bash")
class SessionStatusTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.repo = os.path.join(self.temp.name, "repo")
        os.makedirs(self.repo)
        subprocess.run(["git", "init", "-q", self.repo], check=True)

    def tearDown(self):
        self.temp.cleanup()

    def write_repo_file(self, relative, content):
        path = os.path.join(self.repo, relative)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(content)

    def run_session_status(self):
        script = os.path.join(SCRIPTS, "session-status.sh")
        environment = dict(os.environ, CLAUDE_PROJECT_DIR=self.repo)
        return subprocess.run([shutil.which("bash"), script], cwd=self.repo, env=environment,
                              stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)

    def test_suggests_init_in_a_repo_not_set_up(self):
        run = self.run_session_status()

        self.assertEqual((run.returncode, run.stderr), (0, ""))
        self.assertIn("/flow:init", run.stdout)

    def test_is_silent_in_a_set_up_repo_without_features(self):
        self.write_repo_file(".claude/flow/project.md", "# Project")

        run = self.run_session_status()

        self.assertEqual((run.returncode, run.stdout, run.stderr), (0, "", ""))

    def test_counts_unsent_plugin_suggestions(self):
        self.write_repo_file(".claude/flow/project.md", "# Project")
        self.write_repo_file(".claude/flow/suggestions.md", "# Notes\n\n- [ ] one\n- [x] sent (#3)\n- [ ] two\n")

        run = self.run_session_status()

        self.assertIn("suggestions.md: 2. Suggest /flow:suggest", run.stdout)

    def test_prints_the_owners_words(self):
        self.write_repo_file(".claude/flow/project.md", "# Project")
        self.write_repo_file(".claude/flow/words.md", "# Our words\r\n\r\n| The owner says | Meaning | Not |\r\n"
                                                      "|---|---|---|\r\n| dev tools | The local test app | button server |\r\n")

        run = self.run_session_status()

        self.assertIn("never a word from Not", run.stdout)
        self.assertIn("| dev tools | The local test app | button server |\n", run.stdout)
        self.assertEqual(run.stdout.count("| The owner says"), 1)

    def test_says_nothing_of_an_empty_word_list(self):
        self.write_repo_file(".claude/flow/project.md", "# Project")
        with open(os.path.join(SCRIPTS, "..", "templates", "words.md"), encoding="utf-8") as template:
            self.write_repo_file(".claude/flow/words.md", template.read())

        run = self.run_session_status()

        self.assertEqual(run.stdout, "")

    def test_prints_the_settings_changed_from_their_defaults(self):
        self.write_repo_file(".claude/flow/project.md", "# Project\n\n## Settings\n\n| Setting | Value |\n|---|---|\n"
                                                        "| Wording review | off |\n| code-scout model | sonnet |\n")

        run = self.run_session_status()

        self.assertEqual(run.stdout, "Settings changed from their defaults, in .claude/flow/project.md: "
                                     "Wording review: off.\n")

    def test_prints_the_branch_feature(self):
        subprocess.run(["git", "checkout", "-q", "-b", "fix/thing"], cwd=self.repo, check=True)
        self.write_repo_file("docs/features/thing/progress.md", "**Current phase:** 2\nNext: build it\n")

        run = self.run_session_status()

        self.assertIn("Branch: fix/thing", run.stdout)
        self.assertIn("Current phase:** 2", run.stdout)
        self.assertIn("Open: nothing", run.stdout)

    def test_lists_features_when_the_branch_has_none(self):
        subprocess.run(["git", "checkout", "-q", "-b", "fix/other"], cwd=self.repo, check=True)
        self.write_repo_file("docs/features/thing/progress.md", "**Current phase:** 2\n")

        run = self.run_session_status()

        self.assertIn("No feature folder matches this branch. Features: thing", run.stdout)


if __name__ == "__main__":
    unittest.main()
