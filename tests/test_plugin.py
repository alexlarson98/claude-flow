"""Checks the plugin's own files agree with each other, so a rename can't silently stop the hooks."""

import json
import os
import re
import unittest

PLUGIN_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def read_json(relative):
    with open(os.path.join(PLUGIN_ROOT, relative), encoding="utf-8") as f:
        return json.load(f)


class PluginTests(unittest.TestCase):
    def test_marketplace_lists_the_plugin_at_its_root(self):
        plugin = read_json(".claude-plugin/plugin.json")
        marketplace = read_json(".claude-plugin/marketplace.json")

        self.assertEqual([entry["name"] for entry in marketplace["plugins"]], [plugin["name"]])
        self.assertIn(marketplace["plugins"][0]["source"], ("./", "."))
        self.assertRegex(plugin["version"], r"^\d+\.\d+\.\d+$")

    def test_every_plugin_file_the_hooks_and_skills_name_exists(self):
        texts = [json.dumps(read_json("hooks/hooks.json"))]
        for folder, _, names in os.walk(os.path.join(PLUGIN_ROOT, "skills")):
            for name in names:
                with open(os.path.join(folder, name), encoding="utf-8") as f:
                    texts.append(f.read())

        named = set()
        for text in texts:
            named.update(re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/([\w./-]*[\w-])", text))

        self.assertIn("scripts/session-status.sh", named)
        for relative in named:
            with self.subTest(path=relative):
                self.assertTrue(os.path.exists(os.path.join(PLUGIN_ROOT, relative)))


    def test_no_agent_can_start_another_or_report_at_length(self):
        """An agent's report lands in the session that started it, so the tree stays one level deep and small."""
        folder = os.path.join(PLUGIN_ROOT, "agents")
        names = sorted(name for name in os.listdir(folder) if name.endswith(".md"))
        self.assertIn("release-check.md", names)
        for name in names:
            with self.subTest(agent=name):
                with open(os.path.join(folder, name), encoding="utf-8") as f:
                    text = f.read()
                tools = re.search(r"^tools:(.*)$", text, re.M)
                self.assertIsNotNone(tools, "an agent without a tools line gets every tool, Agent included")
                listed = {tool.strip() for tool in tools.group(1).split(",")}
                self.assertFalse(listed & {"Agent", "Task", "*"})
                self.assertFalse(listed & {"Edit", "Write", "NotebookEdit"})
                cap = re.search(r"under (\d+) words", text)
                self.assertIsNotNone(cap)
                self.assertLessEqual(int(cap.group(1)), 500)


if __name__ == "__main__":
    unittest.main()
