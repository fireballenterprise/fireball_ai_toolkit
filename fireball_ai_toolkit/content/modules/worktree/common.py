"""Shared plumbing for the parent/child worktree workflow — every safety check lives here, so the four verbs
(`create`, `list`, `delete`, `sync-development`) and the four skills that call them never re-implement one.

Words used throughout:

- **parent** — the repository's main worktree (the first entry of `git worktree list`), normally on `development`.
- **child** — any other worktree of that repository: one feature branch each, created by `create`.
- **eligible** — a child that `delete` may remove: clean, no Git operation in progress, not the worktree the command
  runs in, not on a protected branch, and its work has landed: its local HEAD is exactly the head commit of a *merged*
  pull request, or (no pull request: a repo that pushes straight to its default branch) see `landed`.
"""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from ..common.git_stash import stash_push

PROTECTED_BRANCHES = ("development", "develop", "main", "master")
DEFAULT_BASE = "development"  # preferred when the repo has no origin/HEAD to say otherwise
REMOTE = "origin"
BRANCH_PREFIX = "feature/"
# Files whose presence in a worktree's git dir means a Git operation is half done.
_IN_PROGRESS = {
    "MERGE_HEAD": "merge",
    "CHERRY_PICK_HEAD": "cherry-pick",
    "REVERT_HEAD": "revert",
    "rebase-merge": "rebase",
    "rebase-apply": "rebase or am",
    "BISECT_LOG": "bisect",
}


class WorktreeError(Exception):
    """A refusal or failure the CLI reports as one line and a non-zero exit."""


def git(cwd: Path, *args: str, check: bool = True) -> str:
    """Run git in ``cwd`` and return stdout (stripped); raise WorktreeError with git's message when ``check``."""
    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=False)
    if check and result.returncode != 0:
        message = (result.stderr or result.stdout).strip() or f"git {' '.join(args)} failed"
        raise WorktreeError(message)
    return result.stdout.strip()


def git_ok(cwd: Path, *args: str) -> bool:
    """True when the git command exits 0."""
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=False).returncode == 0


# --- worktrees ---------------------------------------------------------------------------------------------------


@dataclass
class Worktree:
    """One entry of ``git worktree list --porcelain``."""

    path: Path
    head: str = ""
    branch: str | None = None
    detached: bool = False
    bare: bool = False
    locked: bool = False
    prunable: bool = False


def worktrees(cwd: Path) -> list[Worktree]:
    """Every worktree of the repository ``cwd`` belongs to; the parent (main worktree) first."""
    out: list[Worktree] = []
    for line in git(cwd, "worktree", "list", "--porcelain").splitlines():
        if line.startswith("worktree "):
            out.append(Worktree(path=Path(line[len("worktree ") :]).resolve()))
        elif not out:
            continue
        elif line.startswith("HEAD "):
            out[-1].head = line[len("HEAD ") :]
        elif line.startswith("branch "):
            out[-1].branch = line[len("branch ") :].removeprefix("refs/heads/")
        elif line == "detached":
            out[-1].detached = True
        elif line == "bare":
            out[-1].bare = True
        elif line.startswith("locked"):
            out[-1].locked = True
        elif line.startswith("prunable"):
            out[-1].prunable = True
    if not out:
        raise WorktreeError("Not inside a Git repository.")
    return out


def parent_root(cwd: Path) -> Path:
    """The parent (main) worktree's folder, from anywhere inside the repository."""
    return worktrees(cwd)[0].path


def current_root(cwd: Path) -> Path | None:
    """The worktree ``cwd`` is in (None outside any)."""
    top = git(cwd, "rev-parse", "--show-toplevel", check=False)
    return Path(top).resolve() if top else None


def children(cwd: Path) -> list[Worktree]:
    """The parent's child worktrees (everything but the main one)."""
    return worktrees(cwd)[1:]


def find_child(cwd: Path, path: str | Path) -> Worktree | None:
    """The child registered at exactly ``path`` (resolved; no fuzzy match)."""
    target = Path(path).expanduser().resolve()
    return next((w for w in children(cwd) if w.path == target), None)


# --- state checks ------------------------------------------------------------------------------------------------


def in_progress(path: Path) -> list[str]:
    """Git operations left half done in the worktree at ``path`` (merge, rebase, cherry-pick, revert, bisect)."""
    git_dir = Path(git(path, "rev-parse", "--absolute-git-dir"))
    return [name for marker, name in _IN_PROGRESS.items() if (git_dir / marker).exists()]


def changes(path: Path) -> list[str]:
    """Tracked and untracked changes in the worktree at ``path`` (``git status --porcelain`` lines, ignored files left out)."""
    out = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=all"], cwd=path, capture_output=True, text=True, check=True
    ).stdout
    return [line for line in out.splitlines() if line.strip()]


def branch_exists(cwd: Path, branch: str) -> bool:
    """A local branch named ``branch`` exists."""
    return git_ok(cwd, "show-ref", "--verify", "--quiet", f"refs/heads/{branch}")


def remote_branch_exists(cwd: Path, branch: str, remote: str = REMOTE) -> bool:
    """``remote``'s branch ``branch`` is known locally (after a fetch)."""
    return git_ok(cwd, "show-ref", "--verify", "--quiet", f"refs/remotes/{remote}/{branch}")


def has_remote(cwd: Path, remote: str = REMOTE) -> bool:
    """The repository has a remote called ``remote``."""
    return remote in git(cwd, "remote").split()


def slug(name: str) -> str:
    """A branch/folder-safe name: lowercase, runs of other characters become one ``-``."""
    s = re.sub(r"[^a-z0-9._-]+", "-", name.strip().lower()).strip("-._")
    if not s:
        raise WorktreeError("Give the worktree a name with at least one letter or digit.")
    return s[:60]


def branch_for(name: str) -> str:
    """``feature/<slug>`` unless ``name`` already names a branch path (``fix/x``)."""
    branch = name.strip() if "/" in name.strip() else BRANCH_PREFIX + slug(name)
    if branch.split("/")[0] in PROTECTED_BRANCHES or branch in PROTECTED_BRANCHES:
        raise WorktreeError(f"'{branch}' is a protected branch name.")
    result = subprocess.run(
        ["git", "check-ref-format", "--branch", branch], capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        raise WorktreeError(f"'{branch}' isn't a valid branch name.")
    return branch


def child_path_for(parent: Path, name: str) -> Path:
    """Where a child lives: ``<parent's folder>/../<repo>_worktrees/<slug>``, beside the parent, never inside it."""
    return (parent.parent / f"{parent.name}_worktrees" / slug(name.rsplit("/", maxsplit=1)[-1])).resolve()


# --- pull requests -----------------------------------------------------------------------------------------------


@dataclass
class PullRequest:
    """The pull request a branch belongs to, as GitHub reports it."""

    number: int
    state: str  # OPEN / MERGED / CLOSED
    head: str  # the PR's head commit
    url: str = ""


def pull_request(cwd: Path, branch: str) -> PullRequest | None:
    """The branch's most relevant PR (a merged one first, else the newest); None when there's none or ``gh`` can't tell."""
    result = subprocess.run(
        [
            "gh",
            "pr",
            "list",
            "--head",
            branch,
            "--state",
            "all",
            "--limit",
            "20",
            "--json",
            "number,state,headRefOid,url",
        ],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        return None
    try:
        rows = json.loads(result.stdout or "[]")
    except json.JSONDecodeError:
        return None
    prs = [
        PullRequest(int(r["number"]), str(r["state"]).upper(), str(r.get("headRefOid") or ""), str(r.get("url") or ""))
        for r in rows
    ]
    merged = [p for p in prs if p.state == "MERGED"]
    pool = merged or prs
    return max(pool, key=lambda p: p.number) if pool else None


# --- eligibility -------------------------------------------------------------------------------------------------


@dataclass
class ChildReport:
    """A child as `list` shows it and `delete` rechecks it."""

    path: Path
    branch: str | None
    head: str
    clean: bool
    changes: list[str] = field(default_factory=list)
    in_progress: list[str] = field(default_factory=list)
    pr: PullRequest | None = None
    current: bool = False
    reasons: list[str] = field(default_factory=list)

    @property
    def eligible(self) -> bool:
        """Safe to delete: no reason against it."""
        return not self.reasons

    def to_json(self) -> dict:
        """The JSON row `list --json` prints."""
        return {
            "path": str(self.path),
            "branch": self.branch,
            "head": self.head,
            "clean": self.clean,
            "changes": self.changes,
            "inProgress": self.in_progress,
            "pr": None
            if self.pr is None
            else {"number": self.pr.number, "state": self.pr.state, "head": self.pr.head, "url": self.pr.url},
            "current": self.current,
            "eligible": self.eligible,
            "reasons": self.reasons,
        }


def landed(cwd: Path, child: Worktree, remote: str = REMOTE) -> bool:
    """The child's own commits are on ``remote``'s default branch (as last fetched). False for a branch that never got a
    commit, which is new work, not finished work: its HEAD is still where its reflog starts (no reflog: can't tell)."""
    moves = git(cwd, "reflog", "show", "--format=%H", f"refs/heads/{child.branch}", check=False).splitlines()
    if not moves or moves[-1] == child.head:
        return False
    try:
        base = default_base(parent_root(cwd), remote)
    except WorktreeError:
        return False
    return git_ok(cwd, "merge-base", "--is-ancestor", child.head, f"refs/remotes/{remote}/{base}")


def report(cwd: Path, child: Worktree) -> ChildReport:
    """Everything that decides whether ``child`` may be removed, checked now."""
    here = current_root(cwd)
    missing = not child.path.exists()
    pending = [] if missing else in_progress(child.path)
    dirty = [] if missing else changes(child.path)
    pr = pull_request(cwd, child.branch) if child.branch else None
    r = ChildReport(
        child.path, child.branch, child.head, clean=not dirty and not missing, changes=dirty, in_progress=pending, pr=pr
    )
    r.current = here == child.path
    if missing:
        r.reasons.append("its folder is missing (run git worktree prune)")
    if r.current:
        r.reasons.append("it's the worktree this command runs in")
    if not child.branch:
        r.reasons.append("no branch (detached HEAD)")
    elif child.branch in PROTECTED_BRANCHES:
        r.reasons.append(f"'{child.branch}' is a protected branch")
    if child.locked:
        r.reasons.append("it's locked (git worktree unlock first)")
    if pending:
        r.reasons.append(f"a {', '.join(pending)} is in progress")
    if dirty:
        r.reasons.append(f"{len(dirty)} uncommitted change(s)")
    if pr is None:
        if not child.branch or not landed(cwd, child):
            r.reasons.append("no pull request found, and no commits of its own on the remote's default branch")
    elif pr.state != "MERGED":
        r.reasons.append(f"its pull request #{pr.number} is {pr.state.lower()}, not merged")
    elif pr.head != child.head:
        r.reasons.append(f"local HEAD {child.head[:9]} isn't merged PR #{pr.number}'s head {pr.head[:9]}")
    return r


def default_base(parent: Path, remote: str = REMOTE) -> str:
    """The branch children start from: the remote's default branch (``origin/HEAD``), else the first local one of
    development, develop, main, master. A main-only repo gets ``main``."""
    head = git(parent, "symbolic-ref", "--quiet", "--short", f"refs/remotes/{remote}/HEAD", check=False)
    if head.startswith(f"{remote}/"):
        return head[len(remote) + 1 :]
    for name in (DEFAULT_BASE, *PROTECTED_BRANCHES):
        if branch_exists(parent, name):
            return name
    raise WorktreeError("Can't tell the parent's base branch; pass --base.")


# --- syncing the parent's development ------------------------------------------------------------------------------


@dataclass
class SyncResult:
    """What `sync_development` did."""

    branch: str
    before: str
    after: str
    backup: str | None = None
    fetched: bool = True
    notes: list[str] = field(default_factory=list)

    def to_json(self) -> dict:
        """The JSON `sync-development --json` prints."""
        return {
            "branch": self.branch,
            "before": self.before,
            "after": self.after,
            "backup": self.backup,
            "fetched": self.fetched,
            "notes": self.notes,
        }


def _now() -> str:
    return datetime.now(UTC).strftime("%Y%m%d-%H%M%S")


def ignored_overwrites(worktree: Path, old: str, new: str) -> list[str]:
    """Ignored files on disk in ``worktree`` that moving from ``old`` to ``new`` would silently replace (Git overwrites
    ignored files on checkout without asking): files ``new`` adds that already exist here as ignored files."""
    added = git(worktree, "diff", "--name-only", "--no-renames", "--diff-filter=A", old, new)
    on_disk = [p for p in added.splitlines() if p and (worktree / p).exists()]
    if not on_disk:
        return []
    result = subprocess.run(
        ["git", "check-ignore", "--no-index", *on_disk], cwd=worktree, capture_output=True, text=True, check=False
    )
    return [line for line in result.stdout.splitlines() if line.strip()]


def sync_development(parent: Path, base: str | None = None, remote: str = REMOTE) -> SyncResult:
    """Fast-forward the parent's ``base`` branch (default: ``default_base``) to ``remote``'s, never discarding local work:

    - refuses while a Git operation is in progress in the parent;
    - backs up local ``base`` commits the remote doesn't have to ``backup/<base>-<UTC time>`` before anything moves;
    - refuses (backup kept) when local and remote have diverged — that needs a person;
    - refuses when the update would overwrite ignored files on disk;
    - fast-forwards with ``git merge --ff-only`` when ``base`` is checked out (Git itself refuses rather than touch
      uncommitted edits), else moves the ``base`` ref only when it's a pure fast-forward.
    """
    pending = in_progress(parent)
    if pending:
        raise WorktreeError(f"The parent has a {', '.join(pending)} in progress; finish or abort it first.")
    base = base or default_base(parent, remote)
    if not branch_exists(parent, base):
        raise WorktreeError(f"The parent has no local '{base}' branch.")
    result = SyncResult(branch=base, before=git(parent, "rev-parse", base), after="")
    upstream = f"{remote}/{base}"
    if not has_remote(parent, remote):
        result.fetched = False
        result.after = result.before
        result.notes.append(f"No '{remote}' remote; nothing to sync.")
        return result
    git(parent, "fetch", "--quiet", remote, base)
    if not remote_branch_exists(parent, base, remote):
        raise WorktreeError(f"{upstream} doesn't exist.")
    ahead, behind = (int(n) for n in git(parent, "rev-list", "--left-right", "--count", f"{base}...{upstream}").split())
    if ahead:
        result.backup = f"backup/{base}-{_now()}"
        git(parent, "branch", result.backup, base)
        result.notes.append(f"Backed up {ahead} local '{base}' commit(s) to {result.backup}.")
    if ahead and behind:
        raise WorktreeError(
            f"Local '{base}' and {upstream} have diverged ({ahead} local, {behind} remote commits); nothing was moved. "
            f"Your commits are safe on {result.backup}."
        )
    if not behind:
        result.after = result.before
        result.notes.append(f"'{base}' is up to date with {upstream}.")
        return result
    on_base = git(parent, "rev-parse", "--abbrev-ref", "HEAD") == base
    if on_base:
        clobbered = ignored_overwrites(parent, base, upstream)
        if clobbered:
            raise WorktreeError(
                "Updating would overwrite ignored files in the parent: "
                + ", ".join(clobbered[:10])
                + ". Move them aside first."
            )
        git(parent, "merge", "--ff-only", "--quiet", upstream)
    else:
        git(parent, "update-ref", f"refs/heads/{base}", upstream, result.before)
    result.after = git(parent, "rev-parse", base)
    result.notes.append(f"Fast-forwarded '{base}' {result.before[:9]} → {result.after[:9]} ({behind} commit(s)).")
    return result


# --- workspaces --------------------------------------------------------------------------------------------------


def _jsonc(text: str) -> object:
    """Parse VS Code's JSON-with-comments: drop // and /* */ comments (outside strings) and trailing commas."""
    out, i, n, in_str = [], 0, len(text), False
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 1
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
            out.append(c)
        elif text.startswith("//", i):
            while i < n and text[i] != "\n":
                i += 1
            continue
        elif text.startswith("/*", i):
            end = text.find("*/", i + 2)
            i = n if end < 0 else end + 2
            continue
        else:
            out.append(c)
        i += 1
    return json.loads(re.sub(r",(\s*[}\]])", r"\1", "".join(out)))


def workspace_for(child: Path) -> Path:
    """The child's workspace to open: its ``*.code-workspace`` file when it has one (checked: valid JSON whose folders
    exist), else the child folder itself."""
    files = sorted(child.glob("*.code-workspace"))
    if not files:
        if not (child / ".git").exists():
            raise WorktreeError(f"{child} isn't a Git worktree.")
        return child
    ws = files[0]
    try:
        data = _jsonc(ws.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise WorktreeError(f"{ws.name} isn't a valid workspace file: {e}") from e
    folders = data.get("folders") if isinstance(data, dict) else None
    if not isinstance(folders, list) or not folders:
        raise WorktreeError(f"{ws.name} lists no folders.")
    for f in folders:
        rel = f.get("path") if isinstance(f, dict) else None
        if not isinstance(rel, str) or not (ws.parent / rel).resolve().exists():
            raise WorktreeError(f"{ws.name} names a folder that doesn't exist: {rel}")
    return ws


def stash_parent(parent: Path, label: str) -> str:
    """Stash the parent's tracked and untracked changes (kept, never popped) and return the stash's commit.

    "" when git saved nothing (a dirty submodule alone): ``stash@{0}`` is then an older, unrelated stash, never reported.
    """
    result, made = stash_push(parent, "--include-untracked", "--message", f"worktree-create {label} {_now()}")
    if result.returncode != 0:
        raise WorktreeError((result.stderr or result.stdout).strip() or "git stash push failed")
    return made
