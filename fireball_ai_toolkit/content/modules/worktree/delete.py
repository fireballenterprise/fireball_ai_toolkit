"""
``worktree delete`` — remove ONE child worktree and its local branch, after rechecking that it is eligible
(see ``common.report``): clean, nothing in progress, not the current worktree, not a protected branch, and its local
HEAD is the head of a merged pull request, or is on the remote's default branch when there is no pull request. The remote
branch is never touched.

The path must name a registered child exactly (no fuzzy matching). Without ``--yes`` it asks on the terminal.

Usage:
    uv run --no-sync python -m modules.fireball_ai_toolkit.worktree.delete --path ../repo-worktrees/fleet-list [--yes] [--json]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from ..common import cli
from . import common


def delete(cwd: Path, path: str) -> dict:
    """Remove the child at exactly ``path`` and its local branch; ``{status, path, branch}``. Raises WorktreeError
    (nothing removed) when it isn't a registered child or isn't eligible."""
    child = common.find_child(cwd, path)
    if child is None:
        raise common.WorktreeError(f"No child worktree is registered at exactly {Path(path).expanduser().resolve()}.")
    report = common.report(cwd, child)
    if not report.eligible:
        raise common.WorktreeError(f"{child.path} can't be deleted: {'; '.join(report.reasons)}.")
    parent = common.parent_root(cwd)
    # Removed from the parent, so the command never runs inside the folder it deletes.
    common.git(parent, "worktree", "remove", str(child.path))
    branch = child.branch or ""
    # Only if the branch still points at the merged head (nothing moved it since the check).
    if branch and common.git(parent, "rev-parse", f"refs/heads/{branch}", check=False) == child.head:
        common.git(parent, "branch", "-D", branch)
    common.git(parent, "worktree", "prune")
    return {"status": "deleted", "path": str(child.path), "branch": branch}


@cli.command()
@cli.option("--path", required=True, help="The child worktree's exact path")
@cli.option("--yes", "-y", is_flag=True, help="Already confirmed by the person")
@cli.option("--json", "as_json", is_flag=True, help="Print one JSON object (for the skills)")
def main(path: str, yes: bool = False, as_json: bool = False) -> None:
    """Remove one eligible child worktree and its local branch (never the remote branch)."""
    if not yes and not cli.confirm(f"Delete the worktree at {path} and its local branch?"):
        cli.echo("Nothing deleted.")
        sys.exit(1)
    try:
        out = delete(Path.cwd(), path)
    except common.WorktreeError as e:
        if as_json:
            cli.echo(json.dumps({"status": "refused", "error": str(e)}))
        else:
            cli.secho(f"✖ {e}", fg="red", err=True)
        sys.exit(1)
    if as_json:
        cli.echo(json.dumps(out))
    else:
        cli.echo(f"✔ Deleted {out['path']} and local branch {out['branch']} (the remote branch is untouched).")


if __name__ == "__main__":
    main()
