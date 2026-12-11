# modules/worktree
Parent/child **git worktrees**: one checkout stays the parent; each piece of work gets a child folder
`<repo>_worktrees/<name>` beside it on its own `feature/<name>` branch. Reachable as
`/worktree-create`, `/worktree-list`, `/worktree-delete`, `/worktree-cleanup` and `invoke worktree.*`.
Rules: `.fireball_ai_toolkit/instructions/worktrees.md`.

| file | what |
|---|---|
| `route.py` | `/worktree-<verb> ...` dispatch (`create <name words>` → `--name`) |
| `create.py` | `worktree.create` — sync the parent, make the branch + child, validate its workspace |
| `list.py` | `worktree.list` — each child's branch, PR state, cleanliness, eligibility |
| `delete.py` | `worktree.delete` — recheck, remove one eligible child + its local branch |
| `sync_development.py` | `worktree.sync-development` — fast-forward the parent, back up local commits |
| `common.py` | all the git + safety logic: in-progress guard, collisions, stash, backup, ignored-file guard, eligibility |

Every command takes `--json` for the skills. `create` exits 3 with `needs_stash` when the parent is dirty
and `--stash` wasn't given; any refusal exits 1 and changes nothing.
