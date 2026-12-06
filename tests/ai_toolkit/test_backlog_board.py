"""`backlog add` puts every new issue on a board (the Owner: no issue off a board): the one open project linked to the repo,
else the open project titled like the repo's area label, else a visible warning. A fake `gh` stands in for GitHub."""

import json
import subprocess

from fireball_ai_toolkit.content.modules.backlog import common


class FakeGh:
    def __init__(self, linked, projects, add_ok=True):
        self.linked, self.projects, self.add_ok, self.calls = linked, projects, add_ok, []

    def __call__(self, args, *, repo=None, check=True):
        self.calls.append(args)
        if args[:2] == ["api", "graphql"]:
            out = json.dumps({"data": {"repository": {"projectsV2": {"nodes": self.linked}}}})
        elif args[:2] == ["project", "list"]:
            out = json.dumps({"projects": self.projects})
        elif args[:2] == ["project", "item-add"]:
            return subprocess.CompletedProcess(args, 0 if self.add_ok else 1, "", "" if self.add_ok else "denied")
        else:
            raise AssertionError(args)
        return subprocess.CompletedProcess(args, 0, out, "")


def test_the_one_open_linked_board_wins(monkeypatch):
    fake = FakeGh(
        linked=[{"number": 60, "title": "Fitness", "closed": False}, {"number": 9, "title": "Old", "closed": True}],
        projects=[],
    )
    monkeypatch.setattr(common, "gh", fake)
    assert common.add_to_board("org/fireball_fitness", "https://x/1", "Fitness") == 60
    assert ["project", "item-add", "60", "--owner", "org", "--url", "https://x/1"] in fake.calls


def test_without_a_linked_board_the_area_titled_one(monkeypatch):
    fake = FakeGh(
        linked=[],
        projects=[
            {"number": 71, "title": "Downloads", "closed": False},
            {"number": 3, "title": "Fitness", "closed": True},
        ],
    )
    monkeypatch.setattr(common, "gh", fake)
    assert common.board_for("org/fireball_downloads", "Downloads") == 71
    assert common.board_for("org/fireball_fitness", "Fitness") is None, "a closed board is no home"


def test_an_explicit_board_wins_and_no_board_warns(monkeypatch, capsys):
    fake = FakeGh(linked=[], projects=[])
    monkeypatch.setattr(common, "gh", fake)
    assert common.add_to_board("org/r", "https://x/2", "R", board=12) == 12
    assert common.add_to_board("org/r", "https://x/3", "R") is None
    assert "on no board" in capsys.readouterr().out + capsys.readouterr().err
