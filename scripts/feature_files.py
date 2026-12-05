"""Reads and writes the files in docs/features/<name>/, in the formats skills/feature/formats.md sets out.
The board and the session-start status both go through here, so each format has one home."""

import json
import os
import re
import threading
from datetime import date

CHOICES = {"keep": "Keep", "suggestion": "UseSuggestion", "old": "UseBefore", "rewrite": "Rewrite"}
CHECKBOX = re.compile(r"^(\s*)- \[([ xX])\]\s*(.*)$")
BOM = b"\xef\xbb\xbf"

JSON_LOCK = threading.Lock()


class ApiError(Exception):
    """A request the files can't take. The board answers it with `status` and `{ error, message }`."""

    def __init__(self, status, error, message):
        super().__init__(message)
        self.status = status
        self.error = error
        self.message = message


def today():
    return date.today().isoformat()


def read_json(path):
    """The file's content, or None when it is not valid JSON."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except ValueError:
        return None


# --- README.md and progress.md ----------------------------------------------------------------------------

def phase_title(text):
    bold = re.match(r"\*\*(.+?)\*\*", text)
    return bold.group(1) if bold else text.strip()


def parse_phases(readme):
    """The checkboxes under `## Phases`: a phase at the margin, its steps indented under it."""
    phases = []
    in_phases = False
    for line in readme.splitlines():
        if line.startswith("## "):
            in_phases = line.strip() == "## Phases"
            continue
        match = CHECKBOX.match(line)
        if not in_phases or not match:
            continue
        indent, mark, text = match.groups()
        done = mark != " "
        if not indent:
            phases.append({"title": phase_title(text), "done": done, "steps": []})
        elif phases:
            phases[-1]["steps"].append({"label": text.strip(), "done": done})
    return phases


def progress_field(progress, label):
    """The text after `**<label>:**`, running on until a blank line or the next field or heading."""
    lines = progress.splitlines()
    marker = f"**{label}:**"
    for start, line in enumerate(lines):
        if not line.startswith(marker):
            continue
        text = [line[len(marker):].strip()]
        for following in lines[start + 1:]:
            if not following.strip() or following.startswith(("**", "#")):
                break
            text.append(following.strip())
        return " ".join(text).strip()
    return None


# --- manual-tests.json and wording-review.json ------------------------------------------------------------

def update_json(path, change):
    """Applies `change` to the file's content and writes it back in the file's own style: two-space indent,
    field order kept, non-ASCII as is, its own line endings, BOM and final newline."""
    with JSON_LOCK:
        with open(path, "rb") as f:
            raw = f.read()
        has_bom = raw.startswith(BOM)
        text = raw.decode("utf-8-sig")
        try:
            content = json.loads(text)
        except ValueError:
            raise ApiError(409, "invalid-json", f"{os.path.basename(path)} is not valid JSON. Fix it by hand first.")

        result = change(content)

        written = json.dumps(content, indent=2, ensure_ascii=False)
        if text.endswith("\n"):
            written += "\n"
        if "\r\n" in text:
            written = written.replace("\n", "\r\n")
        encoded = (BOM if has_bom else b"") + written.encode("utf-8")
        temporary = path + ".tmp"
        with open(temporary, "wb") as f:
            f.write(encoded)
        os.replace(temporary, path)
        return result


def find_by_id(items, item_id, what):
    for item in items:
        if item.get("id") == item_id:
            return item
    raise ApiError(404, f"unknown-{what}", f"There is no {what} with the id {item_id}.")


def complete_test(path, test_id, done):
    """Sets the test's `completedOn` to today, or removes it. Answers the updated plan."""

    def change(plan):
        tests = [test for group in plan.get("groups", []) for test in group.get("tests", [])]
        test = find_by_id(tests, test_id, "test")
        if done:
            test["completedOn"] = today()
        else:
            test.pop("completedOn", None)
        return plan

    return update_json(path, change)


def wording_answer(choice_name, text=None, note=None):
    choice = CHOICES.get(choice_name)
    if not choice:
        raise ApiError(400, "bad-choice", "Pick keep, suggestion, old or rewrite.")
    if choice == "Rewrite" and not text:
        raise ApiError(400, "missing-text", "A rewrite needs its text.")

    answer = {"choice": choice}
    if choice == "Rewrite":
        answer["text"] = text
    if note:
        answer["note"] = note
    answer["answeredOn"] = today()
    return answer


def answer_wording(path, entry_id, answer):
    """Sets the entry's `answer`. Answers the updated entries."""

    def change(review):
        entry = find_by_id(review.get("entries", []), entry_id, "entry")
        entry["answer"] = answer
        return review.get("entries", [])

    return update_json(path, change)
