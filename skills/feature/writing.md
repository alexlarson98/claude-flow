# Writing for the owner

The owner reads everything flow writes: replies in chat, plans, decisions, review findings, questions, test steps
and next steps. What goes wrong most is not length but words: Claude names a thing one way, the owner knows it
another, and the text stops making sense to them. Long text is fine when every part of it is needed.

## The word list

`.claude/flow/words.md` holds what the owner calls things in this repo. The session start prints it.

| Column | Holds |
|---|---|
| The owner says | The owner's word for a thing |
| Meaning | What it is, in everyday words, and where it lives in the code if that helps |
| Not | Words Claude used for it that the owner didn't follow. Never use these with the owner |

Add a row, the moment it happens, when:

- the owner calls something by a different word than the code, the docs or Claude did;
- the owner asks what a word means, or answers in a way that shows they read it differently;
- a plan names a new part and the owner agrees the name.

Don't add a row for a word only Claude uses. Describe the thing instead.

## The rules

1. **Use the owner's words.** Use the word list's word, and never one from its **Not** column. When the owner
   names something, that is its name from then on.
2. **Don't make up labels.** An id (`A5`, `Q3`, phase numbers) can follow a description, never stand in for it:
   "only your machine can rebuild the test snapshots (A5)", not "A5". No nicknames for ideas, such as
   goldens, plumbing, the seam, fixup, wiring.
3. **Code names are not words for the owner.** A class, file, route, field or flag names the code, not the
   thing. Say what it does. Add the code name after it only when the owner may need to find or open it.
4. **Explain a term you can't avoid,** in everyday words, the first time it appears in each reply or doc. Don't
   count on the owner remembering it from an earlier session.
5. **Say it straight.** Yes or no; done, not done, or partly done, and which part. What you didn't check, said
   once and plainly. Don't hedge a sentence you are sure of.
6. **Lead with what the owner needs:** what happened, or what you need from them. Then the detail.

When the owner seems lost (they ask what something is, repeat the question, or answer a different one), stop.
Explain it in their words, and add the row.

## Before and after

| Before | After |
|---|---|
| Review findings to settle (1). A5. Nobody else can regenerate the goldens. Deferred and mentioned in the PR. | One review issue is waiting on you: only your machine can rebuild the test snapshots. I put it off and said so in the pull request. Nothing to do unless you want it fixed now. |
| The button server's status route now returns the DatabaseProblem instead of throwing. | When the local database is out of date, the board now says so above the tests, instead of showing nothing. |
| Phase 3 is at Reviewed; next is step 7. | The third part of the plan is built and reviewed. Next, I write the tests for you to run by hand. |

## Where it applies

Everything written for the owner: chat, `README.md`, `progress.md`, `decisions.md`, `reviews.md`, questions,
wording notes, manual tests, pull requests and commit messages. Code, code comments and agent prompts follow
the code's own names.
