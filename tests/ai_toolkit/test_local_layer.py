"""`catalog.local_layer_name`: the repo's own `.<name>/` layer, found in a main checkout and in a linked worktree."""

from pathlib import Path

from fireball_ai_toolkit.catalog import local_layer_name


def test_a_main_checkout_uses_its_folder_name(tmp_path):
    root = tmp_path / "fireball_demo"
    (root / ".fireball_demo").mkdir(parents=True)
    (root / ".git").mkdir()
    assert local_layer_name(root) == "fireball_demo"


def test_a_worktree_uses_its_main_checkouts_name(tmp_path):
    main = tmp_path / "fireball_demo"
    (main / ".git" / "worktrees" / "review").mkdir(parents=True)
    worktree = tmp_path / "fireball_demo_review"
    (worktree / ".fireball_demo").mkdir(parents=True)
    (worktree / ".git").write_text(f"gitdir: {main / '.git' / 'worktrees' / 'review'}\n")
    assert local_layer_name(worktree) == "fireball_demo"


def test_no_local_dir_is_local(tmp_path):
    root = tmp_path / "fireball_demo_review"
    root.mkdir()
    (root / ".git").write_text("gitdir: /elsewhere/fireball_demo/.git/worktrees/review\n")
    assert local_layer_name(root) == "local"
    assert local_layer_name(Path(tmp_path / "missing")) == "local"
