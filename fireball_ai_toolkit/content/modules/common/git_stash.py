"""An auto-stash that knows whether it stashed.

`git status --porcelain` lists changes `git stash push` can't save (a dirty submodule's own work, for one). The
push then exits 0 with "No local changes to save" and makes no stash, and a later `git stash pop` would pop an
older stash that belongs to other work. A stash counts as made only when ``refs/stash`` moved.
"""

from __future__ import annotations

import subprocess
from pathlib import Path


def stash_top(repo_path: Path | str) -> str:
    """The commit ``refs/stash`` points at, or "" when there is no stash."""
    result = subprocess.run(
        ["git", "rev-parse", "-q", "--verify", "refs/stash"], cwd=repo_path, capture_output=True, text=True, check=False
    )
    return result.stdout.strip() if result.returncode == 0 else ""


def stash_push(repo_path: Path | str, *args: str) -> tuple[subprocess.CompletedProcess[str], str]:
    """Run ``git stash push <args>``. Returns git's result and the new stash's commit ("" when none was made, and whenever git
    exits non-zero, even if it saved a stash first: every caller stops there)."""
    before = stash_top(repo_path)
    result = subprocess.run(["git", "stash", "push", *args], cwd=repo_path, capture_output=True, text=True, check=False)
    after = stash_top(repo_path) if result.returncode == 0 else ""
    return result, after if after and after != before else ""


NOTHING_STASHED = "Nothing stashed: git saved none of the listed changes (a dirty submodule, or only excluded files) — nothing to restore"


def stash_ref(repo_path: Path | str, commit: str) -> str:
    """The ``stash@{n}`` entry of the stash ``commit`` (what `stash_push` returned), for `git stash pop`/`drop`.

    ``refs/stash`` is one ref for every worktree of a repo, so another worktree's stash may sit above ours and
    ``stash@{0}`` would be its work. When ours is gone ``<commit>^0`` is returned: pop/drop refuse it ("not a stash
    reference") instead of taking someone else's. Never the bare commit: git reads an all-digit argument as ``stash@{N}``.
    """
    if not commit:
        raise ValueError("stash_ref needs the stash's commit")
    listed = subprocess.run(
        ["git", "stash", "list", "--format=%H"], cwd=repo_path, capture_output=True, text=True, check=False
    ).stdout.split()
    return f"stash@{{{listed.index(commit)}}}" if commit in listed else f"{commit}^0"
