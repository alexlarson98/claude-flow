"""Turns the usage log into a short report, so /ai-tune never reads the raw log.

    python summarise.py             the whole report
    python summarise.py --days 60   look further back for unused rows of CLAUDE.md's Where to look table
"""

import argparse
import os
import re
import statistics
import sys
from collections import defaultdict
from datetime import timedelta

from log_sessions import (COMPACTION_LIMIT, REQUEST_LIMIT, compactions_of, find_repo_root, finished_sessions,
                          local_date, parse_time, total_tokens)

TOP_FILES = 10
NO_VERSION = "(none)"


# --- The figures ------------------------------------------------------------------------------------------

def by_version(sessions):
    """Versions in the order they first ran. Sessions logged before the version was noted share one row."""
    groups = defaultdict(list)
    for entry in sessions:
        groups[entry.get("framework", NO_VERSION)].append(entry)

    rows = []
    for version, entries in groups.items():
        requests = [entry["requests"] for entry in entries]
        tokens = sum(total_tokens(entry) for entry in entries)
        rows.append({
            "version": version,
            "first": local_date(entries[0]["end"]),
            "sessions": len(entries),
            "medianRequests": statistics.median(requests),
            "maxRequests": max(requests),
            "peakContext": max(entry.get("peakContext", 0) for entry in entries),
            "tokensPerRequest": tokens // max(sum(requests), 1),
            "compactions": sum(compactions_of(entry) for entry in entries),
        })
    return rows


def long_sessions(sessions):
    return [entry for entry in sessions
            if entry["requests"] > REQUEST_LIMIT or compactions_of(entry) > COMPACTION_LIMIT]


def long_share(sessions):
    """The long sessions' share of all tokens, as a whole percent."""
    long_tokens = sum(total_tokens(entry) for entry in long_sessions(sessions))
    all_tokens = sum(total_tokens(entry) for entry in sessions)
    return 100 * long_tokens // max(all_tokens, 1)


def files_read(sessions):
    files = defaultdict(lambda: {"reads": 0, "chars": 0, "sessions": 0})
    for entry in sessions:
        for path, read in entry.get("filesRead", {}).items():
            files[path]["reads"] += read["reads"]
            files[path]["chars"] += read["chars"]
            files[path]["sessions"] += 1
    return sorted(files.items(), key=lambda item: -item[1]["chars"])


def images_read(sessions):
    with_images = [entry["imagesRead"] for entry in sessions if "imagesRead" in entry]
    return {
        "sessions": len(with_images),
        "count": sum(images["count"] for images in with_images),
        "chars": sum(images["chars"] for images in with_images),
    }


def where_to_look_rows(claude_md):
    """Each row of the table as (its first cell, the patterns of the docs it names)."""
    rows = []
    in_table = False
    for line in claude_md.splitlines():
        if line.startswith("## "):
            in_table = line.strip() == "## Where to look"
            continue
        if not in_table or not line.startswith("|"):
            continue
        cell = line.split("|")[1].strip()
        paths = re.findall(r"\]\(([^)]+)\)", cell) or re.findall(r"`([^`]+)`", cell)
        if not paths:
            continue  # the header and the line under it
        patterns = [re.escape(path).replace(re.escape("<name>"), "[^/]+") for path in paths]
        rows.append((cell, [re.compile(pattern + "$") for pattern in patterns]))
    return rows


def unused_rows(sessions, claude_md, days):
    """Counted back from the last session rather than today, so a quiet month doesn't mark every row unused."""
    if not sessions:
        return []
    since = parse_time(sessions[-1]["end"]) - timedelta(days=days)
    recent_reads = set()
    for entry in sessions:
        if parse_time(entry["end"]) >= since:
            recent_reads.update(entry.get("filesRead", {}))
    return [cell for cell, patterns in where_to_look_rows(claude_md)
            if not any(pattern.match(path) for pattern in patterns for path in recent_reads)]


# --- The report -------------------------------------------------------------------------------------------

def thousands(number):
    return f"{number // 1000}k"


def table(headers, rows):
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]
    return "\n".join(lines)


def version_part(sessions):
    headers = ["Version", "First", "Sessions", "Median requests", "Most requests", "Largest context",
               "Tokens per request", "Compactions"]
    rows = []
    for row in by_version(sessions):
        rows.append([row["version"], row["first"], row["sessions"], row["medianRequests"], row["maxRequests"],
                     thousands(row["peakContext"]), thousands(row["tokensPerRequest"]), row["compactions"]])
    return "## By framework version\n\n" + table(headers, rows)


def long_sessions_part(sessions):
    long = long_sessions(sessions)
    share = long_share(sessions)
    heading = f"## Long sessions (over {REQUEST_LIMIT} requests or any compaction): {share}% of all tokens"
    if not long:
        return heading + "\n\nNone."

    headers = ["Ended", "Branch", "Phase", "Requests", "Largest context", "Compactions", "Tokens"]
    rows = []
    for entry in long:
        ended = local_date(entry["end"])
        tokens = f"{total_tokens(entry) / 1e6:.1f}M"
        rows.append([ended, entry.get("branch"), entry.get("phase", ""), entry["requests"],
                     thousands(entry.get("peakContext", 0)), compactions_of(entry), tokens])
    return heading + "\n\n" + table(headers, rows)


def files_part(sessions):
    headers = ["File", "Sessions", "Reads", "Read again", "Characters"]
    rows = []
    for path, read in files_read(sessions)[:TOP_FILES]:
        read_again = read["reads"] - read["sessions"]
        rows.append([path, read["sessions"], read["reads"], read_again, thousands(read["chars"])])

    images = images_read(sessions)
    outside_repo = sum(entry.get("readsOutsideRepo", 0) for entry in sessions)
    return ("## Files read, largest first\n\n" + table(headers, rows) + "\n\n"
            f"Images read: {images['count']} in {images['sessions']} sessions.\n"
            f"Reads of files outside the repo: {outside_repo}.")


def unused_rows_part(sessions, claude_md, days):
    heading = f"## Where to look rows no session read in the {days} days before the last session"
    unused = unused_rows(sessions, claude_md, days)
    if not unused:
        return heading + "\n\nNone: every row was used."
    return heading + "\n\n" + "\n".join(f"- {cell}" for cell in unused)


def report(sessions, claude_md, days):
    if not sessions:
        return "No sessions logged yet."

    first = local_date(sessions[0]["end"])
    last = local_date(sessions[-1]["end"])
    parts = [
        f"# Usage report: {len(sessions)} sessions, {first} to {last}",
        version_part(sessions),
        long_sessions_part(sessions),
        files_part(sessions),
        unused_rows_part(sessions, claude_md, days),
    ]
    return "\n\n".join(parts)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=30)
    args = parser.parse_args()

    root = find_repo_root()
    claude_md_path = os.path.join(root, "CLAUDE.md")
    claude_md = ""
    if os.path.isfile(claude_md_path):
        with open(claude_md_path, encoding="utf-8") as f:
            claude_md = f.read()

    sys.stdout.reconfigure(encoding="utf-8")
    print(report(finished_sessions(root), claude_md, args.days))


if __name__ == "__main__":
    main()
