---
description: Use for starting new work in its own child git worktree — syncs the parent's base branch, creates feature/<name> in <repo>_worktrees/<name> beside the repo, and opens it in a new VS Code window. Equivalent to /worktree-create.
argument-hint: '<name>'
hints:
- new worktree
- create a worktree
- start work in a worktree
- worktree for this
instructions:
- .fireball_ai_toolkit/instructions/worktrees.md
---

!`uv run --no-sync python -m modules.fireball_ai_toolkit.worktree.route "create $ARGUMENTS --json"`

Read the JSON the command printed and act on its `status`. Never run git yourself to make, stash or sync
anything; the command does it all and has the safety checks.

1. **`needs_name`** — ask for a short name (a choice prompt; offer one or two names drawn from the
   conversation). Then run `uv run --no-sync python -m modules.fireball_ai_toolkit.worktree.create --name "<name>" --json`.
2. **`needs_stash`** — the parent has uncommitted changes (`changes` lists them). Nothing was made. Ask
   with a choice prompt: **Stash and Continue** (the stash is kept and reported, never popped) or **Stop**.
   Only on Stash, rerun the same command with `--stash`. Never stash without that answer.
3. **`refused`** — show the `error` in one line and stop (name taken, a merge/rebase in progress, diverged
   base branch, an ignored file in the way…). Don't work around it.
4. **`created`** — then:
   - Open the window: `code -n "<workspace>"` (the `workspace` field: a `.code-workspace` file or the folder).
   - Report in a small table: Branch, Path, Workspace, plus the stash ref and any backup branch from `sync.notes`.
   - Tell the person: **start a new chat in the new window.** A chat keeps the folder it started in, so this
     chat still works on the parent; a chat started in the child's window reads the child's files, rules and git branch.
