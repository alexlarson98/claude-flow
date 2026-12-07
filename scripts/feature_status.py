"""What a feature still has open: unticked review findings, which block a commit, and manual tests not complete
and questions and wording not settled, which block only the final review.
The session-start status and the board both read it from here, so the rule has one home.

    python feature_status.py docs/features/<name>   print the feature's Open line, run from the repo root

With wording review or manual tests off in the project's settings, they are never open.
"""

import os
import re
import sys

from feature_files import read_json
from settings import manual_tests_on, wording_on


def unticked_reviews(folder):
    path = os.path.join(folder, "reviews.md")
    if not os.path.exists(path):
        return 0
    with open(path, encoding="utf-8") as f:
        return len(re.findall(r"^\s*- \[ \]", f.read(), re.M))


def incomplete_tests(plan):
    return [test["id"] for group in plan.get("groups", []) for test in group.get("tests", [])
            if not test.get("completedOn")]


def choice_of(entry):
    return (entry.get("answer") or {}).get("choice")


def unanswered_wording(entries):
    return [entry["id"] for entry in entries if not choice_of(entry)]


def unapplied_wording(entries):
    return [entry["id"] for entry in entries if choice_of(entry) and not entry.get("appliedOn")]


def unanswered_questions(questions):
    return [question["id"] for question in questions if not choice_of(question)]


def unrecorded_questions(questions):
    return [question["id"] for question in questions if choice_of(question) and not question.get("recordedOn")]


def open_work(folder, wording=True, tests=True):
    """Each kind of open item by id, and the JSON files that could not be read. `wording` or `tests` False leaves
    wording or manual tests out, as when the project turns them off."""
    work = {"reviews": unticked_reviews(folder), "tests": [], "questions": [], "unrecorded": [], "unanswered": [],
            "unapplied": [], "invalid": []}

    tests_file = os.path.join(folder, "manual-tests.json")
    if tests and os.path.exists(tests_file):
        plan = read_json(tests_file)
        if plan is None:
            work["invalid"].append("manual-tests.json")
        else:
            work["tests"] = incomplete_tests(plan)

    questions = os.path.join(folder, "questions.json")
    if os.path.exists(questions):
        content = read_json(questions)
        if content is None:
            work["invalid"].append("questions.json")
        else:
            work["questions"] = unanswered_questions(content.get("questions", []))
            work["unrecorded"] = unrecorded_questions(content.get("questions", []))

    wording_file = os.path.join(folder, "wording-review.json")
    if wording and os.path.exists(wording_file):
        review = read_json(wording_file)
        if review is None:
            work["invalid"].append("wording-review.json")
        else:
            entries = review.get("entries", [])
            work["unanswered"] = unanswered_wording(entries)
            work["unapplied"] = unapplied_wording(entries)
    return work


def open_counts(folder, wording=True, tests=True):
    work = open_work(folder, wording, tests)
    return {
        "reviews": work["reviews"],
        "tests": len(work["tests"]),
        "wording": len(work["unanswered"]) + len(work["unapplied"]),
        "questions": len(work["questions"]),
        "waiting": len(work["questions"]) + len(work["unanswered"]),
    }


def open_line(folder, wording=True, tests=True):
    """What blocks a commit, then what blocks only the final review. Nothing here blocks building."""
    work = open_work(folder, wording, tests)
    before_commit = []
    if work["reviews"]:
        before_commit.append(f"{work['reviews']} review findings unticked")

    items = []
    if "manual-tests.json" in work["invalid"]:
        items.append("manual-tests.json is not valid JSON")
    if work["tests"]:
        items.append(f"manual tests not complete: {', '.join(work['tests'])}")
    if "questions.json" in work["invalid"]:
        items.append("questions.json is not valid JSON")
    if work["questions"]:
        items.append(f"questions waiting on the owner: {', '.join(work['questions'])}")
    if work["unrecorded"]:
        items.append(f"questions answered, not recorded: {', '.join(work['unrecorded'])}")
    if "wording-review.json" in work["invalid"]:
        items.append("wording-review.json is not valid JSON")
    if work["unanswered"]:
        items.append(f"wording waiting on the owner: {', '.join(work['unanswered'])}")
    if work["unapplied"]:
        items.append(f"wording answered, not applied yet: {', '.join(work['unapplied'])}")

    if not before_commit and not items:
        kinds = ["reviews"] + (["manual tests"] if tests else []) + ["questions"] + (["wording"] if wording else [])
        return "Open: nothing (" + ", ".join(kinds) + ")."
    lines = []
    if before_commit:
        lines.append("Open before a commit: " + "; ".join(before_commit))
    if items:
        lines.append("Open before the final review: " + "; ".join(items))
    return "\n".join(lines)


if __name__ == "__main__":
    print(open_line(sys.argv[1], wording_on("."), manual_tests_on(".")))
