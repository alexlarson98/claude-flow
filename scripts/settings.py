"""The project's flow settings: the table under `## Settings` in .claude/flow/project.md.

    python settings.py [root]   prints the settings changed from their defaults, for the session-start status

A setting missing from the table, or set to a value it can't take, has its default. The session status, the
board and /flow:feature all read the settings from here, so each one has a single home.
"""

import os
import re
import sys
import threading

from feature_files import ApiError

PROJECT_FILE = os.path.join(".claude", "flow", "project.md")
MODELS = ("sonnet", "opus", "haiku", "main")

# id: (the name in the table, the values it can take, the default, what it does).
SETTINGS = {
    "scout-model": ("code-scout model", MODELS, "sonnet",
                    "The model flow:code-scout runs on. `main` is the model the session runs on."),
    "reviewer-model": ("phase-reviewer model", MODELS, "sonnet",
                       "The model flow:phase-reviewer runs on."),
    "release-model": ("release-check model", MODELS, "main",
                      "The model flow:release-check runs on, once per feature."),
    "scout-small": ("code-scout on small phases", ("skip", "run"), "skip",
                    "Whether a small phase gets its own code-scout run, or Claude searches the code itself."),
    "questions": ("Questions on the board", ("all", "later only"), "all",
                  "Every question Claude asks goes on the board, or only those you'll answer later."),
    "wording": ("Wording review", ("on", "off"), "on",
                "Whether Claude puts a screen's wording up for you to review."),
    "manual-tests": ("Manual tests", ("on", "off"), "on",
                     "Whether Claude writes manual tests for you to run by hand before the final review."),
    "commit-phases": ("Commit phases", ("ask", "auto"), "ask",
                      "Whether a phase that passes its review waits for your yes to commit, or is committed and "
                      "pushed at once."),
    "low-token": ("Low token mode", ("off", "on"), "off",
                  "When on, every agent runs on Sonnet and Claude suggests `/model sonnet` for the session."),
    "away-reach": ("Step away reach", ("every phase left", "this phase"), "every phase left",
                   "How far /flow:step-away goes while you're away, unless you say otherwise before you leave."),
    "away-commits": ("Step away commits", ("commit", "uncommitted", "commit and push"), "commit",
                     "What /flow:step-away does with a phase that passes its review. `commit` never pushes."),
}

SECTION = re.compile(r"^## Settings[ \t]*$", re.M)
NEXT_SECTION = re.compile(r"^## ", re.M)
ROW = re.compile(r"^\|([^|]*)\|([^|]*)\|")


def section_span(text):
    """Where the Settings section's body starts and ends, or None."""
    heading = SECTION.search(text)
    if not heading:
        return None
    following = NEXT_SECTION.search(text, heading.end())
    return heading.end(), following.start() if following else len(text)


def id_of(name):
    wanted = name.strip().lower()
    for setting_id, (setting_name, *_) in SETTINGS.items():
        if setting_name.lower() == wanted:
            return setting_id
    return None


def written_values(text):
    """The values the table sets, by id, as written. Rows for unknown settings are left out."""
    span = section_span(text)
    if not span:
        return {}
    values = {}
    for line in text[span[0]:span[1]].splitlines():
        row = ROW.match(line.strip())
        setting_id = row and id_of(row.group(1))
        if setting_id:
            values[setting_id] = row.group(2).strip().strip("`").lower()
    return values


def read_project(root):
    path = os.path.join(root, PROJECT_FILE)
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8-sig") as f:
        return f.read()


def settings_list(root):
    """Every setting: `{ id, name, value, default, options, does, written }`. `written` is the table's value
    when it isn't one the setting takes, else null."""
    text = read_project(root)
    written = written_values(text or "")
    found = []
    for setting_id, (name, options, default, does) in SETTINGS.items():
        value = written.get(setting_id)
        found.append({"id": setting_id, "name": name, "value": value if value in options else default,
                      "default": default, "options": list(options), "does": does,
                      "written": value if value is not None and value not in options else None})
    return found


def values(root):
    """Each setting's value, by id."""
    return {setting["id"]: setting["value"] for setting in settings_list(root)}


def wording_on(root):
    return values(root)["wording"] == "on"


def manual_tests_on(root):
    return values(root)["manual-tests"] == "on"


def summary_line(root):
    """For the session-start status: the settings that differ from their defaults, and a warning for a value
    that can't be used. Nothing when every setting has its default, so a session starts quietly."""
    found = settings_list(root)
    changed = [f"{setting['name']}: {setting['value']}" for setting in found if setting["value"] != setting["default"]]
    lines = []
    if changed:
        lines.append("Settings changed from their defaults, in .claude/flow/project.md: " + "; ".join(changed) + ".")
    if any(setting["id"] == "low-token" and setting["value"] == "on" for setting in found):
        lines.append("Low token mode is on: start every agent on sonnet, and suggest /model sonnet to the owner if "
                     "the session runs on another model.")
    for setting in found:
        if setting["written"] is not None:
            lines.append(f"Setting '{setting['name']}' is '{setting['written']}', which it can't take "
                         f"({', '.join(setting['options'])}); using '{setting['value']}'.")
    return "\n".join(lines)


# --- Changing a setting from the board ------------------------------------------------------------------

WRITE_LOCK = threading.Lock()
TABLE_HEAD = "| Setting | Value |\n|---|---|\n"
NEW_SECTION = ("## Settings\n\nChange one here or on the board's Settings tab. A setting left out has its "
               "default.\n\n")


def with_value(text, setting_id, value):
    """The project file's text with the setting's row set to the value, adding the row or the section if needed."""
    name = SETTINGS[setting_id][0]
    row = f"| {name} | {value} |"
    span = section_span(text)
    if not span:
        separator = "" if text.endswith("\n\n") else ("\n" if text.endswith("\n") else "\n\n")
        return text + separator + NEW_SECTION + TABLE_HEAD + row + "\n"

    body = text[span[0]:span[1]]
    lines = body.split("\n")
    table_rows = [index for index, line in enumerate(lines) if line.strip().startswith("|")]
    for index in table_rows:
        match = ROW.match(lines[index].strip())
        if match and id_of(match.group(1)) == setting_id:
            lines[index] = row
            return text[:span[0]] + "\n".join(lines) + text[span[1]:]
    if not table_rows:
        ending = "\n\n" if span[1] < len(text) else "\n"
        return text[:span[0]] + body.rstrip("\n") + "\n\n" + TABLE_HEAD + row + ending + text[span[1]:]
    lines.insert(table_rows[-1] + 1, row)
    return text[:span[0]] + "\n".join(lines) + text[span[1]:]


def change_setting(root, setting_id, value):
    """Writes the setting to project.md, keeping the file's line endings. Answers every setting."""
    if setting_id not in SETTINGS:
        raise ApiError(404, "unknown-setting", "There is no setting with that id.")
    options = SETTINGS[setting_id][1]
    if value not in options:
        raise ApiError(400, "bad-value", f"Pick one of: {', '.join(options)}.")
    path = os.path.join(root, PROJECT_FILE)
    if not os.path.isfile(path):
        raise ApiError(404, "no-project", "This repo has no .claude/flow/project.md. Run /flow:init in Claude Code.")
    with WRITE_LOCK:
        with open(path, "rb") as f:
            raw = f.read()
        bom = raw.startswith(b"\xef\xbb\xbf")
        text = raw.decode("utf-8-sig")
        crlf = "\r\n" in text
        changed = with_value(text.replace("\r\n", "\n"), setting_id, value)
        if crlf:
            changed = changed.replace("\n", "\r\n")
        temporary = path + ".tmp"
        with open(temporary, "wb") as f:
            f.write((b"\xef\xbb\xbf" if bom else b"") + changed.encode("utf-8"))
        os.replace(temporary, path)
    return settings_list(root)


if __name__ == "__main__":
    line = summary_line(sys.argv[1] if len(sys.argv) > 1 else ".")
    if line:
        print(line)
