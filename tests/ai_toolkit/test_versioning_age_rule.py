"""`/update libs` and `/upgrade` follow the dependency age rule (fireball_ai_toolkit#123): a patch/minor once 48 h old, a new major
once its x.0.0 is 30 days old and it has at least one patch, prereleases only from a prerelease, and a dry run never writes."""

from datetime import UTC, datetime, timedelta

import tomlkit

from fireball_ai_toolkit.content.modules.versioning import libs, upgrade

NOW = datetime(2026, 12, 5, 12, tzinfo=UTC)


def _ago(**kwargs):
    return NOW - timedelta(**kwargs)


def test_a_patch_or_minor_waits_48_hours():
    releases = [("4.1.4", _ago(days=20)), ("4.1.5", _ago(days=3)), ("4.2.0", _ago(hours=20))]
    version, held = libs.pick_version("4.1.4", releases, NOW)
    assert version == "4.1.5"
    assert held and held.startswith("4.2.0") and "48 h" in held


def test_a_major_waits_for_its_x_0_0_to_be_30_days_old():
    young = [("0.0.114", _ago(days=9)), ("1.0.0", _ago(days=4)), ("1.0.1", _ago(days=3))]
    version, held = libs.pick_version("0.0.114", young, NOW)
    assert version is None and "new major" in held
    soaked = [("0.0.114", _ago(days=60)), ("1.0.0", _ago(days=40)), ("1.0.1", _ago(days=35))]
    assert libs.pick_version("0.0.114", soaked, NOW) == ("1.0.1", None)


def test_a_major_also_waits_for_its_first_patch():
    """x.0.0 alone, however old, is held: a new major is taken once a fix release (x.0.1 or x.1.0) is out and 48 h old."""
    alone = [("10.0.12", _ago(days=90)), ("11.0.0", _ago(days=43))]
    version, held = libs.pick_version("10.0.12", alone, NOW)
    assert version is None and "no patch yet" in held
    patched = [*alone, ("11.0.1", _ago(days=15))]
    assert libs.pick_version("10.0.12", patched, NOW) == ("11.0.1", None)
    fresh = [*alone, ("11.0.1", _ago(hours=10))]
    assert libs.pick_version("10.0.12", fresh, NOW)[0] is None


def test_prereleases_only_from_a_prerelease():
    releases = [("2.0.0", _ago(days=90)), ("2.1.0rc1", _ago(days=10))]
    assert libs.pick_version("2.0.0", releases, NOW)[0] is None
    assert libs.pick_version("2.1.0b1", releases + [("2.1.0rc2", _ago(days=5))], NOW)[0] == "2.1.0rc2"


def test_find_updates_holds_an_unreadable_package_and_keeps_the_operator():
    doc = tomlkit.parse('[project]\ndependencies = ["pylint~=4.1.4", "ty==0.0.114", "mystery>=1.0"]\n')
    outdated = [{"name": n, "latest_version": "9"} for n in ("pylint", "ty", "mystery")]
    releases = {
        "pylint": [("4.1.4", _ago(days=30)), ("4.1.5", _ago(days=3))],
        "ty": [("0.0.114", _ago(days=9)), ("1.0.0", _ago(days=1))],
    }
    held: list[str] = []
    updates = libs.find_updates(doc, outdated, [], releases_of=releases.get, now=NOW, held=held)
    assert [(u["package"], u["new"]) for u in updates] == [("pylint", "~=4.1.5")]
    assert any(note.startswith("ty:") for note in held) and any("mystery" in note and "unreadable" in note for note in held)


def test_the_lock_upgrade_excludes_anything_newer_than_48_hours():
    command = upgrade.uv_sync_command(NOW)
    assert command[:3] == ["uv", "sync", "--upgrade"]
    assert command[command.index("--exclude-newer") + 1] == "2026-12-03T12:00:00Z"


def test_a_dry_run_never_writes(tmp_path, monkeypatch):
    (tmp_path / "pyproject.toml").write_text('[project]\ndependencies = ["pylint~=4.1.4"]\n')
    before = (tmp_path / "pyproject.toml").read_text()
    monkeypatch.setattr(libs, "get_repo_local", lambda: tmp_path)
    monkeypatch.setattr(libs, "get_installed_packages", lambda: [{"name": "pylint", "version": "4.1.4"}])
    monkeypatch.setattr(libs, "get_outdated_packages", lambda: [{"name": "pylint", "latest_version": "4.1.5"}])
    monkeypatch.setattr(libs, "pypi_releases", lambda name: [("4.1.4", _ago(days=30)), ("4.1.5", _ago(days=3))])
    libs.main(dry_run=True, no_confirm=True)
    assert (tmp_path / "pyproject.toml").read_text() == before
