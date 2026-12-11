---
description: "Use when working with parent/child git worktrees (/worktree-create, -list, -delete, -cleanup) — where children live, what makes one safe to delete, and the rules the skills must keep."
---
# Worktree Instructions
One repo checkout is the **parent** (e.g. `my_app/`). Each piece of work gets a **child**
worktree: its own folder and its own `feature/<name>` branch, so several pieces of work (and several AI
chats) run side by side without touching each other's files.

```
my_app/                     ← parent, stays on its default branch
my_app_worktrees/
  login-page/               ← child, feature/login-page
  dark-mode/                ← child, feature/dark-mode
```

## Commands — the only place the logic lives
| Command | Does |
|---|---|
| `invoke worktree.create --name <n> [--stash]` | Sync the parent's base branch, make `feature/<n>` in `<repo>_worktrees/<n>`, validate its workspace |
| `invoke worktree.list` | Each child: branch, PR state, clean or not, eligible to delete or why not |
| `invoke worktree.delete --path <p> [--yes]` | Recheck, then remove one eligible child + its local branch |
| `invoke worktree.sync_development` | Fast-forward the parent's base branch, never discarding local work |

Skills call these (with `--json`) and never re-implement a check or run git to change anything themselves.

## Create
- A merge, rebase, cherry-pick, revert or bisect in progress in the parent: refused.
- A name that's taken (local branch, `origin` branch, folder, registered worktree): refused.
- Parent changes (tracked or untracked): nothing is made until the person agrees to stash (exit 3,
  `needs_stash`). The stash includes untracked files, is **kept** and its ref reported; it is never popped.
- The base is the repo's default branch (`origin/HEAD`: development, or main in a main-only repo); `--base` overrides.
- Sync before branching: local base commits are saved to `backup/<base>-<UTC time>` first;
  only fast-forwards are made; diverged history or an ignored file the update would overwrite stops it.
- After it's made: open the workspace with `code -n`, and **start a new chat in the child's window**: a chat
  keeps the folder it started in, so only a chat opened there sees the child's files, rules and branch.

## Delete — eligible only when all hold
- The folder exists and isn't the worktree the command runs in.
- It's on a branch, not detached, and not a protected branch (development, develop, main, master).
- Not locked, nothing in progress, no changes (tracked or untracked).
- A **merged** PR exists for the branch and the child's local HEAD **is** that PR's head commit.

Only the child folder and its **local** branch are removed (`git worktree remove`, never `--force`). Remote
branches are never touched. The path must match a registered child exactly.

Close the child's VS Code window before deleting it. Nothing can close one VS Code window safely from
outside, so the skill asks the person to close it and confirm; it never kills VS Code.
