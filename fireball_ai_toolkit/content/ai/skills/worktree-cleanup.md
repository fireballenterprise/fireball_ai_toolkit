---
description: Use after pull requests merge to tidy up child git worktrees — syncs the parent's base branch, then removes every clean child whose local HEAD is a merged PR's head, or is on the default branch in a repo without PRs (after confirming the paths and closing their windows). Equivalent to /worktree-cleanup.
argument-hint: ''
hints:
- clean up worktrees
- remove merged worktrees
- prune worktrees
instructions:
- .fireball_ai_toolkit/instructions/worktrees.md
---

!`uv run --no-sync python -m modules.fireball_ai_toolkit.worktree.sync_development --json`

1. **Sync** — the command above fast-forwarded the parent's base branch. `refused`: show the `error` and
   stop. Otherwise show its `notes` (a backup branch, if one was made) in one line.
2. **List** — run `uv run --no-sync python -m modules.fireball_ai_toolkit.worktree.list --json`. Keep only
   `eligible: true` children. None: say so (and show why the others stay, one line each) and stop.
3. **Confirm** — a multi-select choice prompt, one option per eligible path (all to be removed;
   untick to keep). Only the ticked exact paths go on.
4. **Close windows** — ask the person to close the VS Code window of each picked path, then confirm
   (**Closed** / **Stop**). Never kill VS Code. Skip any path this chat runs in.
5. **Delete** — for each picked path, one at a time:
   `uv run --no-sync python -m modules.fireball_ai_toolkit.worktree.delete --path "<path>" --yes --json`.
   Each one rechecks; a `refused` one is reported and skipped, not forced.
6. **Report** — a table: Path, Branch, Result. Remote branches are never touched.
