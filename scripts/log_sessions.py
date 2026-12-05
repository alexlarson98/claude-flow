"""Writes one file per Claude Code session of the repo to docs/ai-usage/sessions/.

A file holds counts and names only: never what was said, never a path outside the repo.

    python log_sessions.py --hook start   SessionStart: note the framework version, log what is new, report the last session
    python log_sessions.py --hook end     SessionEnd: log the session that ended
    python log_sessions.py --all          also log sessions whose last branch is not the current one (a backfill)
    python log_sessions.py --report-last  print the last session's size
    python log_sessions.py --framework-version  print the version the next session will log
    python log_sessions.py --all --refresh  log every session again, such as after a new field. This rewrites
                                          other branches' files too; a merge conflict there heals on the next run

Only the functions under "Claude Code's records" know the record format. When an update changes it, fix
them and rerun with --all.
"""

import argparse
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import threading
from collections import Counter, defaultdict
from datetime import datetime
from functools import lru_cache

LOG_DIR = os.path.join("docs", "ai-usage", "sessions")

# Past either limit, the status warns that the session ran too long. One phase should fit well within both.
REQUEST_LIMIT = 450
COMPACTION_LIMIT = 0

# The repo's own files that shape a session. The plugin itself counts by its version, since it lives outside
# the repo. A repo can add paths, one per line, in .claude/flow/framework-paths.
FRAMEWORK_PATHS = [
    "CLAUDE.md",
    ".claude/settings.json",
    ".claude/skills",
    ".claude/agents",
    ".claude/flow",
]
EXTRA_FRAMEWORK_PATHS = os.path.join(".claude", "flow", "framework-paths")
PLUGIN_MANIFEST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".claude-plugin", "plugin.json")


# --- The repo ---------------------------------------------------------------------------------------------

def git(folder, *args):
    try:
        result = subprocess.run(["git", *args], cwd=folder, capture_output=True, text=True,
                                stdin=subprocess.DEVNULL)  # shared with a stdin reader, it blocks on Windows
    except OSError:
        return ""  # the folder is gone, such as a removed worktree
    return result.stdout.strip()


@lru_cache(maxsize=None)
def worktree_root(folder):
    return git(folder, "rev-parse", "--show-toplevel") or folder


def find_repo_root():
    start = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    return os.path.normpath(git(start, "rev-parse", "--show-toplevel") or start)


def framework_version(root):
    """A short hash of the plugin's version and the repo's framework files, so sessions before and after a
    change can be compared."""
    digest = hashlib.sha1(plugin_version().encode() + b"\0")
    for path in sorted(framework_files(root)):
        with open(os.path.join(root, path), "rb") as f:
            content = f.read().replace(b"\r\n", b"\n")
        digest.update(path.encode() + b"\0" + content + b"\0")
    return digest.hexdigest()[:8]


def plugin_version():
    try:
        with open(PLUGIN_MANIFEST, encoding="utf-8") as f:
            return json.load(f).get("version", "")
    except (OSError, ValueError):
        return ""


def framework_paths(root):
    extra = os.path.join(root, EXTRA_FRAMEWORK_PATHS)
    if not os.path.isfile(extra):
        return FRAMEWORK_PATHS
    with open(extra, encoding="utf-8") as f:
        added = [line.strip() for line in f if line.strip() and not line.startswith("#")]
    return FRAMEWORK_PATHS + added


def framework_files(root):
    for entry in framework_paths(root):
        full = os.path.join(root, entry)
        if os.path.isfile(full):
            yield entry
        for folder, subfolders, files in os.walk(full):
            subfolders[:] = [s for s in subfolders if s != "__pycache__"]
            for name in files:
                relative = os.path.relpath(os.path.join(folder, name), root)
                yield relative.replace(os.sep, "/")


def feature_and_phase(root, branch):
    feature = branch.split("/", 1)[-1] if branch else None
    progress = os.path.join(root, "docs", "features", feature or "", "progress.md")
    if not feature or not os.path.isfile(progress):
        return None, None
    with open(progress, encoding="utf-8") as f:
        match = re.search(r"^\*\*Current phase:\*\*\s*(\d+)", f.read(), re.M)
    return feature, match.group(1) if match else None


# --- Claude Code's records ----------------------------------------------------------------------------------

def records_folders(root):
    """Claude Code keeps each folder's sessions under a name made from its path. Every worktree of the repo counts."""
    config = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    projects = os.path.join(config, "projects")
    if not os.path.isdir(projects):
        return []
    by_lower_name = {name.lower(): os.path.join(projects, name) for name in os.listdir(projects)}

    worktrees = [line[len("worktree "):] for line in git(root, "worktree", "list", "--porcelain").splitlines()
                 if line.startswith("worktree ")]
    folders = []
    for worktree in worktrees or [root]:
        name = re.sub(r"[^A-Za-z0-9]", "-", worktree).lower()
        if name in by_lower_name:
            folders.append(by_lower_name[name])
    return folders


def read_records(path):
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                yield json.loads(line)
            except ValueError:
                continue  # a line still being written


def tokens_of(usage):
    return {
        "input": usage.get("input_tokens", 0),
        "cacheWrite": usage.get("cache_creation_input_tokens", 0),
        "cacheRead": usage.get("cache_read_input_tokens", 0),
        "output": usage.get("output_tokens", 0),
    }


def result_size(content):
    if isinstance(content, str):
        return len(content)
    return sum(len(block.get("text") or "") for block in content or [])


def image_size(block):
    return len((block.get("source") or {}).get("data") or "")


def image_blocks(content):
    if isinstance(content, str):
        return []
    return [block for block in content or [] if block.get("type") == "image"]


# Commands that print a file, and the options of each that take a value.
SHELL_READERS = {
    "cat": set(),
    "head": {"-n", "-c"},
    "tail": {"-n", "-c"},
    "sed": {"-e", "-f"},
    "get-content": {"-path", "-totalcount", "-tail", "-head", "-encoding", "-first", "-last"},
    "gc": {"-path", "-totalcount", "-tail", "-head", "-encoding", "-first", "-last"},
}
COMMAND_BREAKS = {";", "&&", "||", "|", "&", "(", ")", "\n"}


def windows_path(path):
    """Git Bash names drive C as /c."""
    match = re.match(r"^/([a-zA-Z])/(.*)$", path)
    return f"{match.group(1)}:/{match.group(2)}" if match else path


def split_commands(command):
    """The words of each simple command, stopping at a heredoc: its body is text, not commands."""
    lines = []
    for line in command.splitlines():
        lines.append(line)
        if "<<" in line:
            break
    text = " ; ".join(lines).replace("\\", "/")
    try:
        lexer = shlex.shlex(text, posix=True, punctuation_chars=";&|()")
        lexer.whitespace_split = True
        words = list(lexer)
    except ValueError:
        return []  # unbalanced quotes: not worth guessing

    commands = [[]]
    for word in words:
        if word in COMMAND_BREAKS:
            commands.append([])
        else:
            commands[-1].append(word)
    return [words for words in commands if words]


def files_named(words):
    """The files a reader command names. sed's first plain word is its script, unless -e or -f gave one."""
    reader = words[0].lower()
    takes_value = SHELL_READERS[reader]
    script_given = reader != "sed"
    files = []
    skip_next = False
    for word in words[1:]:
        if skip_next:
            skip_next = False
            continue
        if ">" in word or "<" in word:
            break  # a redirection
        if word.startswith("-"):
            if reader == "sed" and word.startswith("-i"):
                return []  # editing in place, not reading
            if reader == "sed" and word in ("-e", "-f"):
                script_given = True
            skip_next = word.lower() in takes_value
            continue
        if not script_given:
            script_given = True
            continue
        files.append(word)
    return files


def shell_reads(command, folder):
    """The files a shell command prints with cat, head, tail, sed or Get-Content, as full paths. Anything
    cleverer, such as a glob or a path in a variable, isn't counted."""
    paths = []
    for words in split_commands(command):
        if words[0] == "cd" and len(words) == 2:
            folder = os.path.join(folder or "", windows_path(words[1]))
            continue
        if words[0].lower() not in SHELL_READERS:
            continue
        for name in files_named(words):
            if any(character in name for character in "*?$`"):
                continue
            paths.append(os.path.join(folder or "", windows_path(name)))
    return paths


def repo_relative(path, root):
    if not path or not root:
        return None
    path = os.path.normpath(path)
    root = os.path.normpath(root)
    if not os.path.normcase(path).startswith(os.path.normcase(root) + os.sep):
        return None
    return path[len(root) + 1:].replace(os.sep, "/")


class Requests:
    """Counts each API request once: one reply can span several records with the same requestId."""

    def __init__(self):
        self.seen = set()
        self.tokens = Counter()
        self.peak_context = 0
        self.models = Counter()

    def add(self, record):
        message = record.get("message") or {}
        usage = message.get("usage")
        request_id = record.get("requestId") or record.get("uuid")
        if not usage or request_id in self.seen:
            return
        self.seen.add(request_id)
        tokens = tokens_of(usage)
        self.tokens.update(tokens)
        context = tokens["input"] + tokens["cacheWrite"] + tokens["cacheRead"]
        self.peak_context = max(self.peak_context, context)
        if message.get("model"):
            self.models[message["model"]] += 1

    def summary(self):
        return {
            "requests": len(self.seen),
            "peakContext": self.peak_context,
            "tokens": {kind: self.tokens[kind] for kind in ("input", "cacheWrite", "cacheRead", "output")},
        }


def parse_session(path):
    requests = Requests()
    branches = []
    versions = set()
    timestamps = []
    cwd = None
    compactions = []
    skills = Counter()
    agent_calls = Counter()
    tool_by_call = {}
    path_by_call = {}
    shell_paths_by_call = {}
    output_by_tool = defaultdict(lambda: {"calls": 0, "chars": 0})
    read_results = []
    images = {"count": 0, "chars": 0}

    for record in read_records(path):
        kind = record.get("type")
        if record.get("timestamp"):
            timestamps.append(record["timestamp"])
        if record.get("gitBranch") and (not branches or branches[-1] != record["gitBranch"]):
            branches.append(record["gitBranch"])
        if record.get("version"):
            versions.add(record["version"])
        if record.get("cwd") and not cwd:
            cwd = record["cwd"]

        if kind == "system" and record.get("subtype") == "compact_boundary":
            meta = record.get("compactMetadata") or {}
            compactions.append({"trigger": meta.get("trigger"), "preTokens": meta.get("preTokens")})

        if kind == "assistant":
            requests.add(record)
            for block in (record.get("message") or {}).get("content") or []:
                if block.get("type") != "tool_use":
                    continue
                name = block.get("name")
                tool_input = block.get("input") or {}
                tool_by_call[block.get("id")] = name
                if name == "Skill" and tool_input.get("skill"):
                    skills[tool_input["skill"]] += 1
                if name in ("Agent", "Task"):
                    agent_calls[tool_input.get("subagent_type") or "general-purpose"] += 1
                if name == "Read":
                    path_by_call[block.get("id")] = tool_input.get("file_path")
                if name in ("Bash", "PowerShell"):
                    folder = record.get("cwd") or cwd
                    shell_paths_by_call[block.get("id")] = shell_reads(tool_input.get("command") or "", folder)

        if kind == "user":
            content = (record.get("message") or {}).get("content")
            if isinstance(content, str):
                content = [{"type": "text", "text": content}]
            for block in content or []:
                if block.get("type") == "image":
                    images["count"] += 1
                    images["chars"] += image_size(block)
                if block.get("type") == "text":
                    for command in re.findall(r"<command-name>/?([\w:.-]+)</command-name>", block.get("text") or ""):
                        skills[command] += 1
                if block.get("type") != "tool_result":
                    continue
                call = block.get("tool_use_id")
                name = tool_by_call.get(call, "unknown")
                size = result_size(block.get("content"))
                output_by_tool[name]["calls"] += 1
                output_by_tool[name]["chars"] += size
                if call in path_by_call:
                    read_results.append((path_by_call[call], size))
                # One command can print several files; its output is shared between them evenly.
                shell_paths = shell_paths_by_call.get(call) or []
                for shell_path in shell_paths:
                    read_results.append((shell_path, size // len(shell_paths)))
                for image in image_blocks(block.get("content")):
                    images["count"] += 1
                    images["chars"] += image_size(image)

    root = worktree_root(cwd) if cwd else None
    reads = defaultdict(lambda: {"reads": 0, "chars": 0})
    reads_outside_repo = 0
    for read_path, size in read_results:
        relative = repo_relative(read_path, root)
        if relative:
            reads[relative]["reads"] += 1
            reads[relative]["chars"] += size
        else:
            reads_outside_repo += 1

    session = {
        "start": min(timestamps) if timestamps else None,
        "end": max(timestamps) if timestamps else None,
        "branch": branches[-1] if branches else None,
        "branches": branches if len(set(branches)) > 1 else None,
        "claudeCodeVersions": sorted(versions),
        "model": requests.models.most_common(1)[0][0] if requests.models else None,
        **requests.summary(),
        "compactions": compactions,
        "skills": dict(sorted(skills.items())),
        "agentCalls": dict(sorted(agent_calls.items())),
        "agents": parse_agents(path),
        "outputByTool": dict(sorted(output_by_tool.items(), key=lambda item: -item[1]["chars"])),
        "filesRead": dict(sorted(reads.items(), key=lambda item: -item[1]["chars"])),
        "readsOutsideRepo": reads_outside_repo,
        "imagesRead": images if images["count"] else None,
    }
    return {key: value for key, value in session.items() if value is not None}


def parse_agents(session_path):
    folder = os.path.join(session_path[:-len(".jsonl")], "subagents")
    if not os.path.isdir(folder):
        return []
    agents = []
    for name in sorted(os.listdir(folder)):
        if not name.endswith(".jsonl"):
            continue
        meta = {}
        meta_path = os.path.join(folder, name[:-len(".jsonl")] + ".meta.json")
        if os.path.isfile(meta_path):
            with open(meta_path, encoding="utf-8") as f:
                meta = json.load(f)
        requests = Requests()
        for record in read_records(os.path.join(folder, name)):
            if record.get("type") == "assistant":
                requests.add(record)
        model = meta.get("model") or (requests.models.most_common(1)[0][0] if requests.models else None)
        agents.append({"type": meta.get("agentType"), "model": model, **requests.summary()})
    return agents


def session_files(root):
    for folder in records_folders(root):
        for name in os.listdir(folder):
            if name.endswith(".jsonl"):
                yield name[:-len(".jsonl")], os.path.join(folder, name)


def last_branch(session_path):
    """The branch of the session's last record, read from the end of the file so a large session isn't parsed."""
    with open(session_path, "rb") as f:
        f.seek(0, os.SEEK_END)
        f.seek(max(0, f.tell() - 256 * 1024))
        tail = f.read().decode("utf-8", errors="replace")
    branches = re.findall(r'"gitBranch":\s*"([^"]*)"', tail)
    return branches[-1] if branches else None


def records_size(session_path):
    """The session file plus its agents' files: a change in any of them means the session grew."""
    size = os.path.getsize(session_path)
    folder = os.path.join(session_path[:-len(".jsonl")], "subagents")
    if os.path.isdir(folder):
        size += sum(os.path.getsize(os.path.join(folder, name)) for name in os.listdir(folder))
    return size


# --- The log ------------------------------------------------------------------------------------------------

def log_path_for(root, session_id):
    folder = os.path.join(root, LOG_DIR)
    if os.path.isdir(folder):
        for name in os.listdir(folder):
            if name.endswith(f"-{session_id[:8]}.json"):
                return os.path.join(folder, name)
    return None


def read_entry(path):
    """A file that doesn't parse, half-written or left with merge markers, reads as empty and gets rewritten."""
    if not path:
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except ValueError:
        return {}


def write_entry(root, entry):
    path = log_path_for(root, entry["session"])
    if not path:
        started = entry.get("start")
        day = local_date(started) if started else datetime.now().strftime("%Y-%m-%d")
        path = os.path.join(root, LOG_DIR, f"{day}-{entry['session'][:8]}.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    # Written beside it and swapped in, so a killed hook never leaves half a file.
    temporary = path + ".tmp"
    with open(temporary, "w", encoding="utf-8", newline="\n") as f:
        json.dump(entry, f, indent=1)
        f.write("\n")
    os.replace(temporary, path)


def parse_time(timestamp):
    return datetime.fromisoformat(timestamp.replace("Z", "+00:00"))


def local_date(timestamp):
    return parse_time(timestamp).astimezone().strftime("%Y-%m-%d")


def total_tokens(entry):
    return sum(entry.get("tokens", {}).values())


def compactions_of(entry):
    return len(entry.get("compactions", []))


def finished_sessions(root):
    """Every logged session that has ended, oldest first. A session still running has only its start noted."""
    folder = os.path.join(root, LOG_DIR)
    if not os.path.isdir(folder):
        return []
    entries = [read_entry(os.path.join(folder, name)) for name in os.listdir(folder) if name.endswith(".json")]
    finished = [entry for entry in entries if entry.get("end") and "requests" in entry]
    return sorted(finished, key=lambda entry: entry["end"])


# Noted when the session starts, so later runs keep them rather than read the files as they are by then.
START_FIELDS = ("framework", "feature", "phase")


def log_session(root, session_id, session_path, size):
    existing = read_entry(log_path_for(root, session_id))
    entry = {"session": session_id}
    entry.update({key: existing[key] for key in START_FIELDS if key in existing})
    entry.update(parse_session(session_path))
    entry["recordsBytes"] = size
    write_entry(root, entry)


def note_start(root, session_id, branch):
    if read_entry(log_path_for(root, session_id)):
        return  # a resume or a compaction, not a new session
    feature, phase = feature_and_phase(root, branch)
    entry = {"session": session_id, "framework": framework_version(root), "branch": branch}
    if feature:
        entry["feature"] = feature
        entry["phase"] = phase
    write_entry(root, entry)


def log_new_sessions(root, branch, every_branch, refresh=False):
    for session_id, session_path in session_files(root):
        size = records_size(session_path)
        existing = read_entry(log_path_for(root, session_id))
        if existing.get("recordsBytes") == size and not refresh:
            continue
        # Each branch logs its own sessions, so two branches never write the same file.
        if not every_branch and last_branch(session_path) not in (None, branch):
            continue
        log_session(root, session_id, session_path, size)


def report_last(root, current_session):
    finished = [entry for entry in finished_sessions(root) if entry.get("session") != current_session]
    if not finished:
        return
    last = finished[-1]
    tokens = total_tokens(last)
    compactions = compactions_of(last)
    print(f"Last session ({local_date(last['end'])}, {last.get('branch')}): {last['requests']} requests, "
          f"context peaked at {last['peakContext'] // 1000}k, {compactions} compactions, "
          f"{tokens / 1e6:.1f}M tokens.")
    if last["requests"] > REQUEST_LIMIT or compactions > COMPACTION_LIMIT:
        print(f"Warning: that is over the limit of {REQUEST_LIMIT} requests or {COMPACTION_LIMIT} compactions. "
              "Keep to one phase per session, and start a new one at each stopping point.")


def read_hook_input():
    """Claude Code writes the hook's input at once. Run by hand, stdin can stay open with nothing coming, so
    the wait is capped rather than blocking."""
    if sys.stdin is None or sys.stdin.isatty():
        return {}
    chunks = []

    def read_all():
        # os.read takes no lock, so a reader still waiting can't hold up the exit.
        while chunk := os.read(sys.stdin.fileno(), 65536):
            chunks.append(chunk)
        chunks.append(None)

    reader = threading.Thread(target=read_all, daemon=True)
    reader.start()
    reader.join(timeout=2)
    if not chunks or chunks[-1] is not None:
        return {}
    try:
        return json.loads(b"".join(chunks[:-1]).decode("utf-8") or "{}")
    except ValueError:
        return {}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--hook", choices=["start", "end"])
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--report-last", action="store_true")
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--framework-version", action="store_true")
    args = parser.parse_args()

    root = find_repo_root()
    if args.framework_version:
        print(framework_version(root))
        return
    branch = git(root, "branch", "--show-current")
    hook = read_hook_input() if args.hook else {}
    session_id = hook.get("session_id")

    if args.hook == "end":
        transcript = hook.get("transcript_path")
        if session_id and transcript and os.path.isfile(transcript) and last_branch(transcript) in (None, branch):
            log_session(root, session_id, transcript, records_size(transcript))
        return

    if args.hook == "start" and session_id:
        note_start(root, session_id, branch)
    log_new_sessions(root, branch, args.all, args.refresh)
    if args.hook == "start" or args.report_last:
        report_last(root, session_id)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:  # a hook must never stop a session from starting
        print(f"Usage log: {type(error).__name__}: {error}", file=sys.stderr)
    # A stdin reader still waiting would stop a normal exit on Windows.
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0)
