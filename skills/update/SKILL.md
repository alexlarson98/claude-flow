---
name: update
description: Update the flow plugin to its newest version, and say what changed. Use when the owner asks to update, upgrade or refresh flow, or to get its latest version.
---

# Update the plugin

Claude Code's own commands do the update; this runs them and reports in plain words. They run in the shell, so
`claude` has to be on the PATH. If it isn't, give the owner the three steps at the end to run themselves.

1. **Find the install.** Run `claude plugin list --json` and take the entries whose `id` is `flow@claude-flow`.
   Use the one whose `projectPath` is this repo (compare without case on Windows), else the one with
   `scope: "user"`. Note its `version` and `scope`. If there is none, flow isn't installed through the
   marketplace: say so, point to the README's **Install**, and stop.
2. **Refresh the marketplace:** `claude plugin marketplace update claude-flow`.
3. **Update:** `claude plugin update flow@claude-flow --scope <its scope>`.
4. **Compare.** Run `claude plugin list --json` again and read the same entry's `version` and `installPath`.
   - **The same version:** say flow is already on the newest version, and stop.
   - **A newer one:** read `CHANGELOG.md` in the new `installPath`, and tell the owner what each version after
     the old one changed, in a few lines, in their words ([writing.md](../feature/writing.md)).
5. **Load it.** Say the new version takes effect after `/reload-plugins`, or in the next session.

If a step fails, say which, with its message, and stop: the old version stays installed and keeps working.

The steps to run by hand:

```
claude plugin marketplace update claude-flow
claude plugin update flow@claude-flow --scope <project or user>
/reload-plugins
```
