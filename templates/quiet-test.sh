#!/usr/bin/env bash
# Runs the tests and prints only the failures and the totals. The full output is kept in a log file.
#   bash scripts/test          every suite
#   bash scripts/test <suite>  one suite

cd "$(dirname "$0")/.." || exit 1

# Named after the repo's folder, so two worktrees running at once keep their own.
log_file() {
    local path="${TMPDIR:-${TEMP:-/tmp}}/$(basename "$PWD")-$1.log"
    if command -v cygpath > /dev/null; then
        cygpath -w "$path"
    else
        echo "$path"
    fi
}

suite=${1:-all}
failed=0

if [ "$suite" = all ] || [ "$suite" = <suite> ]; then
    log=$(log_file test-<suite>)
    if <test command> > "$log" 2>&1; then
        echo "<Suite> tests:"
    else
        echo "<Suite> tests: FAILED"
        failed=1
        # Each failure with a few lines of its message. Fit the pattern to the test runner's output.
        grep -E -A8 '<failure line pattern>' "$log" | grep -v '^--$' | head -60
    fi
    grep -E '<totals line pattern>' "$log" | sed 's/^/  /'
    echo "  Full output: $log"
fi

exit $failed
