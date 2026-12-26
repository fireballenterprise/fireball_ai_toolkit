"""Parent/child worktree workflow: the safety and failure cases, on real temp repositories (no network: GitHub's PR
lookup is replaced by a fake)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from modules.fireball_ai_toolkit.worktree import common, create, delete
from modules.fireball_ai_toolkit.worktree import list as list_mod

pytestmark = pytest.mark.repo


def sh(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


def commit(cwd: Path, name: str, text: str = "x") -> str:
    (cwd / name).parent.mkdir(parents=True, exist_ok=True)
    (cwd / name).write_text(text)
    sh(cwd, "add", "-A")
    sh(cwd, "commit", "-qm", f"add {name}")
    return sh(cwd, "rev-parse", "HEAD")


@pytest.fixture
def env(tmp_path, monkeypatch):
    """origin (bare) + parent clone on development + a second clone ("other") to push remote commits from."""
    for k, v in {
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@t",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@t",
    }.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "development", str(origin)], check=True)
    parent = tmp_path / "repo"
    subprocess.run(["git", "clone", "-q", str(origin), str(parent)], check=True)
    sh(parent, "checkout", "-q", "-b", "development")
    (parent / ".gitignore").write_text(".venv/\nsecret.env\n")
    commit(parent, "README.md")
    sh(parent, "push", "-q", "-u", "origin", "development")
    other = tmp_path / "other"
    subprocess.run(["git", "clone", "-q", "-b", "development", str(origin), str(other)], check=True)
    prs: dict[str, common.PullRequest] = {}
    monkeypatch.setattr(common, "pull_request", lambda _cwd, branch: prs.get(branch))
    monkeypatch.chdir(parent)
    return {"tmp": tmp_path, "origin": origin, "parent": parent, "other": other, "prs": prs}


def make_child(env, name="fleet list"):
    out = create.create(env["parent"], name)
    assert out["status"] == "created"
    return Path(out["path"])


def merge_pr(env, child: Path, number=1):
    """The child's branch was pushed and its PR merged at the child's current HEAD."""
    branch = sh(child, "rev-parse", "--abbrev-ref", "HEAD")
    env["prs"][branch] = common.PullRequest(number, "MERGED", sh(child, "rev-parse", "HEAD"))


# --- create --------------------------------------------------------------------------------------------------------


def test_create_makes_branch_and_child_beside_the_parent(env):
    out = create.create(env["parent"], "Fleet List")
    child = Path(out["path"])
    assert out["branch"] == "feature/fleet-list"
    assert child == (env["tmp"] / "repo_worktrees" / "fleet-list").resolve()
    assert sh(child, "rev-parse", "--abbrev-ref", "HEAD") == "feature/fleet-list"
    assert out["workspace"] == str(child)
    assert out["stash"] is None


def test_create_fast_forwards_development_first(env):
    new = commit(env["other"], "remote.txt")
    sh(env["other"], "push", "-q")
    child = make_child(env)
    assert sh(env["parent"], "rev-parse", "development") == new
    assert (child / "remote.txt").exists()


def test_create_refuses_a_branch_that_exists(env):
    sh(env["parent"], "branch", "feature/fleet-list")
    with pytest.raises(common.WorktreeError, match="already exists"):
        create.create(env["parent"], "fleet list")


def test_create_refuses_a_remote_branch_that_exists(env):
    sh(env["other"], "push", "-q", "origin", "development:feature/fleet-list")
    with pytest.raises(common.WorktreeError, match="origin/feature/fleet-list already exists"):
        create.create(env["parent"], "fleet list")


def test_create_refuses_a_folder_that_exists(env):
    (env["tmp"] / "repo_worktrees" / "fleet-list").mkdir(parents=True)
    with pytest.raises(common.WorktreeError, match="already exists"):
        create.create(env["parent"], "fleet list")


@pytest.mark.parametrize("name", ["main/x", "development/y", "master/z"])
def test_create_refuses_protected_names(env, name):
    # A bare "development" becomes feature/development; a protected prefix is refused.
    with pytest.raises(common.WorktreeError):
        create.create(env["parent"], name)


def test_create_refuses_while_a_merge_is_in_progress(env):
    git_dir = Path(sh(env["parent"], "rev-parse", "--absolute-git-dir"))
    (git_dir / "MERGE_HEAD").write_text(sh(env["parent"], "rev-parse", "HEAD"))
    with pytest.raises(common.WorktreeError, match="merge in progress"):
        create.create(env["parent"], "x")


def test_create_asks_before_stashing_and_changes_nothing(env):
    (env["parent"] / "README.md").write_text("edited")
    (env["parent"] / "new.txt").write_text("untracked")
    out = create.create(env["parent"], "x")
    assert out["status"] == "needs_stash"
    assert len(out["changes"]) == 2
    assert (env["parent"] / "new.txt").exists()
    assert sh(env["parent"], "stash", "list") == ""
    assert not Path(out["path"]).exists()


def test_create_stash_keeps_and_reports_the_stash(env):
    (env["parent"] / "README.md").write_text("edited")
    (env["parent"] / "new.txt").write_text("untracked")
    out = create.create(env["parent"], "x", stash=True)
    assert out["status"] == "created"
    assert out["stash"] == sh(env["parent"], "rev-parse", "stash@{0}")
    assert not (env["parent"] / "new.txt").exists()  # stashed with the tracked edit…
    assert "new.txt" in sh(env["parent"], "show", "--name-only", "--format=", "stash@{0}^3")  # …and kept there


def test_create_stash_reports_none_when_git_saved_nothing(env, tmp_path):
    """Only a dirty submodule: git saves no stash, so an older one is never reported as the parent's (fireball_ai_toolkit#136)."""
    parent = env["parent"]
    sub = tmp_path / "sub"
    sub.mkdir()
    sh(sub, "init", "-q")
    sh(sub, "-c", "user.email=t@e", "-c", "user.name=T", "commit", "-q", "--allow-empty", "-m", "i")
    sh(parent, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(sub), "sub")
    sh(parent, "commit", "-q", "-m", "add sub")
    sh(parent, "push", "-q", "origin", "HEAD")
    (parent / "README.md").write_text("older work")
    sh(parent, "stash", "push", "-m", "older work")
    older = sh(parent, "rev-parse", "stash@{0}")
    (parent / "sub" / "inside.txt").write_text("dirty inside the submodule")
    out = create.create(parent, "x", stash=True)
    assert out["status"] == "created"
    assert out["stash"] is None
    assert any("Nothing was stashed" in note for note in out["sync"]["notes"])
    assert sh(parent, "rev-parse", "stash@{0}") == older


def test_create_reports_the_stash_when_sync_then_fails(env):
    commit(env["parent"], "local.txt")
    commit(env["other"], "remote.txt")
    sh(env["other"], "push", "-q")
    (env["parent"] / "README.md").write_text("edited")
    with pytest.raises(common.WorktreeError, match="kept in stash"):
        create.create(env["parent"], "x", stash=True)
    assert sh(env["parent"], "stash", "list") != ""


def test_create_rolls_back_when_the_workspace_is_invalid(env):
    (env["parent"] / "repo.code-workspace").write_text('{"folders": [{"path": "missing"}]}')
    sh(env["parent"], "add", "-A")
    sh(env["parent"], "commit", "-qm", "ws")
    sh(env["parent"], "push", "-q")
    with pytest.raises(common.WorktreeError, match="doesn't exist"):
        create.create(env["parent"], "x")
    assert not common.branch_exists(env["parent"], "feature/x")
    assert not (env["tmp"] / "repo_worktrees" / "x").exists()


def test_workspace_file_with_comments_is_used(env):
    (env["parent"] / "repo.code-workspace").write_text('// c\n{"folders": [{"path": "."},], /* c */}')
    sh(env["parent"], "add", "-A")
    sh(env["parent"], "commit", "-qm", "ws")
    sh(env["parent"], "push", "-q")
    out = create.create(env["parent"], "x")
    assert out["workspace"].endswith("repo.code-workspace")


# --- sync-development -----------------------------------------------------------------------------------------------


def test_sync_backs_up_local_commits_and_refuses_diverged(env):
    local = commit(env["parent"], "local.txt")
    commit(env["other"], "remote.txt")
    sh(env["other"], "push", "-q")
    with pytest.raises(common.WorktreeError, match="diverged"):
        common.sync_development(env["parent"])
    backups = sh(env["parent"], "branch", "--list", "backup/development-*", "--format=%(objectname)")
    assert backups == local
    assert sh(env["parent"], "rev-parse", "development") == local  # nothing moved


def test_sync_refuses_to_overwrite_an_ignored_file(env):
    sh(env["other"], "add", "-f", ".gitignore")
    (env["other"] / "secret.env").write_text("from remote")
    sh(env["other"], "add", "-f", "secret.env")
    sh(env["other"], "commit", "-qm", "track secret")
    sh(env["other"], "push", "-q")
    (env["parent"] / "secret.env").write_text("mine")
    with pytest.raises(common.WorktreeError, match="ignored files"):
        common.sync_development(env["parent"])
    assert (env["parent"] / "secret.env").read_text() == "mine"


def test_sync_keeps_uncommitted_work(env):
    commit(env["other"], "remote.txt")
    sh(env["other"], "push", "-q")
    (env["parent"] / "README.md").write_text("edited")
    common.sync_development(env["parent"])
    assert (env["parent"] / "README.md").read_text() == "edited"
    assert (env["parent"] / "remote.txt").exists()


def test_sync_moves_the_ref_only_when_parent_is_on_another_branch(env):
    sh(env["parent"], "checkout", "-q", "-b", "side")
    new = commit(env["other"], "remote.txt")
    sh(env["other"], "push", "-q")
    out = common.sync_development(env["parent"])
    assert out.after == new
    assert sh(env["parent"], "rev-parse", "--abbrev-ref", "HEAD") == "side"


# --- list / delete --------------------------------------------------------------------------------------------------


def test_list_reports_pr_state_cleanliness_and_eligibility(env):
    child = make_child(env)
    commit(child, "work.txt")
    rows = list_mod.list_children(env["parent"])["children"]
    assert len(rows) == 1 and rows[0]["eligible"] is False and "no pull request found" in rows[0]["reasons"][0]
    merge_pr(env, child)
    rows = list_mod.list_children(env["parent"])["children"]
    assert rows[0]["eligible"] is True and rows[0]["pr"]["state"] == "MERGED" and rows[0]["clean"] is True


def test_delete_removes_an_eligible_child_and_only_its_local_branch(env):
    child = make_child(env)
    commit(child, "work.txt")
    sh(child, "push", "-q", "origin", "feature/fleet-list")
    (child / ".venv").mkdir()
    (child / ".venv" / "x").write_text("ignored files don't block")
    merge_pr(env, child)
    out = delete.delete(env["parent"], str(child))
    assert out["status"] == "deleted"
    assert not child.exists()
    assert not common.branch_exists(env["parent"], "feature/fleet-list")
    assert (
        subprocess.run(
            ["git", "ls-remote", "--exit-code", str(env["origin"]), "feature/fleet-list"], check=False
        ).returncode
        == 0
    )


def test_without_a_pr_delete_waits_until_the_work_is_on_the_default_branch(env):
    """A repo that pushes straight to its default branch: a new child and an unpushed one stay, a landed one goes."""
    child = make_child(env)
    with pytest.raises(common.WorktreeError, match="no pull request found"):
        delete.delete(env["parent"], str(child))
    commit(child, "work.txt")
    with pytest.raises(common.WorktreeError, match="no pull request found"):
        delete.delete(env["parent"], str(child))
    sh(child, "push", "-q", "origin", "HEAD:development")
    assert delete.delete(env["parent"], str(child))["status"] == "deleted"
    assert not child.exists() and not common.branch_exists(env["parent"], "feature/fleet-list")


def test_delete_refuses_a_dirty_child(env):
    child = make_child(env)
    merge_pr(env, child)
    (child / "scratch.txt").write_text("untracked")
    with pytest.raises(common.WorktreeError, match="uncommitted"):
        delete.delete(env["parent"], str(child))
    assert child.exists()


def test_delete_refuses_an_unmerged_pr(env):
    child = make_child(env)
    env["prs"]["feature/fleet-list"] = common.PullRequest(1, "OPEN", sh(child, "rev-parse", "HEAD"))
    with pytest.raises(common.WorktreeError, match="open, not merged"):
        delete.delete(env["parent"], str(child))


def test_delete_refuses_when_head_moved_past_the_merged_pr(env):
    child = make_child(env)
    merge_pr(env, child)
    commit(child, "after-merge.txt")
    with pytest.raises(common.WorktreeError, match="isn't merged PR"):
        delete.delete(env["parent"], str(child))
    assert child.exists()


def test_delete_refuses_the_current_worktree(env, monkeypatch):
    child = make_child(env)
    merge_pr(env, child)
    monkeypatch.chdir(child)
    with pytest.raises(common.WorktreeError, match="runs in"):
        delete.delete(child, str(child))


def test_delete_refuses_a_protected_branch(env):
    sh(env["parent"], "checkout", "-q", "-b", "temp")
    child = env["tmp"] / "repo_worktrees" / "dev"
    sh(env["parent"], "worktree", "add", "-q", str(child), "development")
    env["prs"]["development"] = common.PullRequest(9, "MERGED", sh(child, "rev-parse", "HEAD"))
    with pytest.raises(common.WorktreeError, match="protected"):
        delete.delete(env["parent"], str(child))


def test_delete_refuses_an_operation_in_progress(env):
    child = make_child(env)
    merge_pr(env, child)
    git_dir = Path(sh(child, "rev-parse", "--absolute-git-dir"))
    (git_dir / "rebase-merge").mkdir()
    with pytest.raises(common.WorktreeError, match="rebase is in progress"):
        delete.delete(env["parent"], str(child))


def test_delete_needs_an_exact_registered_path(env):
    child = make_child(env)
    merge_pr(env, child)
    with pytest.raises(common.WorktreeError, match="No child worktree"):
        delete.delete(env["parent"], str(child.parent / "fleet"))
    with pytest.raises(common.WorktreeError, match="No child worktree"):
        delete.delete(env["parent"], str(env["parent"]))
    assert child.exists()


def test_a_main_only_repo_branches_from_main(tmp_path, monkeypatch):
    for k, v in {
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@t",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@t",
    }.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    seed = tmp_path / "seed"
    subprocess.run(["git", "clone", "-q", str(origin), str(seed)], check=True)
    sh(seed, "checkout", "-q", "-b", "main")
    commit(seed, "README.md")
    sh(seed, "push", "-q", "-u", "origin", "main")
    parent = tmp_path / "orch"
    subprocess.run(["git", "clone", "-q", str(origin), str(parent)], check=True)
    monkeypatch.setattr(common, "pull_request", lambda _cwd, _branch: None)
    assert common.default_base(parent) == "main"
    out = create.create(parent, "x")
    assert out["status"] == "created" and out["sync"]["branch"] == "main"
    assert sh(Path(out["path"]), "rev-parse", "HEAD") == sh(parent, "rev-parse", "main")
