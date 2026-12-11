---
description: Use for removing ONE finished child git worktree and its local branch — rechecks it is clean and merged, closes its VS Code window first, never touches the remote branch. Equivalent to /worktree-delete.
argument-hint: '<path or name>'
hints:
- delete worktree
- remove worktree
instructions:
- .fireball_ai_toolkit/instructions/worktrees.md
---

!`uv run --no-sync python -m modules.fireball_ai_toolkit.worktree.list --json`

1. **Pick exactly one child** from the list above: the one whose path or folder name matches the argument
   exactly. No match, or more than one: ask with a choice prompt listing the children's paths. Never guess.
2. **Not eligible** (`eligible: false`): show its `reasons` and stop. Never force it.
3. **Confirm the exact path** with a choice prompt: "Delete `<path>` and local branch `<branch>`? The remote
   branch stays." — options **Delete** / **Keep**.
4. **Close its editor window first.** A VS Code window still open on a deleted folder keeps writing to it.
   There is no safe command to close one VS Code window from outside it, so ask the person: "Close the
   VS Code window for `<path>`, then confirm" — options **Closed** / **Stop**. Never kill VS Code.
   If *this* chat runs inside that window, stop: the command refuses the current worktree anyway; delete
   it from the parent's window.
5. Run `uv run --no-sync python -m modules.fireball_ai_toolkit.worktree.delete --path "<path>" --yes --json`.
   It rechecks everything; report `deleted` in one line, or show `error` from `refused`.
