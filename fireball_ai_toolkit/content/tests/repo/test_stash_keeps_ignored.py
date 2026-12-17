"""The auto-stash in /sync, /pull and /rebase keeps ignored files (.venv, tmp/ keys, .rust) in place (fireball_ai_toolkit#129)."""

import re
import subprocess
from pathlib import Path

import pytest
from modules.fireball_ai_toolkit.repo import pull, rebase, sync

pytestmark = pytest.mark.repo


def _git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True).stdout


@pytest.fixture
def dirty_repo(tmp_path, monkeypatch):
    """A repo with a changed tracked file, a new untracked file and an ignored venv file. The host's git config is left out (signing,
    hooks, `status.showUntrackedFiles` would change what is committed or stashed)."""
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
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
    made = stash(dirty_repo)
    assert made and made == _git(dirty_repo, "rev-parse", "refs/stash").strip()  # the stash's commit
    # Tracked and untracked changes went into the stash ...
    assert (dirty_repo / "tracked.txt").read_text() == "one\n"
    assert not (dirty_repo / "new.txt").exists()
    # ... the ignored venv stayed where it was.
    assert (dirty_repo / ".venv" / "python").read_text() == "venv\n"
    _git(dirty_repo, "stash", "pop")
    assert (dirty_repo / "tracked.txt").read_text() == "two\n"
    assert (dirty_repo / "new.txt").read_text() == "new\n"


def test_no_repo_command_stashes_ignored_files():
    """`git stash --all` / `-a` stashes ignored files too: no repo command may pass it."""
    modules = Path(sync.__file__).parent.parent
    for path in sorted([*modules.glob("repo/*.py"), *modules.glob("worktree/*.py")]):
        text = path.read_text()
        calls = re.findall(r"\[[^\]]*\"stash\"[^\]]*\]", text, flags=re.S) + re.findall(
            r"stash_push\([^)]*\)", text, flags=re.S
        )
        for call in calls:
            assert not re.search(r"\"(--all|-a)\"", call), f"{path.name}: {call}"
