"""Parent/child git worktree tasks (see `modules/fireball_ai_toolkit/worktree/`). `context.run("python -m ...")`,
matching every other task here."""

import shlex

from invoke import task

_MODULE = "modules.fireball_ai_toolkit.worktree"


def _run(context, verb, *pairs, flags=()):
    parts = [f"python -m {_MODULE}.{verb}"]
    for key, value in pairs:
        if value not in (None, ""):
            parts.append(f"--{key} {shlex.quote(str(value))}")
    parts.extend(f"--{flag}" for flag in flags)
    context.run(" ".join(parts), pty=False)


@task(
    help={"name": "what the work is called (feature/<name>)", "stash": "stash parent changes first", "json": "JSON out"}
)
def create(context, name, base="development", stash=False, path="", json=False):  # noqa: A002
    """Sync the parent's development and create a feature branch in a child worktree"""
    _run(
        context,
        "create",
        ("name", name),
        ("base", base),
        ("path", path),
        flags=[f for f, on in (("stash", stash), ("json", json)) if on],
    )


@task(name="list", help={"json": "JSON out"})
def list_(context, json=False):  # noqa: A002
    """List child worktrees: branch, PR state, clean or not, eligible to delete"""
    _run(context, "list", flags=["json"] if json else [])


@task(help={"path": "the child's exact path", "yes": "already confirmed", "json": "JSON out"})
def delete(context, path, yes=False, json=False):  # noqa: A002
    """Remove one eligible child worktree and its local branch (never the remote branch)"""
    _run(context, "delete", ("path", path), flags=[f for f, on in (("yes", yes), ("json", json)) if on])


@task(name="sync-development", help={"base": "branch to fast-forward", "json": "JSON out"})
def sync_development(context, base="development", json=False):  # noqa: A002
    """Fast-forward the parent's development; back up local commits first"""
    _run(context, "sync_development", ("base", base), flags=["json"] if json else [])
