"""Prints how big the repo's last session got, so a session that ran too long shows when the next one starts.

    python last_session.py   reads the SessionStart hook's input on stdin; with none, prints nothing

Reads Claude Code's own records of the sessions in the new session's folder. Writes nothing.
"""

import json
import os
import sys
import threading
from datetime import datetime

# Past either limit, the status warns that the session ran too long. One phase should fit well within both.
REQUEST_LIMIT = 450
COMPACTION_LIMIT = 0


def read_records(path):
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                yield json.loads(line)
            except ValueError:
                continue  # a line still being written


def session_size(path):
    """Requests, peak context and compactions. One reply can span several records with the same requestId."""
    requests = set()
    peak_context = 0
    compactions = 0
    branch = None
    end = None
    for record in read_records(path):
        branch = record.get("gitBranch") or branch
        end = max(end or "", record.get("timestamp") or "") or None
        if record.get("type") == "system" and record.get("subtype") == "compact_boundary":
            compactions += 1
        if record.get("type") != "assistant":
            continue
        usage = (record.get("message") or {}).get("usage")
        request_id = record.get("requestId") or record.get("uuid")
        if not usage or request_id in requests:
            continue
        requests.add(request_id)
        context = (usage.get("input_tokens", 0) + usage.get("cache_creation_input_tokens", 0)
                   + usage.get("cache_read_input_tokens", 0))
        peak_context = max(peak_context, context)
    return {"requests": len(requests), "peakContext": peak_context, "compactions": compactions,
            "branch": branch, "end": end}


def last_session(transcript):
    """The newest other session in the same folder, or None."""
    folder = os.path.dirname(transcript)
    current = os.path.basename(transcript)
    others = [os.path.join(folder, name) for name in os.listdir(folder)
              if name.endswith(".jsonl") and name != current]
    return max(others, key=os.path.getmtime) if others else None


def local_date(timestamp):
    return datetime.fromisoformat(timestamp.replace("Z", "+00:00")).astimezone().strftime("%Y-%m-%d")


def report(size):
    when = local_date(size["end"]) if size["end"] else "date unknown"
    lines = [f"Last session ({when}, {size['branch']}): {size['requests']} requests, "
             f"context peaked at {size['peakContext'] // 1000}k, {size['compactions']} compactions."]
    if size["requests"] > REQUEST_LIMIT or size["compactions"] > COMPACTION_LIMIT:
        lines.append(f"Warning: that is over the limit of {REQUEST_LIMIT} requests or {COMPACTION_LIMIT} "
                     "compactions. Keep to one phase per session, and start a new one at each stopping point.")
    return "\n".join(lines)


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
    transcript = read_hook_input().get("transcript_path")
    if not transcript or not os.path.isdir(os.path.dirname(transcript)):
        return
    last = last_session(transcript)
    if last:
        print(report(session_size(last)))


if __name__ == "__main__":
    try:
        main()
    except Exception as error:  # a hook must never stop a session from starting
        print(f"Last session: {type(error).__name__}: {error}", file=sys.stderr)
    # A stdin reader still waiting would stop a normal exit on Windows.
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0)
