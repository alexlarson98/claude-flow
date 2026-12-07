"""The project's settings in .claude/flow/project.md, the session start's line about them, and finding gh."""

import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
PLUGIN_ROOT = os.path.join(SCRIPTS, "..")
sys.path.insert(0, SCRIPTS)
import settings  # noqa: E402
from feature_files import ApiError  # noqa: E402


def write_project(root, text):
    folder = os.path.join(root, ".claude", "flow")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "project.md"), "w", encoding="utf-8", newline="") as f:
        f.write(text)


def read_project(root):
    with open(os.path.join(root, ".claude", "flow", "project.md"), encoding="utf-8", newline="") as f:
        return f.read()


class SettingsTests(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_the_table_sets_values_in_any_case_and_leaves_the_rest_at_their_defaults(self):
        write_project(self.root, "# P\n\n## Settings\n\n| Setting | Value |\n|---|---|\n"
                                 "| wording review | `OFF` |\n| Something else | yes |\n\n## Extra steps\n\n"
                                 "| Wording review | on |\n")

        values = settings.values(self.root)

        self.assertEqual(values["wording"], "off")
        self.assertEqual(values["questions"], "all")
        self.assertFalse(settings.wording_on(self.root))

    def test_a_value_the_setting_cannot_take_uses_the_default_and_is_reported(self):
        write_project(self.root, "## Settings\n\n| Setting | Value |\n|---|---|\n| code-scout model | gpt |\n")

        scout = [setting for setting in settings.settings_list(self.root) if setting["id"] == "scout-model"][0]

        self.assertEqual((scout["value"], scout["written"]), ("sonnet", "gpt"))
        self.assertIn("'code-scout model' is 'gpt'", settings.summary_line(self.root))

    def test_the_summary_says_nothing_while_every_setting_has_its_default(self):
        self.assertEqual(settings.summary_line(self.root), "")
        write_project(self.root, "# P\n")
        self.assertEqual(settings.summary_line(self.root), "")

    def test_the_summary_names_the_changed_settings_and_low_token_mode(self):
        write_project(self.root, "## Settings\n\n| Setting | Value |\n|---|---|\n| Low token mode | on |\n"
                                 "| Wording review | off |\n")

        line = settings.summary_line(self.root)

        self.assertIn("Wording review: off; Low token mode: on.", line)
        self.assertIn("start every agent on sonnet", line)

    def test_a_change_replaces_the_row_and_leaves_the_rest_of_the_file(self):
        text = ("# P\r\n\r\n## Settings\r\n\r\n| Setting | Value |\r\n|---|---|\r\n| Wording review | on |\r\n"
                "\r\n## Extra steps\r\n\r\n- Keep this.\r\n")
        write_project(self.root, text)

        settings.change_setting(self.root, "wording", "off")
        settings.change_setting(self.root, "low-token", "on")

        self.assertEqual(read_project(self.root), text.replace(
            "| Wording review | on |\r\n", "| Wording review | off |\r\n| Low token mode | on |\r\n"))

    def test_a_settings_section_without_a_table_gets_one(self):
        write_project(self.root, "# P\n\n## Settings\n\nNone yet.\n\n## Extra steps\n\n- Keep this.\n")

        settings.change_setting(self.root, "questions", "later only")

        self.assertEqual(read_project(self.root), "# P\n\n## Settings\n\nNone yet.\n\n| Setting | Value |\n|---|---|\n"
                                                  "| Questions on the board | later only |\n\n## Extra steps\n\n"
                                                  "- Keep this.\n")
        self.assertEqual(settings.values(self.root)["questions"], "later only")

    def test_manual_tests_and_commit_phases_read_from_the_table(self):
        self.assertTrue(settings.manual_tests_on(self.root))
        write_project(self.root, "## Settings\n\n| Setting | Value |\n|---|---|\n| Manual tests | off |\n"
                                 "| Commit phases | auto |\n")

        self.assertFalse(settings.manual_tests_on(self.root))
        self.assertEqual(settings.values(self.root)["commit-phases"], "auto")
        self.assertIn("Manual tests: off; Commit phases: auto.", settings.summary_line(self.root))

    def test_a_change_without_project_md_is_refused(self):
        with self.assertRaises(ApiError) as caught:
            settings.change_setting(self.root, "wording", "off")
        self.assertEqual(caught.exception.error, "no-project")

    def test_the_template_and_the_docs_name_every_setting_with_its_default(self):
        """A setting renamed in the code but not in the docs would be read as missing, and quietly ignored."""
        with open(os.path.join(PLUGIN_ROOT, "templates", "project.md"), encoding="utf-8") as f:
            template = f.read()
        write_project(self.root, template)
        self.assertEqual(settings.summary_line(self.root), "")

        docs = {}
        for relative in ("README.md", os.path.join("skills", "feature", "SKILL.md")):
            with open(os.path.join(PLUGIN_ROOT, relative), encoding="utf-8") as f:
                docs[relative] = f.read()
        for name, _, default, _ in settings.SETTINGS.values():
            with self.subTest(setting=name):
                self.assertIn(f"| {name} | {default} |", template)
                for relative, text in docs.items():
                    self.assertIn(name, text, relative)


@unittest.skipUnless(shutil.which("bash"), "needs bash")
class FindGhTests(unittest.TestCase):
    def run_finder(self, path):
        env = dict(os.environ, PATH=path, PROGRAMFILES="", LOCALAPPDATA="", USERPROFILE="", HOME="/nowhere")
        return subprocess.run([shutil.which("bash"), os.path.join(SCRIPTS, "find-gh.sh")], env=env,
                              capture_output=True, text=True)

    def test_gh_on_the_path_is_found_first(self):
        folder = tempfile.mkdtemp()
        try:
            fake = os.path.join(folder, "gh")
            with open(fake, "w", newline="\n") as f:
                f.write("#!/bin/sh\necho fake\n")
            os.chmod(fake, os.stat(fake).st_mode | stat.S_IEXEC)
            bash_folder = os.path.dirname(shutil.which("bash"))
            run = self.run_finder(os.pathsep.join([folder, bash_folder]) if os.name != "nt"
                                  else f"{self.posix(folder)}:{self.posix(bash_folder)}")
        finally:
            shutil.rmtree(folder, ignore_errors=True)

        self.assertEqual(run.returncode, 0)
        self.assertTrue(run.stdout.strip().endswith("/gh"), run.stdout)

    @staticmethod
    def posix(path):
        """C:\\x as /c/x, the form Git Bash's PATH takes."""
        drive, rest = os.path.splitdrive(path)
        return "/" + drive.rstrip(":").lower() + rest.replace("\\", "/") if drive else path

    def test_the_finder_names_the_usual_install_folders(self):
        with open(os.path.join(SCRIPTS, "find-gh.sh"), encoding="utf-8") as f:
            text = f.read()
        for place in ("GitHub CLI/gh.exe", "/opt/homebrew/bin/gh", "/usr/local/bin/gh", "/usr/bin/gh"):
            self.assertIn(place, text)


if __name__ == "__main__":
    unittest.main()
