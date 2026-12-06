#!/usr/bin/env bash
# Prints where the branch's feature stands, settings changed from their defaults, then how big the last session got.
# Claude Code runs it when a session starts.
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
        "$python" "$scripts/feature_status.py" "$feature_dir"
    fi
else
    echo "Branch: $branch"
    echo "No feature folder matches this branch. Features: $(ls docs/features | tr '\n' ' ')"
fi

if [ -f .claude/flow/project.md ] && [ -n "$python" ]; then
    "$python" "$scripts/settings.py" .
fi

waiting=$(grep -c '^- \[ \]' .claude/flow/suggestions.md 2> /dev/null)
if [ "${waiting:-0}" -gt 0 ]; then
    echo "Plugin suggestions waiting in .claude/flow/suggestions.md: $waiting. Suggest /flow:suggest to send them."
fi

words=$(grep '^|' .claude/flow/words.md 2> /dev/null | grep -v -e '^| The owner says' -e '^|---' | tr -d '\r')
if [ -n "$words" ]; then
    echo "The owner's words, from .claude/flow/words.md. Use them with the owner, and never a word from Not:"
    echo "| The owner says | Meaning | Not |"
    echo "$words"
fi

# Last, so a slow read never costs the status above. Reads the hook's input on stdin.
if [ -n "$python" ]; then
    "$python" "$scripts/last_session.py"
fi
