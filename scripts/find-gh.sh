#!/usr/bin/env bash
# Prints the path of the GitHub CLI, from the PATH or its usual install folders, so a gh that is installed but
# not on the shell's PATH is still found. Prints nothing and exits 1 when there is none.

if command -v gh > /dev/null 2>&1; then
    command -v gh
    exit 0
fi

for candidate in \
    "${PROGRAMFILES:-C:/Program Files}/GitHub CLI/gh.exe" \
    "C:/Program Files/GitHub CLI/gh.exe" \
    "C:/Program Files (x86)/GitHub CLI/gh.exe" \
    "${LOCALAPPDATA:+$LOCALAPPDATA/Programs/GitHub CLI/gh.exe}" \
    "${USERPROFILE:+$USERPROFILE/scoop/shims/gh.exe}" \
    "${HOME:+$HOME/scoop/shims/gh.exe}" \
    "/opt/homebrew/bin/gh" \
    "/usr/local/bin/gh" \
    "/usr/bin/gh" \
    "/snap/bin/gh" \
    "/home/linuxbrew/.linuxbrew/bin/gh" \
    "${HOME:+$HOME/.local/bin/gh}"; do
    if [ -n "$candidate" ] && [ -f "$candidate" ]; then
        echo "$candidate"
        exit 0
    fi
done
exit 1
