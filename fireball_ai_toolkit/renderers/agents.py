"""Render the repo-root entrypoints.

* ``AGENTS.md`` — the tool-neutral **index**: a short preamble, one bullet per instruction linking
  to its canonical ``.fireball_ai_toolkit/`` (or ``.<repo>/``) file with when to read it, and the source-of-truth note.
* ``CLAUDE.md`` — a fixed short pointer to ``AGENTS.md``.
"""

from __future__ import annotations

import re
from pathlib import Path

from ..catalog import ContentBundle, Instruction
from ._common import write_doc

_PREAMBLE = (
    "This repo's rules for any AI coding tool are authored once under `.fireball_ai_toolkit/` (synced from "
    "`fireball_ai_toolkit`) and `.{local}/` (this repo's own). Every `.github/`, `.claude/`, "
    "`.clinerules/`, and `.sidecar/` file is generated from them. Skills are the slash commands "
    "(`/<name>`, or loaded by the AI): {skills}. Each line says when a file applies: "
    "read the ones that match the work, and only those, before making changes:"
)

# Enough to route by, short enough to list every file: AGENTS.md is read on every task.
_ROUTE_MAX = 200

_SOURCE_OF_TRUTH = (
    "**Source of truth: `.fireball_ai_toolkit/` and `.{local}/`** — all rules and skills (slash commands) "
    "live there as tool-neutral markdown. Never hand-edit a generated provider file "
    "(`.github/`, `.claude/`, `.clinerules/`, `.sidecar/`, `AGENTS.md`, `CLAUDE.md`); edit the "
    "`.fireball_ai_toolkit/` source and run `invoke ai_toolkit.apply`."
)

_CLAUDE_MD = """# Claude Code Instructions

See `AGENTS.md` for all instructions — it links to every canonical file under `.fireball_ai_toolkit/` and
`.{local}/`, the source of truth for this repo's rules and skills (slash commands).

{source_of_truth}
"""


def _canonical(bundle: ContentBundle, slug: str) -> str:
    if bundle.is_local(slug):
        return f".{bundle.local_name}/instructions/{slug}.md"
    return f".fireball_ai_toolkit/instructions/{slug}.md"


def _route(instruction: Instruction) -> str:
    """When to read this file, for its index line: the description's first sentence, cut at a word; the label without one."""
    text = " ".join(instruction.description.split())
    if not text:
        return instruction.label
    first = re.split(r"(?<!e\.g\.)(?<!i\.e\.)(?<=\.)\s(?=[A-Z])", text, maxsplit=1)[0].rstrip(".")
    if len(first) <= _ROUTE_MAX:
        return first
    return first[:_ROUTE_MAX].rsplit(" ", 1)[0].rstrip(",;:(—- ") + "…"


def render(bundle: ContentBundle, repo_root: Path) -> list[Path]:
    local = bundle.local_name
    skills = ", ".join(f"`/{s.name}`" for s in bundle.skills if s.user_invocable) or "none"
    source_of_truth = _SOURCE_OF_TRUTH.format(local=local)
    bullets = "\n".join(f"- `{_canonical(bundle, i.slug)}`: {_route(i)}" for i in bundle.instructions)
    agents_body = (
        f"# Agent Instructions\n\n{_PREAMBLE.format(local=local, skills=skills)}\n\n{bullets}\n\n{source_of_truth}"
    )
    claude_md = _CLAUDE_MD.format(local=local, source_of_truth=source_of_truth)
    return [
        write_doc(repo_root / "AGENTS.md", agents_body),
        write_doc(repo_root / "CLAUDE.md", claude_md),
    ]
