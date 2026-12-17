"""A tree whose only change is a dirty submodule makes no stash, so /sync, /pull, /rebase, the push and
/repo pull all never pop an older, unrelated stash (fireball_ai_toolkit#136)."""

import subprocess

import pytest
from modules.fireball_ai_toolkit.common.git_stash import stash_push, stash_top
from modules.fireball_ai_toolkit.repo import pr_push, pull, rebase, sync
from modules.fireball_ai_toolkit.worktree import common as worktree_common

pytestmark = pytest.mark.repo


def _git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True).stdout


def _repo(path):
    path.mkdir()
    _git(path, "init", "-q")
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
    assert stash(submodule_only) is False  # ... yet nothing was stashed, so the caller won't pop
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
