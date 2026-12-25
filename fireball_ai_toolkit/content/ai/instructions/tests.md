---
description: "Use when writing, changing or reviewing tests, or after changing any .py/.yml/.yaml/.rs file — lean tests (what earns a test), the 10/10 golden rule, the fix-then-test workflow, and the never-disable-warnings policy."
applyTo: "**"
---
# Testing Instructions
## Golden Rule
**IF YOU CHANGE `.py`, `.yml`, or `.yaml` FILES — YOU MUST GET 10/10 ON TESTS.**

No exceptions. No shortcuts.

## Workflow
```bash
# 1. Auto-fix first (ALWAYS do this before testing)
uv run --no-sync invoke fix

# 2. Run tests
uv run --no-sync invoke test
# Required: 10/10 score, exit code 0
```

## Canonical Commands (Use These Exactly)
```bash
# Full fix + full test
uv run --no-sync invoke fix
uv run --no-sync invoke test

# Targeted
uv run --no-sync invoke tests.style              # every applicable linter/formatter
uv run --no-sync invoke tests.style ruff         # just one (ruff | pylint | yamllint | actionlint | ktlint | detekt | android-lint | rustfmt | clippy | cargo-deny)
uv run --no-sync invoke tests.style --fix        # apply autofixes
uv run --no-sync invoke tests.unit               # every applicable unit runner
uv run --no-sync invoke tests.unit --scope versioning   # pytest marker subset (Rust: a cargo test-name filter)

# Another checkout
uv run --no-sync invoke test --repo ../other_repo
```

Do not run `uv run invoke ...` without `--no-sync`.

`tests.style` / `tests.unit` are **toolchain-aware** — they run only the tools the repo's
toolchains enable (Python repo → ruff/pylint/yamllint/actionlint/pytest; Kotlin/Gradle repo →
ktlint/detekt/android-lint/gradle-unit; Rust/Cargo repo → rustfmt/clippy/cargo-deny/cargo-test). A tool that isn't installed is reported **skipped**, not
failed. All logic is in `modules/fireball_ai_toolkit/tests/`; the tasks are thin wrappers.

## When to Run Tests
Run tests if you modified:
- `*.py` — any Python file (pylint + ruff)
- `*.yml` or `*.yaml` — any YAML file (yamllint)
- `.github/workflows/*.yml` — GitHub Actions (actionlint + yamllint)
- `*.rs`, `Cargo.toml`, `Cargo.lock` — Rust (rustfmt + clippy + cargo-deny + cargo test)

Skip tests for: `*.md`, config files, `*.toml`, `*.json`

## What Gets Tested (whatever the repo's toolchains enable)
- **ruff** / **pylint** — Python lint + format + code quality (Python repo)
- **yamllint** — YAML validation
- **actionlint** — GitHub Actions workflow validation
- **pytest** — the unit suite (must score 10/10)
- **ktlint** / **detekt** / **android-lint** / **gradle-unit** — Kotlin/Gradle repo
- **rustfmt** / **clippy** / **cargo-deny** / **cargo-test** — Rust/Cargo repo (see *Rust repos* below)
- **toolkit drift gate** + **mdfix** — run by `invoke test` in the current repo only

## Rust repos
A repo with a `Cargo.toml` is a Rust repo. Ruff's two jobs are split in Rust: **rustfmt** formats (`ruff format`) and
**clippy** lints (`ruff check`); naming rules are compiler warnings. The standard setup:

- `rust-toolchain.toml` — pinned stable channel with `components = ["clippy", "rustfmt"]`.
- `rustfmt.toml` — `edition`, `max_width = 100`, `use_field_init_shorthand = true`.
- `Cargo.toml` `[workspace.lints]` — `unsafe_code = "deny"` (one FFI crate may allow it), `missing_docs = "warn"`,
  `clippy::all = "warn"` plus the pedantic lints that catch real bugs (`float_cmp`, `needless_pass_by_value`, …);
  every crate takes `[lints] workspace = true`. `clippy.toml` for thresholds.
- `deny.toml` — allowed licences (no GPL/AGPL/LGPL), advisories, bans, sources; a non-default licence is a per-crate
  exception with the owner's decision noted, never a blanket allow.
- Gates: `cargo fmt --all -- --check`, `cargo clippy --workspace --all-targets -- -D warnings`, `cargo deny check`,
  `cargo test --workspace --release` (always release). A repo's own full test task runs the lint gates first.
- CI: a `workflow_dispatch` workflow running the same four steps, kept current even when CI is off.

## Writing Tests: Lean, Useful, No Bloat
**Aim for a few hundred tests that really matter, not thousands.** A test earns its place only
when it can find a real-world failure. The compiler (Rust especially) already checks types, borrows and exhaustive
matches, so tests cover what it cannot. Keep suites light: no suite catches every bug, so do not try to.

**Write a test when it guards real logic against a real input:**
- a file-format round trip through the real reader/writer, ideally on a real sample file;
- an invariant of a real algorithm (a fit, a solve, a merge) checked on real data from the real generator or template;
- a regression for a bug that actually happened, named for it;
- an integration of real components (our code against a shared library's real types, a cross-language bridge, a tool
  descriptor against its handler, an older save read by the newer code).

**Do not write:**
- tests of constants, alphabetical order of a list, array lengths, enum counts, or anything the type system already pins
  (sort once in the builder instead of testing the order);
- serde round trips of hand-made structs, getters, builders, `Default` values;
- mock-data tests that only mirror the code under test (the expected value copied from the implementation);
- a second or third test of the same behaviour with small variations: one test per behaviour, the cases in a table inside it;
- snapshots of wording or layout (titles, tab order, panel lists, error sentences): assert the code or kind, never the sentence;
- tests added "for coverage", or the same logic tested again in a second language (logic is tested once, where it
  lives; thin UI layers test only that they draw and forward).

**Your responsibility when you add or touch a test:** read the existing suite first (grep the module, the neighbouring
files and the crate's `tests/`). Make sure the behaviour is not already covered, that you are not duplicating, and that you
are not adding bloat; if an existing test covers it, strengthen that one. A test you touch leaves better than you found
it: merge near-duplicates into one table-driven test, delete the ones that break these rules, group related tests in one
file or suite instead of scattering them, make them independent so the runner can run them in parallel, and keep them fast
(no sleeps, no network, no per-test heavy setup that can be shared). Do not throw test after test at a problem blindly.
Reviews and PR critics flag test bloat the same way they flag bugs.

## Fix Issues — Never Disable Warnings
```python
# ❌ WRONG — never do this without asking user first
except Exception:  # pylint: disable=broad-exception-caught
    pass

# ✅ CORRECT — catch specific exceptions
except (ValueError, KeyError) as e:
    cli.echo(f"Error: {e}")
```
The same holds in Rust: fix the code a clippy lint points at; never `#[allow(...)]` it or loosen `[workspace.lints]`
without asking the user first.

If an issue is too complex to fix:
1. Try to fix it properly first
2. Ask the user — explain what the linter says and what you've tried
3. Wait for user approval before adding any exclusion
