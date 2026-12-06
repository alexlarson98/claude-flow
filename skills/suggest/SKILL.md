---
name: suggest
description: Note a change wanted in the flow plugin itself, or send the noted ones to the plugin's GitHub repo as issues. Use when the owner says something about the plugin should change, asks to add a plugin suggestion, or the session status says suggestions are waiting.
---

# Suggest a change to the plugin

The notepad is `.claude/flow/suggestions.md` in this repo, a list of `- [ ] …` lines the owner writes by hand or
asks Claude to add to. The plugin can't be changed from here: its installed copy is replaced on every update.
So suggestions travel as issues on the plugin's repo, and the plugin is changed there, by pull request.

## Add one

1. If the file is missing, copy `${CLAUDE_PLUGIN_ROOT}/templates/suggestions.md` there.
2. Add the owner's suggestion as `- [ ] **<Short title>.** <One plain sentence>`. The title, under 70
   characters, becomes the issue's title; the sentence says what should change and why, as the owner said it.
   Name the skill, agent, hook or file it is about when that is clear. Nothing private from this repo: no
   secrets, no customer data, nothing a reader of the plugin's repo shouldn't see.

## Send them

1. Read the repo URL from `repository` in `${CLAUDE_PLUGIN_ROOT}/.claude-plugin/plugin.json`.
2. Find gh: `bash "${CLAUDE_PLUGIN_ROOT}/scripts/find-gh.sh"` prints its path, from the PATH or its usual
   install folders, and use that path for every gh command below. If it prints nothing, gh isn't installed: say
   so and stop; the notes stay where they are. Then check `<gh> auth status`, and stop the same way if it is
   logged out.
3. A line written before titles has none: give it one, under 70 characters, from its sentence.
4. Show the owner the titles of the unticked lines and the repo they will go to, and wait for one yes for all.
5. For each, `<gh> issue create --repo <owner/name> --title "<its title>" --body "<its sentence, plus: From
   <this repo's folder name>, plugin version <version from plugin.json>.>"`. No line crediting Claude.
6. Tick each line sent and add the issue's link after it: `- [x] … (#12)`. Leave a line unticked if its issue
   failed, and say why.

## In the plugin's own repo

When working on the plugin itself, start from its open issues: `<gh> issue list`. Each change still goes through
a branch and a pull request, and closes its issue.
