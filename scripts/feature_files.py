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


# --- README.md, progress.md and reviews.md ---------------------------------------------------------------

STEP_NAMES = ("Designed", "Built", "Reviewed", "Tested by hand", "Shipped")
LINK = re.compile(r"\[([^\]]+)\]\([^)]*\)")
BOLD_START = re.compile(r"^\*\*(.+?)\*\*\s*(.*)$", re.S)
LOG_DATE = re.compile(r"^(?:[-*]\s+(?:\*\*)?|#{3,}\s+)(20\d\d-\d\d-\d\d)")


def plain(text):
    """Markdown links as their text, with no bold or code marks."""
    return LINK.sub(r"\1", text).replace("**", "").replace("`", "").strip()


def section(text, heading):
    """The lines under `## <heading>`, up to the next `## `."""
    lines = []
    inside_section = False
    for line in text.splitlines():
        if line.startswith("## "):
            inside_section = line.strip() == f"## {heading}"
            continue
        if inside_section:
            lines.append(line)
    return lines


def checklist(lines):
    """Each `- [ ]` line with its indented continuation lines joined on: `{ indented, done, text }`."""
    items = []
    current = None
    for line in lines:
        match = CHECKBOX.match(line)
        if match:
            indent, mark, text = match.groups()
            current = {"indented": bool(indent), "done": mark != " ", "text": text.strip()}
            items.append(current)
        elif not line.strip() or not line[0].isspace():
            current = None
        elif current is not None:
            current["text"] += " " + line.strip()
    return items


def phase_title(text):
    bold = re.match(r"\*\*(.+?)\*\*", text)
    return bold.group(1) if bold else text.strip()


def after_bold(text):
    """What follows the bold title, without the comma or colon that joined it to the title."""
    bold = BOLD_START.match(text)
    return re.sub(r"^[,:;]\s*", "", bold.group(2).strip()) if bold else ""


def unwrapped(note):
    """`(dropped by the owner)` as `dropped by the owner`, and a leading dash or colon dropped."""
    note = re.sub(r"^[\s—–:,.-]+", "", note).strip()
    if note.startswith("(") and note.endswith(")") and note.count("(") == 1:
        return note[1:-1].strip()
    return note


def parse_step(text, done):
    """`**Built.** API first` and `Built (API first)` both read as the label Built and a note."""
    bold = BOLD_START.match(text)
    if bold:
        return {"label": bold.group(1).strip().rstrip(".:"), "done": done, "note": unwrapped(bold.group(2))}
    for name in STEP_NAMES:
        if text.lower().startswith(name.lower()):
            return {"label": name, "done": done, "note": unwrapped(text[len(name):])}
    return {"label": text, "done": done, "note": ""}


def parse_phases(readme):
    """The checkboxes under `## Phases`: a phase at the margin, its steps indented under it."""
    phases = []
    for item in checklist(section(readme, "Phases")):
        if not item["indented"]:
            phases.append({"title": phase_title(item["text"]), "done": item["done"],
                           "description": after_bold(item["text"]), "steps": []})
        elif phases:
            phases[-1]["steps"].append(parse_step(item["text"], item["done"]))
    return phases


def phase_progress(phase):
    if phase["done"]:
        return 1
    steps = phase["steps"]
    if not steps:
        return 0
    return sum(1 for step in steps if step["done"]) / len(steps)


def percent_done(phases):
    """Rounded down, so 100 means every phase is done."""
    if not phases:
        return 0
    return int(sum(phase_progress(phase) for phase in phases) * 100 / len(phases))


def feature_status(phases):
    if phases and all(phase["done"] for phase in phases):
        return "done"
    if any(phase["done"] or any(step["done"] for step in phase["steps"]) for phase in phases):
        return "in-progress"
    return "not-started"


def readme_title(readme):
    for line in readme.splitlines():
        if line.startswith("# "):
            return plain(line[2:])
    return None


def readme_description(readme):
    """The first paragraph after the `# ` title."""
    lines = readme.splitlines()
    for start, line in enumerate(lines):
        if line.startswith("# "):
            break
    else:
        return ""
    paragraph = []
    for line in lines[start + 1:]:
        if not line.strip():
            if paragraph:
                break
            continue
        if line.startswith("#") or CHECKBOX.match(line):
            break
        paragraph.append(line.strip())
    return plain(" ".join(paragraph))


def last_logged(progress):
    """The newest date that starts a line or a `###` heading under `## Log`."""
    dates = [match.group(1) for line in section(progress, "Log") for match in [LOG_DATE.match(line.strip())] if match]
    return max(dates) if dates else None


def open_findings(reviews):
    """reviews.md's unticked findings: the bold kind, then the rest."""
    findings = []
    for item in checklist(reviews.splitlines()):
        if item["done"]:
            continue
        bold = BOLD_START.match(item["text"])
        if bold:
            findings.append({"kind": bold.group(1).strip().rstrip(".:"), "text": bold.group(2).strip()})
        else:
            findings.append({"kind": "", "text": item["text"]})
    return findings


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


def open_tests(plan):
    """The plan's tests not complete yet, each with its group's title."""
    found = []
    for group in plan.get("groups", []):
        for test in group.get("tests", []):
            if not test.get("completedOn"):
                found.append({"id": test.get("id"), "title": test.get("title", ""), "steps": test.get("steps", []),
                              "expect": test.get("expect", ""), "group": group.get("title", "")})
    return found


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
