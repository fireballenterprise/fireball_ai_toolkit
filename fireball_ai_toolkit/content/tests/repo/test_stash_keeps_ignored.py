"""The auto-stash in /sync, /pull and /rebase keeps ignored files (.venv, tmp/ keys, .rust) in place (fireball_ai_toolkit#129)."""

import inspect
import subprocess

import pytest
from modules.fireball_ai_toolkit.repo import pull, rebase, sync

pytestmark = pytest.mark.repo


def _git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True).stdout


@pytest.fixture
def dirty_repo(tmp_path):
    """A repo with a changed tracked file, a new untracked file and an ignored venv file."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test")
    (repo / ".gitignore").write_text(".venv/\n")
    (repo / "tracked.txt").write_text("one\n")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "init")
    (repo / "tracked.txt").write_text("two\n")
    (repo / "new.txt").write_text("new\n")
    (repo / ".venv").mkdir()
    (repo / ".venv" / "python").write_text("venv\n")
    return repo


@pytest.mark.parametrize(
    "stash",
    [sync._stash_if_needed, pull._stash_if_needed, rebase._stash_changes],
    ids=["sync", "pull", "rebase"],
)
def test_the_auto_stash_keeps_ignored_files(dirty_repo, stash):
    assert stash(dirty_repo) is True
    # Tracked and untracked changes went into the stash ...
    assert (dirty_repo / "tracked.txt").read_text() == "one\n"
    assert not (dirty_repo / "new.txt").exists()
    # ... the ignored venv stayed where it was.
    assert (dirty_repo / ".venv" / "python").read_text() == "venv\n"
    _git(dirty_repo, "stash", "pop")
    assert (dirty_repo / "tracked.txt").read_text() == "two\n"
    assert (dirty_repo / "new.txt").read_text() == "new\n"


def test_no_auto_stash_passes_all():
    """`git stash push --all` stashes ignored files too; none of the repo commands may use it."""
    for module in (sync, pull, rebase):
        source = inspect.getsource(module)
        assert '"stash", "push", "--all"' not in source, module.__name__
