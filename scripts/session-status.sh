#!/usr/bin/env bash
# Prints where the branch's feature stands, then logs sessions. Claude Code runs it when a session starts.
# A repo without docs/features gets no status.

scripts=$(cd "$(dirname "$0")" && pwd)
root=${CLAUDE_PROJECT_DIR:-$(git rev-parse --show-toplevel 2> /dev/null)}
cd "${root:-.}" || exit 0
python=$(command -v python || command -v python3)

if [ ! -f .claude/flow/project.md ]; then
    echo "This repo isn't set up for the flow plugin yet. Suggest /flow:init to the user."
fi

branch=$(git branch --show-current 2> /dev/null)
progress="docs/features/${branch#*/}/progress.md"

if [ ! -d docs/features ]; then
    :
elif [ -f "$progress" ]; then
    echo "Branch: $branch"
    echo "Feature status, from $progress:"
    sed -n '/^\*\*Current phase/,/^## /p' "$progress" | grep -v '^## '
    feature_dir=$(dirname "$progress")
    if [ -n "$python" ]; then
        "$python" - "$feature_dir" <<'PYTHON'
import json, os, re, sys

folder = sys.argv[1]
open_items = []


def read_json(name):
    try:
        return json.load(open(os.path.join(folder, name), encoding="utf-8"))
    except ValueError:
        open_items.append(f"{name} is not valid JSON")
        return {}


reviews = os.path.join(folder, "reviews.md")
if os.path.exists(reviews):
    unticked = len(re.findall(r"^\s*- \[ \]", open(reviews, encoding="utf-8").read(), re.M))
    if unticked:
        open_items.append(f"{unticked} review findings unticked")

tests = os.path.join(folder, "manual-tests.json")
if os.path.exists(tests):
    groups = read_json("manual-tests.json").get("groups", [])
    incomplete = [t["id"] for g in groups for t in g.get("tests", []) if not t.get("completedOn")]
    if incomplete:
        open_items.append(f"manual tests not complete: {', '.join(incomplete)}")

wording = os.path.join(folder, "wording-review.json")
if os.path.exists(wording):
    entries = read_json("wording-review.json").get("entries", [])
    unanswered = [e["id"] for e in entries if not (e.get("answer") or {}).get("choice")]
    unapplied = [e["id"] for e in entries if (e.get("answer") or {}).get("choice") and not e.get("appliedOn")]
    if unanswered:
        open_items.append(f"wording waiting on the owner: {', '.join(unanswered)}")
    if unapplied:
        open_items.append(f"wording answered, not applied yet: {', '.join(unapplied)}")

print("Open: " + ("; ".join(open_items) if open_items else "nothing (reviews, manual tests, wording)."))
PYTHON
    fi
else
    echo "Branch: $branch"
    echo "No feature folder matches this branch. Features: $(ls docs/features | tr '\n' ' ')"
fi

# Last, so a slow log never costs the status above. Reads the hook's input on stdin.
if [ -n "$python" ]; then
    "$python" "$scripts/log_sessions.py" --hook start
fi
