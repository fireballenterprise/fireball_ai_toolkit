# Changelog
## 2.4.22
**`worktree.delete` works in repos without pull requests:** a clean child whose own commits are on the remote's default branch
can be deleted; before, every child was refused with "no pull request found". A new child with no commits yet is still kept.

## 2.4.20
**A new Python waits for x.y.1** (fireball_orchestrator#169, the dependency policy): `versioning.check --only python` no longer
moves to a minor whose only release is x.y.0.

**Build numbers are a counter beside `VERSION`** (fireball_orchestrator#248): `versioning.md` has the rule (one counter per app,
`build-<N>` tags, the formats), and `versioning.bump build` with its `X.Y.Z-NNN` suffix is gone (a `-NNN` sorted below the
release it was built from). `VERSION` is plain `X.Y.Z`.

## 2.4.19
**`tests.md` follow-up:** plain wording, generic examples (no project names), and the description and `applyTo` now cover writing
or reviewing tests in any language, so the Writing Tests section is found when it matters.
## 2.4.18
**`tests.md` has a Writing Tests section:** write a test only when it can catch a real failure (format round trips, algorithm
invariants, regressions, integrations of real parts); no tests of constants, order, mock round trips, duplicates or wording;
read the suite before adding a test and leave every touched test better (grouped, parallel, no duplicates).
## 2.4.17
**`AGENTS.md` says when to read each instruction file:** every index line carries the first sentence of the file's `description` (cut at 200
characters) instead of its title, so an AI opens only the files that match the work. Put the trigger in the first sentence.
**`versioning.bump --repo <checkout>` bumps that checkout** (fireball_orchestrator#309): for a target without its own toolkit copy it bumped
the caller's `VERSION`.

## 2.4.15
**A clone under another folder name keeps the repo's own layer** (fireball_ai_toolkit#106): `local_layer_name` also tries
origin's repo name, so `apply` in `fireball_ai_vault_skillsmig` renders `.fireball_ai_vault/`'s skills instead of deleting
them. When no name matches but a dot-dir holds hand-written `skills/*.md` or `instructions/*.md`, it stops with
`LocalLayerError` naming the dir instead of falling back to `local`. The docs skill's generated-files list names
`.github/skills/` and `copilot-instructions.md` (no `.github/prompts/` since 2.0.0).

## 2.4.14
**An auto-stash that saved nothing never pops someone else's stash** (fireball_ai_toolkit#136): a tree whose only change is a
dirty submodule reads as dirty, but `git stash push` saves nothing and exits 0, so `/sync`, `/pull`, `/rebase`, the push,
`/repo pull all` then popped an older, unrelated stash. A stash now counts only when `refs/stash` moved
(`common/git_stash.stash_push`), and every pop/drop names its own stash (`stash_ref`): `refs/stash` is shared by all of a
repo's worktrees, so `stash@{0}` may be another worktree's. `/worktree-create --stash` reports `stash: null` and a note
instead of an older stash, and the push no longer fails committing when the only change is a dirty submodule.

## 2.4.13
**`/sync`, `/pull` and `/rebase` leave ignored files alone** (fireball_ai_toolkit#129): their auto-stash is
`git stash push --include-untracked`, never `--all`, which stashed and deleted `.venv`, `tmp/` keys, `.rust` and caches mid-sync
(minutes of hashing gigabytes). Tracked and untracked changes are stashed and restored as before.

## 2.4.10
**A worktree keeps the repo's own layer:** `local_layer_name` also tries the main checkout's name (from the worktree's `.git`
file), so `apply` in `fireball_orchestrator_review5` renders `.fireball_orchestrator/`'s skills instead of deleting them, and
`invoke test`'s drift gate passes in worktrees.

## 2.4.9
**Worktrees start from the repo's default branch** (`origin/HEAD`: development, or main in a main-only repo) instead of always
`development`; `--base` still overrides. The task is `invoke worktree.sync_development`.

## 2.4.8
**Parent/child git worktrees: `/worktree-create`, `/worktree-list`, `/worktree-delete`, `/worktree-cleanup`.**

Why: several pieces of work (and several AI chats) at once need their own folders and branches, without risking the parent's
uncommitted work or deleting anything unmerged.

- New module `worktree` + `invoke worktree.{create,list,delete,sync-development}`: children live beside the parent in
  `<repo>_worktrees/<name>` on `feature/<name>`. `create` syncs development first (local commits backed up to
  `backup/development-<UTC>`, fast-forward only, no ignored-file overwrites), asks before stashing parent changes (stash kept and
  reported) and validates the child's workspace. `delete` removes only a clean child whose local HEAD is a merged PR's head, never
  the current worktree, a protected branch or a remote branch.
- New skills call those commands; they open the child with `code -n`, ask the person to close a child's window before deleting
  it, and say to start a new chat in the child's window.
- New instructions `worktrees.md`; focused tests in `tests/worktree/` (collisions, operations in progress, ignored files,
  divergence backup, stash kept, dirty/unmerged/moved/current/protected refusals).
## 2.4.5
**Company-specific rules leave the toolkit: it stays a generic, public toolkit any org can use.**

Why: the toolkit is public and meant to be usable outside Fireball Enterprise; these rules and the skill are about Fireball's own
apps and its orchestrator, so they now live in the orchestrator's local layer (`.fireball_orchestrator/`), the only repo that
needs them.

- Removed instructions: `fireball_kit` (now merged into the orchestrator's `kit.md`), `fireball_log`, `mcp_status_ticker`,
  `company_name`, `minimum_os_versions`.
- Removed skill: `show-progress` (it runs the orchestrator's `invoke progress.show`).
- Examples no longer name personal or product paths (`--repo ../dotfiles`; the Rust setup no longer cites a product).

## 2.4.3
**`/show-progress`: a live progress bar with a percentage for any long task, in every repo.**

- New skill `show-progress`: runs the orchestrator's `invoke progress.show` on the task's log (one line now, then every 5 minutes
  or the interval asked for, until the task ends). Every step is an equal share; its sections split it equally.

## 2.4.0
**ty in `tests.style`, `--scope` for the family verbs, and the Brewfile / winget step in setup (orchestrator#253).**

Why: the family had no type checker; the orchestrator adopted ty (pinned under the dependency age rule) with every diagnostic fixed.

- New `tests/ty.py` (`style:ty`, on for every Python repo): `ty check`, configured by the repo's `pyproject.toml` `[tool.ty]`. A repo
  without ty in its environment skips it, like every other tool, so each repo turns it on by adding the dev dependency.
- `tests.style --only ty` runs it alone.
- The shared tasks use `@task()` instead of a bare `@task`, so a type checker sees them as invoke `Task`s.
- `repo.pull` and `repo.cleanup` act on the whole family by default; `repo.push` and `repo.sync` on this repo. `--scope=all|ai|
  dev_prd|<repo>[,<repo>]` (names are `properties.yml` `repos:` keys, `name` or `org/name`; an unknown name is refused listing the
  valid ones) replaces `--family`. `properties.select_family`. The `/pull` skill and `repos.md` no longer tell people to run
  `invoke repo.pull all`, which never worked (`all` was never an invoke argument).
- `setup.sh`: on macOS with Homebrew, a repo's `Brewfile` is installed with `brew bundle` (idempotent). `setup.ps1`: a repo's
  `configuration.winget` (or `winget.dsc.yaml`) is applied with `winget configure`.

## 2.3.2
**`tests.*` runs cargo with the orchestrator's pinned, repo-local Rust toolchain, and a Rust repo can no longer pass by skipping.**

Why: since 2.3.0 the Rust toolchain lives in the orchestrator's `.rust/` (not on PATH), so `invoke test`, `/test` and `/fix` on a repo with a root `Cargo.toml` found no `cargo`, reported it as skipped and went green. With the product repos moving to a Rust core that would have hidden every Rust failure.

- `tests/common.py` `run()`: for `cargo`, sets `RUSTUP_HOME`, `CARGO_HOME`, `RUSTUP_TOOLCHAIN` (the exact pin) and PATH from the checkout that owns `rust-toolchain.toml` and `.rust/` (found by walking up from the module). No pin or no install: plain `cargo` on PATH as before.
- A missing `cargo` in a repo that has a root `Cargo.toml` is now a failure (`run `invoke setup``), not a skip. Other missing tools still skip.
- No `Cargo.toml` at the root: no Rust gate is enabled at all (unchanged).

## 2.3.0
**Rust is a pinned, repo-local toolchain with `/update` and `/upgrade` support.**

Why: the Owner (2026-11-06) wants one Rust version for the whole family, pinned in the repo and used by CI, owned by
the orchestrator like the Python venv and the `.sdkmanrc` JDK. Product repos never install Rust.

- New `versioning/rust.py` (`/update rust`, `invoke versioning.check --only rust`): compares the exact `channel` in
  `rust-toolchain.toml` with the latest stable in the Rust channel manifest (stdlib `urllib`), holds a release younger
  than 14 days, and rewrites only the pin. Offline is a warning and exit 3, never a failure.
- `/upgrade rust` (`invoke versioning.upgrade --only rust`) installs the exact pin into the repo-local, gitignored
  `.rust/` (`RUSTUP_HOME=.rust/rustup`, `CARGO_HOME=.rust/cargo`), bootstrapping rustup there if missing and
  uninstalling superseded toolchains. It never touches `~/.rustup`, `~/.cargo` or a shell profile.
- `common/toolchains.py` gets a `rust` token (`check:rust`) and `owns_rust()`: a root `rust-toolchain[.toml]` and no
  root `Cargo.toml`. A Cargo workspace (a product repo) is not the owner, so `/update` and `/upgrade` skip it.
- `update` and `upgrade` skills, `versioning.md` and the versioning README name Rust.

Migration for a consuming repo that owns Rust (the orchestrator)
1. Add `rust-toolchain.toml` (exact `channel`, `profile = "minimal"`, components clippy + rustfmt) and gitignore `/.rust/`.
2. `uv run --no-sync invoke ai_toolkit.update`, then in a SEPARATE command `uv run --no-sync invoke ai_toolkit.apply`.
3. Repo-specific bootstrap (`ensure_rust` in `setup.local.sh` / `setup.local.ps1`) stays in the repo.

## 2.2.0
**Sidecar gets `.sidecar/skills/` again, as flat snake_case files.**

Why: the owner wants skills generated for Sidecar like for the other AIs. 2.0.0 made the Sidecar renderer
instructions-only on the assumption that Sidecar reads the canonical skills, but the VS Code extension and
the Mac app read `.sidecar/skills/`, so consumer repos lost their skills there.

- `.sidecar/skills/<snake_case_name>.md`, one flat file per skill (`add_bug.md`, `ship_it.md`,
  `pr_notes.md`), no folders and no `SKILL.md`. Claude and Copilot get `<name>/SKILL.md` folders because
  their runtimes require it; Sidecar reads files directly. The name is the normalised skill name with every
  run of non-`[a-z0-9]` characters turned into `_`.
- Content is the full skill, not a pointer: frontmatter `name` (== file stem), `description`,
  `argument-hint`, explicit `user-invocable` / `disable-model-invocation`, `hints` (the skill's own plus the
  other spellings of the name, e.g. `add-bug`, `add bug`) and `instructions`; then the full body and the
  source-of-truth line. Bundle skills write only their main body; resources are not mirrored (none exist).
- `.sidecar/instructions/` pointer stubs are unchanged. Stale `.sidecar/skills/*` files and the old
  `.sidecar/commands/` stubs are deleted on render.
- `ai_toolkit.check` and `apply` validate `.sidecar/skills/*.md` (`[a-z0-9_]+`, name == file stem,
  description <= 1024). The Copilot hyphen rule does not apply there.

Migration for a consuming repo
1. `uv run --no-sync invoke ai_toolkit.update`
2. In a SEPARATE command: `uv run --no-sync invoke ai_toolkit.apply` (not `upgrade`).
3. Commit the result.

## 2.1.0
**Skill names are normalised to `[a-z0-9-]+`.**

Why: Copilot's Agent Skills runtime silently drops a skill whose name is not lowercase letters, digits
and hyphens or does not equal its folder. The old prompt files allowed underscores, so `/add_bug` worked
before 2.0.0 and quietly stopped loading after the migration (fireball_ai_toolkit#107).

- Renamed `add_bug`, `add_feature`, `add_task` to `add-bug`, `add-feature`, `add-task`; the underscore
  spellings (and "add bug" etc.) stay as `hints:` trigger phrases. References in the backlog skill,
  rules and module README updated. The `!` command bodies are unchanged.
- The generated skill name and folder are always normalised: lowercase, any run of other characters
  (including `_`) becomes `-`, leading/trailing `-` stripped, max 64 chars, name == folder. If the source
  name differed (a repo-local `add_size_chart.md`), the original spelling is added to the skill's hints
  automatically. Two skills that normalise to the same name raise an error. The slash name shown by
  Sidecar, Claude and Copilot is the normalised one.
- `ai_toolkit.check` and `apply` fail with a clear message if any generated skill has a name or folder
  outside `[a-z0-9-]+`, a name different from its folder or longer than 64, or a description over 1024 chars.
- `ai-toolkit migrate-skills` also accepts `migrate_skills`. The invoke task is `ai_toolkit.migrate_skills`;
  the hyphen form works there only when invoke runs with `auto_dash_names: true`.
- `migrate_skills` treats a 1.x pointer-stub skill body (`Use this file as source of truth:
  .github/prompts/<x>.prompt.md`) as empty and merges the command body in (fireball_ai_toolkit#106).

Migration for a consuming repo
1. `uv run --no-sync invoke ai_toolkit.update`
2. In a SEPARATE command: `uv run --no-sync invoke ai_toolkit.apply` (not `upgrade`: one process would render
   with the old code).
3. Rename repo-local underscore skills to hyphens (files under `.<repo>/skills/` and every reference to them),
   then `apply` again.
4. Commit the result.

## 2.0.0
**Skills are the slash commands.** The separate `commands/` layer is gone.

Why: GitHub Copilot in VS Code moved to the Agent Skills runtime (same as Copilot CLI and the Copilot
app). A skill is invoked as `/<name>` or loaded by the AI; `.github/prompts/` is no longer how a slash
command is exposed. Claude Code already works this way.

Breaking changes
- `content/ai/commands/` removed. Each command body now lives in the same-named flat
  `skills/<slug>.md`; `add_bug`, `add_feature`, `add_task` and `pr-notes` became skills of their own.
- Skill frontmatter: `description`, `argument-hint`, `hints`, `instructions`, plus the optional
  `user-invocable` / `ai-invocable` switches (omitted = both true). The `commands:` key is gone.
- Larger skills may be a bundle: `skills/<slug>/SKILL.md` plus resource files.
- Generated output: `.github/skills/<slug>/SKILL.md` and `.claude/skills/<slug>/SKILL.md` carry the full
  text and always write `user-invocable` and `disable-model-invocation` explicitly. `.github/prompts/`,
  `.claude/commands/`, `.sidecar/commands/` and `.sidecar/skills/` are no longer generated and are deleted
  on the next render. Sidecar reads the canonical skills directly.
- `.github/copilot-instructions.md`, `AGENTS.md` and `CLAUDE.md` describe skills instead of prompts/commands.

Migration for a consuming repo
1. `uv run --no-sync invoke ai_toolkit.update`
2. `uv run --no-sync invoke ai_toolkit.migrate_skills --dry-run` (optional preview of the repo-local migration)
3. `uv run --no-sync invoke ai_toolkit.apply` (runs `migrate_skills` first when `.<repo>/commands/` exists, then
   renders). Review the "NOT rewritten" lines it prints and fix those references by hand.
4. Commit the result.

A leftover `commands/` directory is still read for one release with a deprecation warning, then ignored.
