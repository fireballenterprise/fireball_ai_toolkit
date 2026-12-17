"""
``worktree create`` — sync the parent's base branch (its default, e.g. development or main), then make a feature branch in its own child worktree.

Steps, each one a hard stop when it fails (nothing half made is left behind):

1. Refuse while a merge/rebase/cherry-pick/revert/bisect is in progress in the parent.
2. Refuse a name that collides: an existing local or remote branch, a folder already at the child path, or a
   registered worktree there.
3. Parent changes (tracked or untracked): without ``--stash`` stop with exit code 3 and list them, so the caller asks
   the person first; with ``--stash`` stash them (``git stash push --include-untracked``) and keep the stash — it is
   reported, never popped.
4. Sync development (``common.sync_development``): back up local commits, fast-forward only, never overwrite ignored files.
5. ``git worktree add -b <branch> <path> <base>`` beside the parent (``<repo>_worktrees/<name>``).
6. Validate the child's workspace (its ``*.code-workspace``, else the folder) and report branch, path and workspace.

Usage:
    uv run --no-sync python -m modules.fireball_ai_toolkit.worktree.create --name "fleet list" [--stash] [--json]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from ..common import cli
from . import common

NEEDS_STASH = 3


def create(cwd: Path, name: str, base: str | None = None, stash: bool = False, path: str | None = None) -> dict:
    """Make the child; return ``{status, branch, path, workspace, stash, sync}`` (``status: needs_stash`` with
    ``changes`` when the parent is dirty and ``stash`` is False). Raises WorktreeError on any refusal."""
    parent = common.parent_root(cwd)
    pending = common.in_progress(parent)
    if pending:
        raise common.WorktreeError(f"The parent has a {', '.join(pending)} in progress; finish or abort it first.")
    branch = common.branch_for(name)
    child = Path(path).expanduser().resolve() if path else common.child_path_for(parent, branch)
    if child == parent or parent in child.parents:
        raise common.WorktreeError("A child worktree can't live inside the parent.")
    if common.branch_exists(parent, branch):
        raise common.WorktreeError(f"Branch '{branch}' already exists; pick another name.")
    if child.exists():
        raise common.WorktreeError(f"{child} already exists; pick another name.")
    if any(w.path == child for w in common.worktrees(parent)):
        raise common.WorktreeError(
            f"A worktree is already registered at {child} (git worktree prune clears a stale one)."
        )
    if common.has_remote(parent):
        common.git(parent, "fetch", "--quiet", common.REMOTE)
        if common.remote_branch_exists(parent, branch):
            raise common.WorktreeError(f"{common.REMOTE}/{branch} already exists; pick another name.")

    dirty = common.changes(parent)
    stash_ref = None
    if dirty and not stash:
        return {"status": "needs_stash", "branch": branch, "path": str(child), "changes": dirty}
    if dirty:
        stash_ref = common.stash_parent(parent, branch) or None  # None: git saved nothing (a dirty submodule alone)

    base = base or common.default_base(parent)
    try:
        synced = common.sync_development(parent, base)
    except common.WorktreeError as e:
        kept = f" Your changes are kept in stash {stash_ref[:9]} (git stash list)." if stash_ref else ""
        raise common.WorktreeError(f"{e}{kept}") from e
    if dirty and stash_ref is None:
        synced.notes.append(
            "Nothing was stashed: git saved none of the parent's changes (a dirty submodule); they stay in the parent."
        )
    child.parent.mkdir(parents=True, exist_ok=True)
    common.git(parent, "worktree", "add", "--quiet", "-b", branch, str(child), base)
    try:
        workspace = common.workspace_for(child)
    except common.WorktreeError:
        # Brand new and untouched: take it back out so nothing half made is left.
        common.git(parent, "worktree", "remove", "--force", str(child), check=False)
        common.git(parent, "branch", "-D", branch, check=False)
        raise
    return {
        "status": "created",
        "branch": branch,
        "path": str(child),
        "workspace": str(workspace),
        "stash": stash_ref,
        "sync": synced.to_json(),
    }


@cli.command()
@cli.option("--name", required=True, help="What the work is called; becomes feature/<name> and the folder name")
@cli.option("--base", default=None, help="Branch to sync and start from (default: the repo's default branch)")
@cli.option("--stash", is_flag=True, help="Stash the parent's changes first (only after the person agreed)")
@cli.option("--path", default=None, help="Child folder (default: beside the parent, <repo>_worktrees/<name>)")
@cli.option("--json", "as_json", is_flag=True, help="Print one JSON object (for the skills)")
def main(
    name: str, base: str | None = None, stash: bool = False, path: str | None = None, as_json: bool = False
) -> None:
    """Sync the parent's development and create a feature branch in a child worktree."""
    try:
        out = create(Path.cwd(), name, base, stash, path)
    except common.WorktreeError as e:
        if as_json:
            cli.echo(json.dumps({"status": "refused", "error": str(e)}))
        else:
            cli.secho(f"✖ {e}", fg="red", err=True)
        sys.exit(1)
    if as_json:
        cli.echo(json.dumps(out))
    elif out["status"] == "needs_stash":
        cli.echo(f"The parent has {len(out['changes'])} uncommitted change(s):")
        for line in out["changes"][:20]:
            cli.echo(f"  {line}")
        cli.echo("Nothing was created. Rerun with --stash to stash them (the stash is kept and reported).")
    else:
        for note in out["sync"]["notes"]:
            cli.echo(f"• {note}")
        if out["stash"]:
            cli.echo(f"• Parent changes stashed as {out['stash'][:9]} (git stash list; kept, not popped).")
        cli.echo(f"✔ Branch    {out['branch']}")
        cli.echo(f"  Path      {out['path']}")
        cli.echo(f"  Workspace {out['workspace']}")
    if out["status"] == "needs_stash":
        sys.exit(NEEDS_STASH)


if __name__ == "__main__":
    main()
