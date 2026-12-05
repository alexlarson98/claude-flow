"""Run from the repo root: python -m unittest discover -s claude-flow/tests"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
sys.path.insert(0, SCRIPTS)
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

    def test_images_counted_without_their_data(self):
        image = {"type": "image", "source": {"type": "base64", "data": "QUJD" * 10}}
        shot = {"type": "user", "message": {"content": [
            {"type": "tool_result", "tool_use_id": "a", "content": [image, {"type": "text", "text": SECRET}]}]}}
        path = self.write_session("s1", [assistant("r1", "feat/a"), shot, shot])

        session = log_sessions.parse_session(path)

        self.assertEqual(session["imagesRead"], {"count": 2, "chars": 80})
        self.assertNotIn("QUJD", json.dumps(session))

    def test_pasted_image_counted(self):
        pasted = {"type": "user", "message": {"content": [
            {"type": "image", "source": {"type": "base64", "data": "QUJD"}}, {"type": "text", "text": SECRET}]}}
        path = self.write_session("s1", [assistant("r1", "feat/a"), pasted])

        self.assertEqual(log_sessions.parse_session(path)["imagesRead"], {"count": 1, "chars": 4})

    def test_image_read_in_repo_counts_as_an_image_not_as_characters(self):
        screenshot = os.path.join(self.repo, "shot.png")
        read = [{"type": "tool_use", "id": "a", "name": "Read", "input": {"file_path": screenshot}}]
        image = {"type": "image", "source": {"type": "base64", "data": "QUJD" * 10}}
        result = {"type": "user", "message": {"content": [
            {"type": "tool_result", "tool_use_id": "a", "content": [image]}]}}
        path = self.write_session("s1", [assistant("r1", "feat/a", read, cwd=self.repo), result])

        session = log_sessions.parse_session(path)

        self.assertEqual(session["filesRead"]["shot.png"], {"reads": 1, "chars": 0})
        self.assertEqual(session["outputByTool"]["Read"]["chars"], 0)
        self.assertEqual(session["imagesRead"]["count"], 1)

    def test_no_images_leaves_the_field_out(self):
        path = self.write_session("s1", [assistant("r1", "feat/a")])

        self.assertNotIn("imagesRead", log_sessions.parse_session(path))

    def test_refresh_logs_an_unchanged_session_again(self):
        self.write_session("aaaaaaaa-mine", [assistant("r1", "feat/a")])
        log_sessions.log_new_sessions(self.repo, "feat/a", every_branch=False)
        logged = os.path.join(self.repo, log_sessions.LOG_DIR, self.logged()[0])
        with open(logged) as f:
            entry = json.load(f)
        entry["framework"] = "abcd1234"
        entry["requests"] = 99
        with open(logged, "w") as f:
            json.dump(entry, f)

        log_sessions.log_new_sessions(self.repo, "feat/a", every_branch=False, refresh=True)

        with open(logged) as f:
            entry = json.load(f)
        self.assertEqual(entry["requests"], 1)
        self.assertEqual(entry["framework"], "abcd1234")

    def test_shell_reads_counted_with_output_shared(self):
        command = f"cd {self.repo} && sed -n 1,20p docs/a.md && head -n 5 docs/b.md 2>/dev/null | grep x"
        shell = [{"type": "tool_use", "id": "a", "name": "Bash", "input": {"command": command}}]
        path = self.write_session("s1", [assistant("r1", "feat/a", shell, cwd=self.repo), tool_result("a", "x" * 10)])

        reads = log_sessions.parse_session(path)["filesRead"]

        self.assertEqual(reads, {"docs/a.md": {"reads": 1, "chars": 5}, "docs/b.md": {"reads": 1, "chars": 5}})

    def test_shell_commands_that_only_look_like_reads_not_counted(self):
        commands = [
            "sed -i 's/a/b/' docs/a.md",
            "cat docs/*.md; cat $FILE",
            "grep -n x docs/a.md",
            "python - <<'EOF'\ncat docs/a.md\nEOF",
            "cat 'unbalanced",
        ]
        for command in commands:
            with self.subTest(command=command):
                self.assertEqual(log_sessions.shell_reads(command, self.repo), [])

    def test_shell_read_of_git_bash_path(self):
        self.assertEqual(log_sessions.shell_reads("head -40 /c/repo/docs/a.md", "D:/elsewhere"),
                         [os.path.join("D:/elsewhere", "c:/repo/docs/a.md")])

    def test_refresh_still_skips_other_branch_sessions(self):
        self.write_session("bbbbbbbb-other", [assistant("r1", "feat/b")])

        log_sessions.log_new_sessions(self.repo, "feat/a", every_branch=False, refresh=True)

        self.assertEqual(self.logged(), [])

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

    def write_repo_file(self, relative, text):
        path = os.path.join(self.repo, relative)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def test_framework_version_follows_the_plugin_version(self):
        self.write_repo_file("CLAUDE.md", "rules")
        manifest = os.path.join(self.temp.name, "plugin.json")
        original = log_sessions.PLUGIN_MANIFEST
        try:
            log_sessions.PLUGIN_MANIFEST = manifest
            with open(manifest, "w") as f:
                json.dump({"version": "1.0.0"}, f)
            before = log_sessions.framework_version(self.repo)
            with open(manifest, "w") as f:
                json.dump({"version": "1.1.0"}, f)
            after = log_sessions.framework_version(self.repo)
        finally:
            log_sessions.PLUGIN_MANIFEST = original
        self.assertNotEqual(before, after)

    def test_framework_version_follows_repo_files_and_listed_paths(self):
        self.write_repo_file("CLAUDE.md", "rules")
        self.write_repo_file("scripts/test", "one")
        first = log_sessions.framework_version(self.repo)

        self.write_repo_file("scripts/test", "two")
        self.assertEqual(log_sessions.framework_version(self.repo), first)

        self.write_repo_file(".claude/flow/framework-paths", "# counted too\nscripts/test\n")
        listed = log_sessions.framework_version(self.repo)
        self.assertNotEqual(listed, first)

        self.write_repo_file("scripts/test", "three")
        self.assertNotEqual(log_sessions.framework_version(self.repo), listed)

    def run_session_status(self):
        script = os.path.join(SCRIPTS, "session-status.sh")
        environment = dict(os.environ, CLAUDE_PROJECT_DIR=self.repo)
        return subprocess.run([shutil.which("bash"), script], cwd=self.repo, env=environment,
                              stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)

    @unittest.skipUnless(shutil.which("bash"), "needs bash")
    def test_session_status_suggests_init_in_a_repo_not_set_up(self):
        run = self.run_session_status()

        self.assertEqual((run.returncode, run.stderr), (0, ""))
        self.assertIn("/flow:init", run.stdout)

    @unittest.skipUnless(shutil.which("bash"), "needs bash")
    def test_session_status_is_silent_in_a_set_up_repo_without_features(self):
        self.write_repo_file(".claude/flow/project.md", "# Project")

        run = self.run_session_status()

        self.assertEqual((run.returncode, run.stdout, run.stderr), (0, "", ""))

    @unittest.skipUnless(shutil.which("bash"), "needs bash")
    def test_session_status_counts_unsent_plugin_suggestions(self):
        self.write_repo_file(".claude/flow/project.md", "# Project")
        self.write_repo_file(".claude/flow/suggestions.md", "# Notes\n\n- [ ] one\n- [x] sent (#3)\n- [ ] two\n")

        run = self.run_session_status()

        self.assertIn("suggestions.md: 2. Suggest /flow:suggest", run.stdout)

    @unittest.skipUnless(shutil.which("bash"), "needs bash")
    def test_session_status_prints_the_owners_words(self):
        self.write_repo_file(".claude/flow/project.md", "# Project")
        self.write_repo_file(".claude/flow/words.md", "# Our words\r\n\r\n| The owner says | Meaning | Not |\r\n"
                                                      "|---|---|---|\r\n| dev tools | The local test app | button server |\r\n")

        run = self.run_session_status()

        self.assertIn("never a word from Not", run.stdout)
        self.assertIn("| dev tools | The local test app | button server |\n", run.stdout)
        self.assertEqual(run.stdout.count("| The owner says"), 1)

    @unittest.skipUnless(shutil.which("bash"), "needs bash")
    def test_session_status_says_nothing_of_an_empty_word_list(self):
        self.write_repo_file(".claude/flow/project.md", "# Project")
        with open(os.path.join(SCRIPTS, "..", "templates", "words.md"), encoding="utf-8") as template:
            self.write_repo_file(".claude/flow/words.md", template.read())

        run = self.run_session_status()

        self.assertEqual(run.stdout, "")

    @unittest.skipUnless(shutil.which("bash"), "needs bash")
    def test_session_status_prints_the_branch_feature(self):
        subprocess.run(["git", "checkout", "-q", "-b", "fix/thing"], cwd=self.repo, check=True)
        self.write_repo_file("docs/features/thing/progress.md", "**Current phase:** 2\nNext: build it\n")
        run = self.run_session_status()
        self.assertIn("Branch: fix/thing", run.stdout)
        self.assertIn("Current phase:** 2", run.stdout)
        self.assertIn("Open: nothing", run.stdout)

    @unittest.skipUnless(shutil.which("bash"), "needs bash")
    def test_session_status_lists_features_when_the_branch_has_none(self):
        subprocess.run(["git", "checkout", "-q", "-b", "fix/other"], cwd=self.repo, check=True)
        self.write_repo_file("docs/features/thing/progress.md", "**Current phase:** 2\n")

        run = self.run_session_status()

        self.assertIn("No feature folder matches this branch. Features: thing", run.stdout)

    def test_framework_version_flag_prints_the_hash(self):
        self.write_repo_file("CLAUDE.md", "rules")
        script = os.path.join(SCRIPTS, "log_sessions.py")
        environment = dict(os.environ, CLAUDE_PROJECT_DIR=self.repo)

        run = subprocess.run([sys.executable, script, "--framework-version"], cwd=self.repo, env=environment,
                             stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)

        self.assertEqual(run.stdout.strip(), log_sessions.framework_version(self.repo))

    def test_run_by_hand_with_stdin_left_open_still_finishes(self):
        script = os.path.join(SCRIPTS, "log_sessions.py")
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
