"""
``worktree sync_development`` — fast-forward the parent's base branch (its default: development, or main) to origin without discarding local work
(local commits are backed up first; diverged history, an operation in progress, or ignored files in the way stop it).

Usage:
    uv run --no-sync python -m modules.fireball_ai_toolkit.worktree.sync_development [--base <branch>] [--json]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from ..common import cli
from . import common


@cli.command()
@cli.option("--base", default=None, help="Branch to fast-forward (default: the repo's default branch)")
@cli.option("--json", "as_json", is_flag=True, help="Print one JSON object (for the skills)")
def main(base: str | None = None, as_json: bool = False) -> None:
    """Fast-forward the parent's development; back up local commits first."""
    try:
        out = common.sync_development(common.parent_root(Path.cwd()), base)
    except common.WorktreeError as e:
        if as_json:
            cli.echo(json.dumps({"status": "refused", "error": str(e)}))
        else:
            cli.secho(f"✖ {e}", fg="red", err=True)
        sys.exit(1)
    if as_json:
        cli.echo(json.dumps({"status": "synced", **out.to_json()}))
        return
    for note in out.notes:
        cli.echo(f"• {note}")


if __name__ == "__main__":
    main()
