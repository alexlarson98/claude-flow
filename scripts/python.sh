#!/usr/bin/env bash
# Runs a script with whichever Python the machine has: `python` on Windows, often only `python3` elsewhere.
# Hooks run through here too, so a missing Python must still exit 0.
if ! python=$(command -v python || command -v python3); then
    echo "Python 3 is needed on the PATH for this." >&2
    exit 0
fi
exec "$python" "$@"
