---
description: "Use when working with the modules/fireball_ai_toolkit/versioning/ package — bumping the repo's VERSION file for releases, or checking/updating dependency version locks, GitHub Actions action-ref pins, .sdkmanrc toolchain pins, and the pinned Rust toolchain."
applyTo: "modules/fireball_ai_toolkit/versioning/**"
---
# Versioning Instructions
Everything lives under one namespace: **`versioning.*`** (short alias **`ver.*`** — `ver.check`
== `versioning.check`). The old names (`ver.libs`, `ver.update`, `ver.project_bump_*`, top-level
`upgrade`, `upgrade.python`) no longer exist.

## Project VERSION Bumps (`project.py`) — `versioning.bump`
The root `VERSION` file is the **single source of truth** for this repo's version — plain
`Major.Minor.Patch`, no build suffix, on `development` and `main`. `pyproject.toml` reads it via
`[tool.setuptools.dynamic]` (`version = { file = "VERSION" }`); never hand-write a `version =` in
`[project]`.

**Scheme (family-wide):**
- **Every merge to `development`** → `versioning.bump patch` (`0.2.0` → `0.2.1`). Automatic in
  dev→`main` CI repos (`version.yml`); a manual step elsewhere.
- **A release** just promotes `development` → `main` and tags the current `VERSION`. Force a
  milestone with the release workflow's `bump` input → `versioning.bump minor` / `major`.
- **`VERSION` never carries a suffix.** Build numbers are a separate counter (below).

```sh
uv run --no-sync invoke versioning.bump patch      # every merge to development
uv run --no-sync invoke versioning.bump minor      # milestone release
uv run --no-sync invoke versioning.bump major      # major release
```
All three only rewrite `VERSION` — no commit, branch, push, tag, or workflow trigger. `project.py`
has its **own** `get_repo_root()` keyed on `pyproject.toml` + `VERSION` — **not**
`setup.properties.get_repo_root()`, which searches for the git-ignored `properties.yml` (absent in
CI, where `version.yml` / `release.yml` run this). Both honour `$SIDECAR_REPO_ROOT`, so a routed
command bumps the repo it targets.

## Build Numbers (apps)
An app that ships builds (a store, an installer, a package or an update feed) has a build number `N` beside `VERSION`.
`VERSION` stays `X.Y.Z`; libraries, web deploys and servers have no `N`.

- **One counter per app, shared by every platform, that never resets.** Each ship takes the next number and tags the shipped
  commit `build-<N>`, so a number always names one commit. A tag never moves.
- A change that hits every platform bumps `X.Y.Z`, and they all get one new `N`. A one-platform fix keeps `X.Y.Z`, takes the
  next `N` and ships only that platform; the others keep their number (gaps are normal).
- Start above the highest number any store or feed has seen: a store never takes a lower one.

| Where | Build 161 of 3.6.0 |
|---|---|
| People (About, `--version`, release notes) | `3.6.0 (161)` |
| Package managers, Windows file and assembly versions | `3.6.0.161` |
| Apple | `CFBundleShortVersionString` `3.6.0`, `CFBundleVersion` `161` |
| Android | `versionName` `3.6.0`, `versionCode` `161` |

Never `3.6.0-161` (a SemVer pre-release: sorts *before* `3.6.0`). `3.6.0+161` is build metadata, which most version
comparisons ignore: use it only where a tool takes exactly three parts, and make the updater compare `N` itself.

## When a New Version May Be Adopted (the age rule)
One rule for every dependency, toolchain, runtime and SDK in the family. Nothing is adopted on release day.

| Release | May be adopted when |
|---|---|
| Patch or minor (`1.4.2` → `1.4.3`, `1.5.0`) | it is **48 h** old |
| New Python minor (`3.15.0`) | its **x.y.1** is out |
| New major (`10.x` → `11.x`) | its **x.0.0 is 30 days old AND at least one patch** (`x.0.1`, or a later `x.y`) is out and 48 h old |
| Toolchain pin (Rust `rust-toolchain.toml`) | the release is **14 days** old |
| Prerelease (`rc`, `beta`, `preview`) | only when already on a prerelease |

- `libs.pick_version` enforces the library rows (`COOLDOWN` 48 h, `MAJOR_SOAK` 30 days, the first-patch check); `uv sync --upgrade`
  runs with `--exclude-newer` at now − 48 h so transitive packages obey it too. The `rust` check holds a release younger than 14 days.
- No check covers it yet (.NET SDK/runtime, Microsoft.* NuGet packages, Docker base images, Xcode, Android SDK): apply the rule by
  hand from the vendor's release dates. Example: .NET 11.0.0 shipped 2026-11-10 and 11.0.1 shipped 2026-12-08, so .NET 11 was
  allowed from 2026-12-10 (30 days, patch out) and the family moved `net10.0` → `net11.0` on 2026-12-23.
- Allowed means **move**: once a new major clears the rule, every repo on the old major gets a bug to move, and the shared base
  (Kit, then the apps) moves first.

## Version Checks (`check.py` → `libs.py`, `python.py`, `workflows.py`, `sdkman.py`, `rust.py`)
`versioning.check` is **toolchain-aware**: with no sub-arg it runs only the checks the repo's
toolchains enable (via `modules/fireball_ai_toolkit/common/toolchains.py`) — a Python library gets `libs` +
`python`, a repo with `.github/workflows/` gets `workflows`, a repo with a `.sdkmanrc` gets
`sdkman`, and the repo that **owns the Rust pin** (a `rust-toolchain.toml`, no root `Cargo.toml`) gets `rust`. Name
one to force just it. Each sub-check runs as its own subprocess; one exiting `3`
("nothing to do", including "no pyproject.toml") never stops the others.

- `libs` — `pyproject.toml` `[project.dependencies]` vs latest releases (`uv pip list --outdated`)
- `python` — pinned Python vs latest stable 3.x; rewrites config references (does not install)
- `workflows` — `.github/workflows/*.yml` `uses: owner/repo@vN` vs latest major tag on GitHub
- `sdkman` — `.sdkmanrc` toolchain pins vs `sdk list`; rewrites `.sdkmanrc` + the Gradle wrapper
- `rust` — `rust-toolchain.toml` exact pin vs the latest stable in `static.rust-lang.org/dist/channel-rust-stable.toml`
  (a release younger than 14 days is held; offline = warning, exit 3); rewrites the `channel` pin, does not install
- `cdk` — only where the repo defines it (the orchestrator's `invoke versioning.check`): the `properties.yml` `binary_versions.cdk` pin vs npm

```sh
uv run --no-sync invoke versioning.check                 # every applicable check
uv run --no-sync invoke versioning.check --only libs            # just one
uv run --no-sync invoke versioning.check --repo ../app   # against another checkout
uv run --no-sync invoke versioning.check --dry-run       # preview only
uv run --no-sync invoke versioning.check --yes           # skip prompts
uv run --no-sync invoke update                           # top-level alias for versioning.check
```
(`invoke` needs `--only <sub>` — an invoke positional can't be optional. The slash commands take
it bare: `/update libs`, via `versioning/route.py`.)

## Installs (`upgrade.py`) — `versioning.upgrade`
`check` rewrites the locks/pins; `upgrade` does the actual installs — the **binaries** (uv,
Python; the orchestrator fork adds cdk) **and** the libs (`uv sync --upgrade`) + the `.sdkmanrc`
toolchain, and the pinned Rust toolchain.
```sh
uv run --no-sync invoke versioning.upgrade               # every applicable install (+ refresh uv)
uv run --no-sync invoke versioning.upgrade --only uv            # just the uv binary (brew / uv self update)
uv run --no-sync invoke versioning.upgrade --only python        # just Python + .venv rebuild
uv run --no-sync invoke versioning.upgrade --only libs          # just `uv sync --upgrade`
uv run --no-sync invoke versioning.upgrade --only sdkman        # just `sdk env install`
uv run --no-sync invoke versioning.upgrade --only rust          # just the pinned Rust into .rust/
uv run --no-sync invoke versioning.upgrade --only cdk           # orchestrator only: CDK CLI at the pin (brew-managed cdk → `brew upgrade aws-cdk`, else npm)
uv run --no-sync invoke versioning.upgrade --sync        # `uv sync --upgrade`, no version check
uv run --no-sync invoke upgrade                          # top-level alias
```
The `uv` binary is **unpinned** (always latest) — so `check` never touches it; only `upgrade`
refreshes it.
`sdk env install` is self-repairing. On Apple Silicon it runs under `arch -arm64` and first flips SDKMAN's
`sdkman_rosetta2_compatible=true` (its default, which makes it fetch x86_64 JDKs that die with "Bad CPU type in
executable") to `false`. An installed pin that cannot execute (`<candidate>/bin/java -version`) is removed and
reinstalled natively; if it still cannot run, or a pin fails to install (e.g. SDKMAN's corrupt archive), it is
appended to `.sdkmanrc` as `# sdkman-skip: <candidate> <id>  # <reason>`, re-pinned to the next newest release and
retried once.
`setup.sh` / `setup.ps1` read the Python pin from `.python-version` (the file `/update python` rewrites), so a
`.venv` rebuild always lands on the pinned Python and `ai_toolkit.apply` can never revert it.
**Slash commands run the repo's own tasks:** `versioning/route.py` runs `invoke versioning.<verb>`
when the current repo defines it (so repo extras like `cdk` are included), else the shared module.
`/update [<repo>] [sub-check]` walks through applying the checks; `/upgrade [<repo>] [toolchain]`
runs the installs. Both take a leading `[<repo>]` or `--repo <name|path>`.

## `--repo` targeting
`versioning.check` / `.upgrade` take `--repo <name|path>` — a `properties.yml` family-repo name
(fireball_orchestrator only) or a path to any git checkout. The work runs as a fresh subprocess in
that checkout (`modules/fireball_ai_toolkit/common/target_repo.py`). A check that's meaningless for the target
(e.g. `python` for a Kotlin app) self-skips with a note. `versioning.bump` takes only a path (a
bump is repo-local by definition) and is never given `--repo` in CI.

## Module Conventions
Same as `.fireball_ai_toolkit/instructions/modules.md` / `python.md`. See
`modules/fireball_ai_toolkit/versioning/README.md` for per-file data-flow.
