"""Tests for summarise.py, on made-up log entries."""

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import log_sessions  # noqa: E402
import summarise  # noqa: E402

CLAUDE_MD = """# Project

## Where to look

| Doc | Read it when |
|---|---|
| [docs/system.md](docs/system.md) | Finding code |
| `docs/features/<name>/progress.md` | Working on a feature |
| [docs/hardening.md](docs/hardening.md), [docs/data-protection.md](docs/data-protection.md) | Abuse |

## Code style

| [docs/other.md](docs/other.md) | Not in the table |
"""


def entry(end, requests, framework=None, compactions=0, files=None, images=None, peak=1000):
    session = {
        "session": f"id-{end}", "end": end, "branch": "feat/a", "requests": requests, "peakContext": peak,
        "tokens": {"input": 0, "cacheWrite": 0, "cacheRead": requests * 1000, "output": 0},
        "compactions": [{"trigger": "auto", "preTokens": 1}] * compactions,
        "filesRead": files or {},
    }
    if framework:
        session["framework"] = framework
    if images:
        session["imagesRead"] = images
    return session


class SummariseTests(unittest.TestCase):
    def test_versions_grouped_with_tokens_per_request(self):
        sessions = [entry("2026-12-01T10:00:00Z", 10), entry("2026-12-02T10:00:00Z", 30),
                    entry("2026-12-03T10:00:00Z", 4, framework="abcd1234", compactions=1)]

        rows = summarise.by_version(sessions)

        self.assertEqual([row["version"] for row in rows], [summarise.NO_VERSION, "abcd1234"])
        self.assertEqual(rows[0]["sessions"], 2)
        self.assertEqual(rows[0]["medianRequests"], 20)
        self.assertEqual(rows[0]["tokensPerRequest"], 1000)
        self.assertEqual(rows[1]["compactions"], 1)

    def test_long_sessions_past_either_limit(self):
        short = entry("2026-12-01T10:00:00Z", 10)
        many_requests = entry("2026-12-02T10:00:00Z", summarise.REQUEST_LIMIT + 1)
        compacted = entry("2026-12-03T10:00:00Z", 10, compactions=1)

        self.assertEqual(summarise.long_sessions([short, many_requests, compacted]), [many_requests, compacted])

    def test_files_read_again_summed_across_sessions(self):
        sessions = [entry("2026-12-01T10:00:00Z", 1, files={"a.md": {"reads": 3, "chars": 300}}),
                    entry("2026-12-02T10:00:00Z", 1, files={"a.md": {"reads": 1, "chars": 100},
                                                           "b.md": {"reads": 1, "chars": 50}})]

        files = dict(summarise.files_read(sessions))

        self.assertEqual(files["a.md"], {"reads": 4, "chars": 400, "sessions": 2})
        self.assertEqual(list(dict(summarise.files_read(sessions))), ["a.md", "b.md"])

    def test_images_summed(self):
        sessions = [entry("2026-12-01T10:00:00Z", 1, images={"count": 2, "chars": 10}),
                    entry("2026-12-02T10:00:00Z", 1)]

        images = summarise.images_read(sessions)

        self.assertEqual((images["sessions"], images["count"], images["chars"]), (1, 2, 10))

    def test_unused_rows_match_templates_and_ignore_old_reads(self):
        old = entry("2026-10-01T10:00:00Z", 1, files={"docs/system.md": {"reads": 1, "chars": 1}})
        recent = entry("2026-12-05T10:00:00Z", 1, files={
            "docs/features/leagues/progress.md": {"reads": 1, "chars": 1},
            "docs/data-protection.md": {"reads": 1, "chars": 1},
        })

        unused = summarise.unused_rows([old, recent], CLAUDE_MD, days=30)

        self.assertEqual(unused, ["[docs/system.md](docs/system.md)"])

    def test_report_shows_versions_and_the_long_sessions_share(self):
        report = summarise.report([entry("2026-12-05T10:00:00Z", 500, framework="abcd1234")], CLAUDE_MD, 30)

        self.assertIn("abcd1234", report)
        self.assertIn("Long sessions", report)
        self.assertIn("100% of all tokens", report)

    def test_report_prints_images_and_when_every_row_was_used(self):
        files = {path: {"reads": 1, "chars": 1} for path in
                 ["docs/system.md", "docs/features/a/progress.md", "docs/hardening.md"]}
        session = entry("2026-12-05T10:00:00Z", 5, files=files, images={"count": 3, "chars": 9})

        report = summarise.report([session], CLAUDE_MD, 30)

        self.assertIn("Images read: 3 in 1 sessions.", report)
        self.assertIn("None: every row was used.", report)

    def test_report_with_no_sessions(self):
        self.assertEqual(summarise.report([], CLAUDE_MD, 30), "No sessions logged yet.")

    def test_load_skips_unfinished_and_broken_entries(self):
        with tempfile.TemporaryDirectory() as root:
            folder = os.path.join(root, log_sessions.LOG_DIR)
            os.makedirs(folder)
            finished = entry("2026-12-05T10:00:00Z", 3)
            for name, content in [("a.json", json.dumps(finished)),
                                  ("b.json", json.dumps({"session": "started", "framework": "x"})),
                                  ("c.json", "<<<<<<< HEAD\n{")]:
                with open(os.path.join(folder, name), "w") as f:
                    f.write(content)

            self.assertEqual(summarise.finished_sessions(root), [finished])


if __name__ == "__main__":
    unittest.main()
