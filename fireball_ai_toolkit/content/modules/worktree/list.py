"""
``worktree list`` — every child worktree with its branch, pull request state, cleanliness and whether ``delete``
may remove it (and if not, why).

Usage:
    uv run --no-sync python -m modules.fireball_ai_toolkit.worktree.list [--json]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from ..common import cli
from . import common


def list_children(cwd: Path) -> dict:
    """``{parent, children: [ChildReport.to_json()]}``."""
    parent = common.parent_root(cwd)
    return {"parent": str(parent), "children": [common.report(cwd, w).to_json() for w in common.children(cwd)]}


@cli.command()
@cli.option("--json", "as_json", is_flag=True, help="Print one JSON object (for the skills)")
def main(as_json: bool = False) -> None:
    """List child worktrees: branch, PR state, clean or not, eligible to delete or not."""
    try:
        out = list_children(Path.cwd())
    except common.WorktreeError as e:
        cli.secho(f"✖ {e}", fg="red", err=True)
        sys.exit(1)
    if as_json:
        cli.echo(json.dumps(out))
        return
    cli.echo(f"Parent  {out['parent']}")
    if not out["children"]:
        cli.echo("No child worktrees.")
        return
    for c in out["children"]:
        pr = c["pr"]
        pr_text = f"#{pr['number']} {pr['state'].title()}" if pr else "No PR"
        mark = "✔ eligible" if c["eligible"] else "· keep"
        cli.echo(f"\n{c['path']}")
        cli.echo(f"  Branch  {c['branch'] or '(detached)'}{'  (current)' if c['current'] else ''}")
        cli.echo(f"  PR      {pr_text}")
        cli.echo(f"  Tree    {'Clean' if c['clean'] else f'{len(c["changes"])} change(s)'}")
        cli.echo(f"  Delete  {mark}" + ("" if c["eligible"] else f" — {'; '.join(c['reasons'])}"))


if __name__ == "__main__":
    main()
