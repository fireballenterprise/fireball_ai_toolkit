"""A tree whose only change is a dirty submodule makes no stash, so /sync, /pull, /rebase, the push and
/repo pull all never pop an older, unrelated stash (fireball_ai_toolkit#136)."""

import subprocess

import pytest
from modules.fireball_ai_toolkit.common.git_stash import stash_push, stash_ref, stash_top
from modules.fireball_ai_toolkit.repo import family, pr_push, pull, push, rebase, sync
from modules.fireball_ai_toolkit.setup.properties import FamilyRepo
from modules.fireball_ai_toolkit.worktree import common as worktree_common

pytestmark = pytest.mark.repo


def _git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True).stdout


def _repo(path):
    path.mkdir()
    _git(path, "init", "-q", "-b", "main")
    _git(path, "config", "user.email", "test@example.com")
    _git(path, "config", "user.name", "Test")
    (path / "tracked.txt").write_text("one\n")
    _git(path, "add", ".")
    _git(path, "commit", "-q", "-m", "init")
    return path


@pytest.fixture
def submodule_only(tmp_path, monkeypatch):
    """A repo with an older stash on top and, now, only a dirty submodule (its own file changed). The host's git
    config is left out."""
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    sub = _repo(tmp_path / "sub")
    repo = _repo(tmp_path / "repo")
    _git(repo, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(sub), "sub")
    _git(repo, "commit", "-q", "-m", "add sub")
    (repo / "tracked.txt").write_text("older work\n")
    _git(repo, "stash", "push", "-m", "older work")
    (repo / "sub" / "tracked.txt").write_text("changed in the submodule\n")
    assert _git(repo, "status", "--porcelain").strip()  # the tree reads as dirty ...
    _git(tmp_path, "clone", "-q", "--bare", str(repo), "origin.git")
    _git(repo, "remote", "add", "origin", str(tmp_path / "origin.git"))
    _git(repo, "fetch", "-q", "origin")
    _git(repo, "branch", "-q", "--set-upstream-to=origin/main")
    return repo


def _older_stash_untouched(repo, top):
    assert stash_top(repo) == top
    assert "older work" in _git(repo, "stash", "list")
    assert (repo / "tracked.txt").read_text() == "one\n"  # nothing popped into the tree


@pytest.mark.parametrize(
    "stash",
    [sync._stash_if_needed, pull._stash_if_needed, rebase._stash_changes, pr_push._stash_if_needed],
    ids=["sync", "pull", "rebase", "pr_push"],
)
def test_a_dirty_submodule_alone_makes_no_stash(submodule_only, stash):
    top = stash_top(submodule_only)
    assert stash(submodule_only) == ""  # ... yet nothing was stashed, so the caller won't pop
    _older_stash_untouched(submodule_only, top)


def test_stash_push_names_only_a_new_stash(submodule_only):
    top = stash_top(submodule_only)
    result, made = stash_push(submodule_only, "--include-untracked", "-m", "x")
    assert result.returncode == 0 and made == ""
    (submodule_only / "new.txt").write_text("new\n")
    result, made = stash_push(submodule_only, "--include-untracked", "-m", "y")
    assert made and made != top and made == stash_top(submodule_only)


def test_the_worktree_stash_never_reports_an_older_stash(submodule_only):
    top = stash_top(submodule_only)
    assert worktree_common.stash_parent(submodule_only, "feature/x") == ""
    _older_stash_untouched(submodule_only, top)


def test_the_push_never_pops_an_older_stash(submodule_only, monkeypatch):
    monkeypatch.setattr(push, "_resolve_conflicts", lambda *a: None)
    top = stash_top(submodule_only)
    push.push_git(submodule_only, "2026-12-17")  # no stash, nothing to commit, nothing to push
    _older_stash_untouched(submodule_only, top)


def test_repo_pull_all_never_pops_an_older_stash(submodule_only, monkeypatch):
    monkeypatch.setattr(family, "_default_branch", lambda path: "main")
    repo = FamilyRepo(
        org="o", name="repo", path=submodule_only, is_self=False, exists=True, default_branch="main", parent=None,
        status="active", visibility="", ai=False, use_ci=False, pull_request=False, purpose="",
    )  # fmt: skip
    top = stash_top(submodule_only)
    status, _detail = family._pull_one(repo)  # noqa: SLF001
    assert status == "current"
    _older_stash_untouched(submodule_only, top)


def test_a_restore_pops_our_own_stash_not_another_worktrees(submodule_only):
    """refs/stash is shared by every worktree: a stash another worktree pushed after ours sits on top."""
    (submodule_only / "ours.txt").write_text("ours\n")
    _result, ours = stash_push(submodule_only, "--include-untracked", "-m", "ours")
    (submodule_only / "theirs.txt").write_text("theirs\n")
    _result, theirs = stash_push(submodule_only, "--include-untracked", "-m", "theirs")
    assert stash_ref(submodule_only, ours) == "stash@{1}" and stash_ref(submodule_only, theirs) == "stash@{0}"
    assert sync._restore_stash(submodule_only, ours, on_failure="x")  # noqa: SLF001
    assert (submodule_only / "ours.txt").read_text() == "ours\n"
    assert not (submodule_only / "theirs.txt").exists()
    assert stash_top(submodule_only) == theirs  # theirs is still stashed, on top


def test_a_vanished_stash_is_refused_not_replaced(submodule_only):
    top = stash_top(submodule_only)
    for gone in ("0" * 40, "deadbeef" * 5):  # all digits would read as stash@{N}
        assert stash_ref(submodule_only, gone) == f"{gone}^0"
        assert not pull._restore_stash(submodule_only, gone, on_failure="x")  # noqa: SLF001
        _older_stash_untouched(submodule_only, top)


def test_rebase_keeps_our_stash_while_a_file_is_unresolved(submodule_only, monkeypatch):
    """A skipped file (or no terminal to ask) keeps the stash: dropping it lost the local side of that file."""
    (submodule_only / "ours.txt").write_text("ours\n")
    _result, ours = stash_push(submodule_only, "--include-untracked", "-m", "ours")
    monkeypatch.setattr(rebase, "_conflicted_files", lambda repo_path: ["ours.txt"])
    monkeypatch.setattr(rebase.click, "is_tty", lambda: False)
    rebase._resolve_conflicts(submodule_only, ours)  # noqa: SLF001
    assert stash_ref(submodule_only, ours) == "stash@{0}"  # still there
