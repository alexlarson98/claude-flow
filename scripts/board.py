"""Serves the project board: board/index.html and the API it reads, described in board/CONTRACT.md.

    python board.py                  a free port, and opens the browser
    python board.py --port 8765 --repo PATH --no-browser

It listens on 127.0.0.1 only. Each run makes a token, carried by the link it prints and sent with every request,
so nothing else that can reach the port can read the repo's files or run its actions.
"""

import argparse
import hashlib
import hmac
import html
import json
import mimetypes
import os
import re
import secrets
import signal
import subprocess
import sys
import traceback
import webbrowser
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, unquote, urlsplit

import button_server
from feature_files import (ApiError, answer_question, answer_wording, backlog_epics, complete_test, feature_status,
                           last_logged, open_findings, open_tests, parse_decisions, parse_phases, percent_done,
                           progress_field, read_json, readme_description, readme_title, todo_sections,
                           waiting_questions, wording_answer)
from feature_status import open_counts
from settings import change_setting, manual_tests_on, settings_list, wording_on

PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOARD_FOLDER = os.path.join(PLUGIN_ROOT, "board")
FONTS_FOLDER = os.path.join(BOARD_FOLDER, "fonts")
FEATURES = os.path.join("docs", "features")
REPO_BOARD = os.path.join(".claude", "flow", "board")
PROJECT_FILE = os.path.join(".claude", "flow", "project.md")
TODO_FILE = os.path.join("docs", "todo.md")
BACKLOG_FILE = os.path.join("docs", "backlog.md")

ACTION_TIMEOUT = 120
OUTPUT_LINES = 200
MAX_BODY = 1_000_000
GIT_TIMEOUT = 10
# Long enough for a button server that is up to answer, short enough not to hold the page when it is down.
LATEST_COMMITS = 12
BRANCH_COMMITS = 100

BUILTIN_TABS = {"guide": "Guide", "features": "Features", "todo": "To do", "changes": "Changes", "not-started": "Not started",
                "settings": "Settings"}
OPTIONAL_TABS = {"tests": "Manual tests"}
# Ids no tab of a repo may take: `review` was a built-in tab until 0.6.1, and the page sends its links to Features;
# `usage` was an optional tab until 0.9.0.
RETIRED_TAB_IDS = {"review", "usage"}
HOOK_SCRIPTS = {
    "session-status.sh": "Prints the branch's feature, its next step and what is open, settings changed from their "
                         "defaults, then how big the last session got.",
}
STATIC_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
    ".woff2": "font/woff2",
    ".txt": "text/plain; charset=utf-8",
}

# The server answers requests on many threads; one change to a JSON file at a time keeps both changes.


def not_found(message="There is nothing here."):
    return ApiError(404, "not-found", message)


def read_text(path):
    with open(path, encoding="utf-8-sig") as f:
        return f.read()


def read_optional_text(path):
    return read_text(path) if os.path.isfile(path) else None


def inside(folder, name):
    """The file `name` in `folder`, or None when the name leads outside it."""
    folder = os.path.realpath(folder)
    path = os.path.realpath(os.path.join(folder, name))
    if os.path.commonpath([folder, path]) != folder or path == folder:
        return None
    return path


# --- Meta -------------------------------------------------------------------------------------------------

def plugin_manifest():
    return read_json(os.path.join(PLUGIN_ROOT, ".claude-plugin", "plugin.json")) or {}


def optional_tabs(root):
    path = os.path.join(root, REPO_BOARD, "board.json")
    settings = (read_json(path) if os.path.isfile(path) else None) or {}
    chosen = []
    for tab_id in settings.get("tabs", []):
        if tab_id in OPTIONAL_TABS and tab_id not in chosen:
            chosen.append(tab_id)
    return [{"id": tab_id, "title": OPTIONAL_TABS[tab_id], "kind": "builtin"} for tab_id in chosen]


def meta(root):
    tabs = [{"id": tab_id, "title": title, "kind": "builtin"} for tab_id, title in BUILTIN_TABS.items()]
    tabs += optional_tabs(root)
    tabs += [{"id": tab["id"], "title": tab["title"], "kind": "repo"} for tab in repo_tabs(root)]
    return {
        "repo": os.path.basename(os.path.normpath(root)),
        "branch": git(root, "branch", "--show-current"),
        "pluginVersion": plugin_manifest().get("version", ""),
        "tabs": tabs,
    }


# --- Guide ------------------------------------------------------------------------------------------------

def unquoted(value):
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def split_frontmatter(text):
    """The `key: value` lines between the opening `---` lines, and the Markdown after them."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    for end, line in enumerate(lines[1:], start=1):
        if line.strip() != "---":
            continue
        fields = {}
        for field in lines[1:end]:
            key, colon, value = field.partition(":")
            if colon and not field[:1].isspace():
                fields[key.strip()] = unquoted(value.strip())
        return fields, "\n".join(lines[end + 1:]).lstrip("\n")
    return {}, text


def part(path, fallback_name, source, invoke_prefix):
    fields, body = split_frontmatter(read_text(path))
    name = fields.get("name") or fallback_name
    return {
        "name": name,
        "invoke": invoke_prefix + name,
        "source": source,
        "description": fields.get("description", ""),
        "body": body,
    }


def skill_parts(folder, source, invoke_prefix):
    if not os.path.isdir(folder):
        return []
    parts = []
    for name in sorted(os.listdir(folder)):
        path = os.path.join(folder, name, "SKILL.md")
        if os.path.isfile(path):
            parts.append(part(path, name, source, invoke_prefix))
    return parts


def agent_parts(folder, source, invoke_prefix):
    if not os.path.isdir(folder):
        return []
    parts = []
    for name in sorted(os.listdir(folder)):
        path = os.path.join(folder, name)
        if name.endswith(".md") and os.path.isfile(path):
            parts.append(part(path, name[:-len(".md")], source, invoke_prefix))
    return parts


def hook_does(command):
    for script, does in HOOK_SCRIPTS.items():
        if script in command:
            return does
    return command


def hook_rows():
    config = read_json(os.path.join(PLUGIN_ROOT, "hooks", "hooks.json")) or {}
    rows = []
    for event, groups in config.get("hooks", {}).items():
        for group in groups:
            for hook in group.get("hooks", []):
                command = hook.get("command", "")
                rows.append({"event": event, "command": command, "does": hook_does(command)})
    return rows


def guide(root):
    plugin = plugin_manifest().get("name", "flow")
    repo_claude = os.path.join(root, ".claude")
    skills = (skill_parts(os.path.join(PLUGIN_ROOT, "skills"), "plugin", f"/{plugin}:")
              + skill_parts(os.path.join(repo_claude, "skills"), "repo", "/"))
    agents = (agent_parts(os.path.join(PLUGIN_ROOT, "agents"), "plugin", f"{plugin}:")
              + agent_parts(os.path.join(repo_claude, "agents"), "repo", ""))
    return {
        "skills": skills,
        "agents": agents,
        "hooks": hook_rows(),
        "project": read_optional_text(os.path.join(root, PROJECT_FILE)),
    }


# --- Features ---------------------------------------------------------------------------------------------

def feature_names(root):
    folder = os.path.join(root, FEATURES)
    if not os.path.isdir(folder):
        return []
    return sorted(name for name in os.listdir(folder) if os.path.isfile(os.path.join(folder, name, "README.md")))


def feature_folder(root, name):
    if name not in feature_names(root):
        raise ApiError(404, "unknown-feature", "There is no feature by that name.")
    return os.path.join(root, FEATURES, name)


def modified_date(path):
    return date.fromtimestamp(os.path.getmtime(path)).isoformat()


def is_branch_feature(branch, name):
    """The rule session-status.sh follows: the branch name after its first slash."""
    return bool(branch) and branch.split("/", 1)[-1] == name


def feature_tests(folder):
    path = os.path.join(folder, "manual-tests.json")
    plan = read_json(path) if os.path.isfile(path) else None
    return open_tests(plan) if isinstance(plan, dict) else []


def feature_questions(folder):
    path = os.path.join(folder, "questions.json")
    content = read_json(path) if os.path.isfile(path) else None
    return waiting_questions(content.get("questions", [])) if isinstance(content, dict) else []


def feature_summary(root, name, branch=None):
    folder = os.path.join(root, FEATURES, name)
    readme_path = os.path.join(folder, "README.md")
    progress_path = os.path.join(folder, "progress.md")
    readme = read_text(readme_path)
    progress = read_optional_text(progress_path) or ""
    phases = parse_phases(readme)
    updated_from = progress_path if os.path.isfile(progress_path) else readme_path
    return {
        "name": name,
        "title": readme_title(readme) or name,
        "description": readme_description(readme),
        "status": feature_status(phases),
        "percent": percent_done(phases),
        "updated": last_logged(progress) or modified_date(updated_from),
        "isBranch": is_branch_feature(branch, name),
        "currentPhase": progress_field(progress, "Current phase"),
        "nextStep": progress_field(progress, "Next step"),
        "phases": phases,
        "open": open_counts(folder, wording_on(root), manual_tests_on(root)),
        "reviews": open_findings(read_optional_text(os.path.join(folder, "reviews.md")) or ""),
        "tests": feature_tests(folder) if manual_tests_on(root) else [],
        "questions": feature_questions(folder),
        "decisions": parse_decisions(read_optional_text(os.path.join(folder, "decisions.md")) or ""),
    }


def features(root):
    branch = git(root, "branch", "--show-current")
    return [feature_summary(root, name, branch) for name in feature_names(root)]


def feature_files(root, file_name):
    """Each feature's copy of the file that reads as JSON, by feature name."""
    found = []
    for name in feature_names(root):
        path = os.path.join(root, FEATURES, name, file_name)
        content = read_json(path) if os.path.isfile(path) else None
        if content is not None:
            found.append((name, content))
    return found


def feature_json_path(root, feature, file_name):
    path = os.path.join(feature_folder(root, feature), file_name)
    if not os.path.isfile(path):
        raise ApiError(404, "no-file", f"That feature has no {file_name}.")
    return path


def post_test_complete(root, body):
    path = feature_json_path(root, body.get("feature"), "manual-tests.json")
    return complete_test(path, body.get("id"), body.get("done"))


def post_review_answer(root, body):
    path = feature_json_path(root, body.get("feature"), "wording-review.json")
    answer = wording_answer(body.get("choice"), body.get("text"), body.get("note"))
    return answer_wording(path, body.get("id"), answer)


def post_question_answer(root, body):
    path = feature_json_path(root, body.get("feature"), "questions.json")
    return answer_question(path, body.get("id"), body.get("choice"), body.get("text"), body.get("note"))


def settings(root):
    return {"settings": settings_list(root), "project": os.path.isfile(os.path.join(root, PROJECT_FILE))}


def post_setting(root, body):
    return {"settings": change_setting(root, body.get("id"), body.get("value")), "project": True}


def tests_list(root):
    if not manual_tests_on(root):
        return []
    return [{"feature": name, "plan": plan} for name, plan in feature_files(root, "manual-tests.json")]


def review_list(root):
    if not wording_on(root):
        return []
    return [{"feature": name, "entries": review.get("entries", [])}
            for name, review in feature_files(root, "wording-review.json")]


def questions_list(root):
    return [{"feature": name, "questions": content.get("questions", [])}
            for name, content in feature_files(root, "questions.json") if isinstance(content, dict)]


# --- To do, Not started and Changes ---------------------------------------------------------------------

def todo(root):
    return {"sections": todo_sections(read_optional_text(os.path.join(root, TODO_FILE)) or "")}


def started_features(root):
    """The features' folder names and titles, in lower case, which an epic with a feature already matches."""
    started = set()
    for name in feature_names(root):
        title = readme_title(read_text(os.path.join(root, FEATURES, name, "README.md")))
        started.update(text.lower() for text in (name, title) if text)
    return started


def backlog(root):
    text = read_optional_text(os.path.join(root, BACKLOG_FILE)) or ""
    return {"epics": backlog_epics(text, started_features(root))}


def find_repo_root():
    start = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    return os.path.normpath(git(start, "rev-parse", "--show-toplevel") or start)


def git(root, *args):
    """git's first line of output, or "" when git fails."""
    lines = git_lines(root, *args)
    return lines[0] if lines else ""


def git_lines(root, *args):
    """git's output as lines, or none when git fails or takes too long. Never takes the index lock: the page is
    read while commits are being made."""
    command = ["git", "--no-optional-locks", "-c", "core.quotePath=false", *args]
    try:
        result = subprocess.run(command, cwd=root, capture_output=True, text=True, encoding="utf-8",
                                errors="replace", stdin=subprocess.DEVNULL, timeout=GIT_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired):
        return []
    if result.returncode != 0:
        return []
    return [line for line in result.stdout.splitlines() if line.strip()]


def change_kind(status):
    if "?" in status or "A" in status:
        return "new"
    if "D" in status:
        return "deleted"
    return "changed"


def changed_file(line):
    """A `git status --porcelain` line, `XY path`; a rename reads `old -> new`."""
    path = line[3:].split(" -> ")[-1].strip().strip('"')
    return {"path": path, "change": change_kind(line[:2])}


def changed_areas(status_lines):
    """The files grouped by their top folder, `Root` for files at the top, areas by name."""
    areas = {}
    for line in status_lines:
        file = changed_file(line)
        area = file["path"].split("/", 1)[0] if "/" in file["path"] else "Root"
        areas.setdefault(area, []).append(file)
    return [{"name": name, "files": areas[name]} for name in sorted(areas)]


def default_branch(root):
    """The remote's default branch, such as `origin/main`, else a local `main` or `master`, else empty. The remote
    comes first because a local `main` is often behind it, which would list main's own commits as the branch's."""
    remote_head = git_lines(root, "symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD")
    if remote_head:
        return remote_head[0].strip()
    for ref in ("refs/remotes/origin/main", "refs/remotes/origin/master", "refs/heads/main", "refs/heads/master"):
        if git_lines(root, "rev-parse", "--verify", "--quiet", ref):
            return ref.split("/", 2)[-1]
    return ""


def commit_row(line):
    parts = line.split("\t", 2) + ["", ""]
    return {"hash": parts[0], "date": parts[1], "message": parts[2]}


def branch_commits(root, branch):
    """The branch's commits since it left the default branch, or the latest commits on the default branch itself."""
    log_format = ["--date=short", "--format=%h%x09%ad%x09%s"]
    base = default_branch(root)
    base_name = base.split("/", 1)[-1] if base.startswith("origin/") else base
    if base and branch and branch != base_name:
        fork = git_lines(root, "merge-base", "HEAD", base)
        if fork:
            log = git_lines(root, "log", f"--max-count={BRANCH_COMMITS}", *log_format, f"{fork[0].strip()}..HEAD")
            return base_name, [commit_row(line) for line in log]
    log = git_lines(root, "log", f"--max-count={LATEST_COMMITS}", *log_format)
    return "", [commit_row(line) for line in log]


def changes(root):
    branch_line = git_lines(root, "branch", "--show-current")
    branch = branch_line[0].strip() if branch_line else ""
    status = git_lines(root, "status", "--porcelain", "--untracked-files=all")
    base, commits = branch_commits(root, branch)
    return {"branch": branch, "base": base, "uncommitted": changed_areas(status), "commits": commits}



# --- Repo tabs and actions --------------------------------------------------------------------------------

TAB_FORMATS = {".md": "markdown", ".html": "html"}


def tab_title(text, tab_format):
    if tab_format == "markdown":
        heading = re.search(r"^# (.+)$", text, re.M)
        return heading.group(1).strip() if heading else None
    title = re.search(r"<title[^>]*>(.*?)</title>", text, re.I | re.S)
    return html.unescape(title.group(1)).strip() if title else None


def unique_id(tab_id, taken):
    """`tab_id`, or `tab_id-2`, `-3` and on when a built-in or earlier tab has it."""
    candidate = tab_id
    number = 2
    while candidate in taken:
        candidate = f"{tab_id}-{number}"
        number += 1
    return candidate


def repo_tabs(root):
    """Each .md or .html file in the repo's board folder, by file name. A leading `10-` orders it and is dropped."""
    folder = os.path.join(root, REPO_BOARD)
    if not os.path.isdir(folder):
        return []
    tabs = []
    taken = {*BUILTIN_TABS, *OPTIONAL_TABS, *RETIRED_TAB_IDS}
    for name in sorted(os.listdir(folder)):
        stem, extension = os.path.splitext(name)
        tab_format = TAB_FORMATS.get(extension.lower())
        path = os.path.join(folder, name)
        if not tab_format or not os.path.isfile(path):
            continue
        tab_id = unique_id(re.sub(r"^\d+-", "", stem), taken)
        taken.add(tab_id)
        title = tab_title(read_text(path), tab_format) or tab_id
        tabs.append({"id": tab_id, "title": title, "format": tab_format, "file": name, "path": path})
    return tabs


def repo_tab(root, tab_id):
    for tab in repo_tabs(root):
        if tab["id"] != tab_id:
            continue
        if tab["format"] == "html":
            content = "/repo-tab/" + quote(tab["file"])
        else:
            content = read_text(tab["path"])
        return {"id": tab["id"], "title": tab["title"], "format": tab["format"], "content": content}
    raise not_found("There is no tab by that name.")


def repo_board_file(root, name):
    """A file from the repo's board folder. Its JSON files stay out of reach, since actions.json holds commands."""
    path = inside(os.path.join(root, REPO_BOARD), name)
    if path is None:
        raise ApiError(403, "outside-board", "Only files in .claude/flow/board/ can be shown.")
    if not os.path.isfile(path) or path.lower().endswith(".json"):
        raise not_found()
    return path


def read_actions_file(root):
    path = os.path.join(root, REPO_BOARD, "actions.json")
    if not os.path.isfile(path):
        return {}
    content = read_json(path)
    if not isinstance(content, dict):
        raise ApiError(500, "invalid-json", "actions.json is not valid JSON.")
    return content


def read_actions(root):
    return read_actions_file(root).get("actions", [])


def button_server_of(root):
    return button_server.configured(read_actions_file(root).get("server"))


def action_list(root):
    """The repo's commands, never a command itself, and whether it has a button server. The server isn't called here,
    so the page draws without waiting on it: `/api/server-buttons` asks it."""
    actions = [{"id": action["id"], "label": action.get("label", action["id"]), "tab": action.get("tab", "guide"),
                "confirm": action.get("confirm"), "inputs": [], "source": "command"}
               for action in read_actions(root)]
    try:
        server = button_server_of(root)
    except ApiError as error:
        return {"actions": actions, "server": {"start": "", "hasStatus": False, "error": error.message}}
    if server is None:
        return {"actions": actions, "server": None}
    return {"actions": actions, "server": {"start": server["start"], "hasStatus": bool(server["status"]), "error": None}}


def server_button_list(root):
    """The button server's buttons whose ids no command has: `{ buttons, reachable }`."""
    server = button_server_of(root)
    if server is None:
        return {"buttons": [], "reachable": False}
    found, reachable = button_server.buttons(server)
    taken = {action.get("id") for action in read_actions(root)}
    return {"buttons": [button for button in found if button["id"] not in taken], "reachable": reachable}


def server_status(root):
    """What the button server says about the app now. Empty and unreachable without a status URL."""
    server = button_server_of(root)
    if server is None or not server["status"]:
        return {"items": [], "buttons": [], "reachable": False}
    return button_server.state(server)


def kill_tree(process):
    """The shell's children too, or a command they started would hold the output open past the limit."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True)
    else:
        os.killpg(process.pid, signal.SIGKILL)


def run_command(command, folder):
    process = subprocess.Popen(command, shell=True, cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, start_new_session=os.name != "nt")
    try:
        output, _ = process.communicate(timeout=ACTION_TIMEOUT)
        exit_code = process.returncode
        stopped = ""
    except subprocess.TimeoutExpired:
        kill_tree(process)
        output, _ = process.communicate()
        exit_code = None
        stopped = f"\nStopped after {ACTION_TIMEOUT} seconds."

    text = output.decode("utf-8", errors="replace") + stopped
    last_lines = text.splitlines()[-OUTPUT_LINES:]
    return {"exitCode": exit_code, "output": "\n".join(last_lines)}


def run_action(root, action_id, body=None):
    for action in read_actions(root):
        if action.get("id") == action_id:
            return run_command(action["command"], root)
    server = button_server_of(root)
    if server is None:
        raise ApiError(404, "unknown-action", "There is no action by that name.")
    inputs = (body or {}).get("inputs") or {}
    if not isinstance(inputs, dict):
        raise ApiError(400, "bad-inputs", "The inputs must be an object.")
    return button_server.press(server, action_id, inputs)


# --- Stamp ------------------------------------------------------------------------------------------------

# What the board reads, under the repo and under the plugin. A change to any of them changes the stamp.
STAMPED_REPO_PATHS = (FEATURES, TODO_FILE, BACKLOG_FILE, os.path.join(".claude", "flow"),
                      os.path.join(".claude", "skills"), os.path.join(".claude", "agents"))
STAMPED_PLUGIN_PATHS = ("skills", "agents", "hooks", ".claude-plugin")


def file_marks(base, relative):
    """`path mtime size` for the file, or for each file under the folder; nothing when it is missing."""
    top = os.path.join(base, relative)
    if os.path.isfile(top):
        paths = [top]
    else:
        paths = [os.path.join(folder, name) for folder, _, names in os.walk(top) for name in names]
    marks = []
    for path in sorted(paths):
        try:
            info = os.stat(path)
        except OSError:
            continue
        marks.append(f"{path} {info.st_mtime_ns} {info.st_size}")
    return marks


def stamp(root):
    """`{ stamp }`, which changes whenever something the board shows may have: the page asks for it every few
    seconds and reads the rest again only when it changes."""
    marks = [mark for relative in STAMPED_REPO_PATHS for mark in file_marks(root, relative)]
    marks += [mark for relative in STAMPED_PLUGIN_PATHS for mark in file_marks(PLUGIN_ROOT, relative)]
    marks += git_lines(root, "rev-parse", "HEAD")
    marks += git_lines(root, "branch", "--show-current")
    marks += git_lines(root, "status", "--porcelain", "--untracked-files=all")
    return {"stamp": hashlib.sha256("\n".join(marks).encode("utf-8", errors="replace")).hexdigest()[:16]}


# --- The server -------------------------------------------------------------------------------------------

GET_ROUTES = {
    "/api/meta": meta,
    "/api/guide": guide,
    "/api/features": features,
    "/api/tests": tests_list,
    "/api/review": review_list,
    "/api/questions": questions_list,
    "/api/actions": action_list,
    "/api/server-buttons": server_button_list,
    "/api/state": server_status,
    "/api/todo": todo,
    "/api/changes": changes,
    "/api/backlog": backlog,
    "/api/stamp": stamp,
    "/api/settings": settings,
}
POST_ROUTES = {
    "/api/tests/complete": post_test_complete,
    "/api/review/answer": post_review_answer,
    "/api/questions/answer": post_question_answer,
    "/api/settings": post_setting,
}


NO_TOKEN_PAGE = "<!DOCTYPE html><title>Board</title><p>Open the board from the link /flow:board printed.</p>"


def board_page(token):
    path = os.path.join(BOARD_FOLDER, "index.html")
    if not os.path.isfile(path):
        raise not_found("board/index.html is missing from the plugin.")
    page = read_text(path)
    script = f'<script>window.FLOW_TOKEN="{token}"</script>'
    head_end = re.search(r"</head>", page, re.I)
    if not head_end:
        return script + page
    return page[:head_end.start()] + script + page[head_end.start():]


def board_file(name, folder=BOARD_FOLDER):
    path = inside(folder, name)
    if path is None or not os.path.isfile(path) or os.path.splitext(path)[1].lower() not in STATIC_TYPES:
        raise not_found()
    return path


class BoardServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, repo, port=0):
        super().__init__(("127.0.0.1", port), BoardHandler)
        self.repo = repo
        self.token = secrets.token_urlsafe(32)

    @property
    def port(self):
        return self.server_address[1]

    def token_matches(self, sent):
        return hmac.compare_digest(sent.encode("utf-8", errors="replace"), self.token.encode())

    def allowed_hosts(self):
        return {f"127.0.0.1:{self.port}", f"localhost:{self.port}"}


class BoardHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.answer(self.get)

    def do_POST(self):
        self.answer(self.post)

    def log_message(self, format, *args):
        pass

    def answer(self, route):
        try:
            # A page on another site can point its own name at 127.0.0.1; its requests carry that name.
            if self.headers.get("Host") not in self.server.allowed_hosts():
                raise ApiError(403, "bad-host", "The board only answers on 127.0.0.1 or localhost.")
            route(urlsplit(self.path))
        except ApiError as error:
            self.send_json(error.status, {"error": error.error, "message": error.message})
        except Exception:
            traceback.print_exc()
            self.send_json(500, {"error": "server-error", "message": "The board server failed. See its window."})

    def get(self, url):
        path = url.path
        query_token = parse_qs(url.query).get("token", [""])[0]
        if path.startswith("/api/"):
            self.check_token(self.headers.get("X-Flow-Token", ""))
        elif path.startswith("/repo-tab/"):
            self.check_token(query_token)
        elif path.startswith("/fonts/"):
            # @font-face requests can't carry the token, and the fonts are the plugin's own, so they go without it.
            self.send_file(board_file(unquote(path[len("/fonts/"):]), FONTS_FOLDER))
            return
        elif path in ("/", "/index.html"):
            if not self.server.token_matches(query_token):
                self.send_bytes(403, NO_TOKEN_PAGE.encode("utf-8"), STATIC_TYPES[".html"])
                return
        else:
            self.check_token(query_token)

        root = self.server.repo
        if path in GET_ROUTES:
            self.send_json(200, GET_ROUTES[path](root))
        elif path.startswith("/api/tab/"):
            self.send_json(200, repo_tab(root, unquote(path[len("/api/tab/"):])))
        elif path.startswith("/api/"):
            raise not_found()
        elif path.startswith("/repo-tab/"):
            self.send_file(repo_board_file(root, unquote(path[len("/repo-tab/"):])))
        elif path in ("/", "/index.html"):
            self.send_bytes(200, board_page(self.server.token).encode("utf-8"), STATIC_TYPES[".html"])
        else:
            self.send_file(board_file(unquote(path[1:])))

    def post(self, url):
        path = url.path
        self.check_token(self.headers.get("X-Flow-Token", ""))
        root = self.server.repo
        body = self.read_body()
        if path in POST_ROUTES:
            self.send_json(200, POST_ROUTES[path](root, body))
        elif path.startswith("/api/actions/"):
            self.send_json(200, run_action(root, unquote(path[len("/api/actions/"):]), body))
        else:
            raise not_found()

    def check_token(self, sent):
        if not self.server.token_matches(sent):
            raise ApiError(403, "bad-token", "Open the board again from the link /flow:board printed.")

    def read_body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            raise ApiError(413, "too-large", "That request is too large.")
        if not length:
            return {}
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except ValueError:
            raise ApiError(400, "bad-json", "The request body is not valid JSON.")
        if not isinstance(body, dict):
            raise ApiError(400, "bad-json", "The request body must be a JSON object.")
        return body

    def send_json(self, status, content):
        body = json.dumps(content, ensure_ascii=False).encode("utf-8")
        self.send_bytes(status, body, "application/json; charset=utf-8")

    def send_file(self, path):
        extension = os.path.splitext(path)[1].lower()
        content_type = STATIC_TYPES.get(extension) or mimetypes.guess_type(path)[0] or "application/octet-stream"
        with open(path, "rb") as f:
            self.send_bytes(200, f.read(), content_type)

    def send_bytes(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--repo")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    root = os.path.abspath(args.repo) if args.repo else find_repo_root()
    server = BoardServer(root, args.port)
    url = f"http://127.0.0.1:{server.port}/?token={server.token}"
    print(f"Board: {url}", flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    sys.exit(main())
