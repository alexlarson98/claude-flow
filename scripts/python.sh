#!/usr/bin/env bash
# Runs a script with whichever Python the machine has: `python` on Windows, often only `python3` elsewhere.
python=$(command -v python || command -v python3) || exit 0
exec "$python" "$@"
