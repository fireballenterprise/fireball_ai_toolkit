"""modules.fireball_ai_toolkit.versioning.project — which checkout's VERSION a bump writes."""

import pytest
from modules.fireball_ai_toolkit.common.route_utils import REPO_ROOT_ENV
from modules.fireball_ai_toolkit.versioning import project

pytestmark = pytest.mark.versioning


def _repo(path, version, pyproject=True):
    path.mkdir()
    (path / "VERSION").write_text(f"{version}\n")
    if pyproject:
        (path / "pyproject.toml").touch()
    return path


def test_a_bump_writes_the_target_repo_not_the_callers(tmp_path, monkeypatch):
    """fireball_orchestrator#309: --repo on a target with no toolkit copy (a Rust app, no pyproject.toml) bumped the caller."""
    caller, target = _repo(tmp_path / "caller", "1.0.0"), _repo(tmp_path / "target", "3.2.1", pyproject=False)
    monkeypatch.chdir(caller)
    monkeypatch.setenv(REPO_ROOT_ENV, str(target))
    assert project.bump_patch() == "3.2.2"
    assert (caller / "VERSION").read_text() == "1.0.0\n"
    (target / "VERSION").unlink()
    with pytest.raises(SystemExit):
        project.bump_patch()
    assert (caller / "VERSION").read_text() == "1.0.0\n"
