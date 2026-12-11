---
description: Use for seeing the child git worktrees of this repo — each one's branch, pull request state, clean or dirty, and whether it can be deleted (and why not). Equivalent to /worktree-list.
argument-hint: ''
hints:
- list worktrees
- show worktrees
- which worktrees can I delete
instructions:
- .fireball_ai_toolkit/instructions/worktrees.md
---

!`uv run --no-sync python -m modules.fireball_ai_toolkit.worktree.list --json`

Present the JSON as one table, one row per child — don't recompute anything:

| Name | Branch | PR | Tree | Delete |
|---|---|---|---|---|

- **Name** — the last folder of `path`; mark the `current` one.
- **PR** — `#<number> <State>` (Open / Merged / Closed) or `No PR`.
- **Tree** — `Clean` or `<n> Changes`.
- **Delete** — `✔ Eligible` or `Keep` with the first of `reasons`.

No children: say so in one line. Eligible rows: offer `/worktree-cleanup` (all of them) or `/worktree-delete` (one).
