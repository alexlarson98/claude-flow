"""Run from the repo root: python -m unittest discover -s claude-flow/tests"""

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import log_sessions  # noqa: E402

SECRET = "SAID-IN-THE-SESSION"


def assistant(request_id, branch, content=None, cwd=None):
    return {
        "type": "assistant", "requestId": request_id, "gitBranch": branch, "cwd": cwd,
        "timestamp": "2026-12-05T10:00:00Z",
        "message": {
            "model": "claude-test",
            "usage": {"input_tokens": 1, "cache_creation_input_tokens": 10, "cache_read_input_tokens": 100,
                      "output_tokens": 5},
            "content": content or [],
        },
    }


def tool_result(call_id, text):
    return {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": call_id, "content": text}]}}


class LogSessionsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.repo = os.path.join(self.temp.name, "repo")
        os.makedirs(self.repo)
        subprocess.run(["git", "init", "-q", self.repo], check=True)
        self.repo = log_sessions.worktree_root(self.repo)

        config = os.path.join(self.temp.name, "config")
        worktree = subprocess.run(["git", "worktree", "list", "--porcelain"], cwd=self.repo,
                                  capture_output=True, text=True).stdout.splitlines()[0][len("worktree "):]
        self.records = os.path.join(config, "projects", re.sub(r"[^A-Za-z0-9]", "-", worktree))
        os.makedirs(self.records)
        os.environ["CLAUDE_CONFIG_DIR"] = config

    def tearDown(self):
        del os.environ["CLAUDE_CONFIG_DIR"]
        log_sessions.worktree_root.cache_clear()
        self.temp.cleanup()

    def write_session(self, session_id, records):
        path = os.path.join(self.records, session_id + ".jsonl")
        with open(path, "w", encoding="utf-8") as f:
            for record in records:
                f.write(json.dumps(record) + "\n")
        return path

    def logged(self):
        folder = os.path.join(self.repo, log_sessions.LOG_DIR)
        return sorted(os.listdir(folder)) if os.path.isdir(folder) else []

    def test_entry_holds_no_text_or_outside_path(self):
        inside = os.path.join(self.repo, "Src", "Bet.cs")
        outside = os.path.join(self.temp.name, "elsewhere", "notes.md")
        reads = [
            {"type": "tool_use", "id": "a", "name": "Read", "input": {"file_path": inside}},
            {"type": "tool_use", "id": "b", "name": "Read", "input": {"file_path": outside}},
            {"type": "text", "text": SECRET},
        ]
        path = self.write_session("s1", [
            {"type": "user", "message": {"content": SECRET}, "cwd": self.repo},
            {"type": "last-prompt", "lastPrompt": SECRET},
            {"type": "ai-title", "aiTitle": SECRET},
            assistant("r1", "feat/a", reads, cwd=self.repo),
            tool_result("a", SECRET),
            tool_result("b", SECRET),
        ])

        written = json.dumps(log_sessions.parse_session(path))

        self.assertNotIn(SECRET, written)
        self.assertNotIn("elsewhere", written)
        self.assertNotIn(self.temp.name.replace("\\", "/"), written.replace("\\\\", "/"))
        self.assertIn('"Src/Bet.cs"', written)

    def test_request_counted_once_across_records(self):
        path = self.write_session("s1", [assistant("r1", "feat/a"), assistant("r1", "feat/a")])

        session = log_sessions.parse_session(path)

        self.assertEqual(session["requests"], 1)
        self.assertEqual(session["tokens"]["cacheRead"], 100)

    def test_other_branch_session_not_written(self):
        self.write_session("aaaaaaaa-mine", [assistant("r1", "feat/a")])
        self.write_session("bbbbbbbb-other", [assistant("r1", "feat/b")])

        log_sessions.log_new_sessions(self.repo, "feat/a", every_branch=False)

        self.assertEqual([name[-14:] for name in self.logged()], ["-aaaaaaaa.json"])

    def test_corrupt_log_file_is_rewritten(self):
        self.write_session("aaaaaaaa-mine", [assistant("r1", "feat/a")])
        folder = os.path.join(self.repo, log_sessions.LOG_DIR)
        os.makedirs(folder)
        broken = os.path.join(folder, "2026-12-05-aaaaaaaa.json")
        with open(broken, "w") as f:
            f.write("<<<<<<< HEAD\n{")

        log_sessions.log_new_sessions(self.repo, "feat/a", every_branch=False)

        with open(broken) as f:
            self.assertEqual(json.load(f)["requests"], 1)

    def test_run_by_hand_with_stdin_left_open_still_finishes(self):
        script = os.path.join(os.path.dirname(__file__), "..", "scripts", "log_sessions.py")
        run = subprocess.Popen([sys.executable, script, "--hook", "start"], cwd=self.repo,
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            run.wait(timeout=15)
        finally:
            run.kill()
            run.stdin.close()
            run.stdout.close()
            run.stderr.close()
        self.assertEqual(run.returncode, 0)


if __name__ == "__main__":
    unittest.main()
