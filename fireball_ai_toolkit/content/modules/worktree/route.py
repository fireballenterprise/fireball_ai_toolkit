"""Route `/worktree-<verb> ...` to the matching worktree module (dispatch only).

``create <name words>`` becomes ``create --name "<name words>"``; ``create`` with no name prints
``{"status": "needs_name"}`` (exit 2) so the skill asks for one.
"""

from __future__ import annotations

import json
import shlex
import subprocess
import sys

from ..common.route_utils import build_env, find_repo_root

_PREFIX = "modules.fireball_ai_toolkit.worktree"
_SUBCOMMANDS = {"create": "create", "list": "list", "delete": "delete", "sync-development": "sync_development"}


def main() -> int:
    args = shlex.split(sys.argv[1] if len(sys.argv) > 1 else "")
    if not args or args[0] not in _SUBCOMMANDS:
        sys.stderr.write(f"usage: worktree {{{'|'.join(_SUBCOMMANDS)}}} [options]\n")
        return 1
    verb, rest = args[0], args[1:]
    if verb == "create" and rest and not rest[0].startswith("-"):
        words = [a for a in rest if not a.startswith("-")]
        flags = [a for a in rest if a.startswith("-")]
        rest = ["--name", " ".join(words), *flags]
    if verb == "create" and "--name" not in rest:
        print(json.dumps({"status": "needs_name"}))
        return 2
    command = [sys.executable, "-m", f"{_PREFIX}.{_SUBCOMMANDS[verb]}", *rest]
    # From the checkout's root (the parent or a child): git finds the parent from either.
    repo_root = find_repo_root()
    return subprocess.run(command, cwd=repo_root, env=build_env(repo_root), check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
