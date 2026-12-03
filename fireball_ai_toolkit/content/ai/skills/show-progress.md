---
description: Use for a live progress bar with a percentage for a long-running task (a ship, a deploy, a test round), read from its log and posted every 5 minutes (or as asked) until it ends. Equivalent to /show-progress.
argument-hint: (none) | <log path> [label] [every <minutes>]
hints:
- show progress
- progress bar
- how far along is it
- live progress
- what percent done
---

The bar comes from `invoke progress.show` in the **fireball_orchestrator** checkout (a sibling of this repo, e.g. `../fireball_orchestrator`; its `tmp/` holds the logs of the tasks it runs). Run it there, with `env -u VIRTUAL_ENV uv run --no-sync`. No orchestrator checkout on this computer: say so and stop.

Easy math, the same for all work: every step of the task is an equal share of the bar, and the step's sections split its share equally (a ship's platform steps, a test matrix's suites, or the step's known sections such as bump's deps check → engine smoke → upgrades → deps test → version → push → deploy dev → sync). Only the last run counts after a `Resume with:` line; `exit 0` is 100%, any other `exit N` shows FAILED.

1. **Pick the log.** The argument when given; otherwise the long task running now in this session (its log); otherwise the newest `tmp/*.log` in the orchestrator. The label is the argument after the path, else the version or task name (e.g. `3.9.0`).
2. **Post one line now:** `invoke progress.show --log <log> --label <label>`, in the reply as a code block:
   ```
   3.9.0 ███░░░░░░░░░░░░░░░░░ 15% · step 1/4 · bump · deps test (4/8) · tests 2/6 · 31 min · 16:47
   ```
3. **Then keep it live:** run `invoke progress.show --log <log> --label <label> --watch 300` (or the interval asked for, e.g. `--watch 120` for every 2 minutes) in the background with a watcher that hands you each new line (Claude Code: the Monitor tool; re-arm it when it expires). Post every line as its own short message in the same code-block form, nothing else, until the task ends. When it ends, post the last line and one line of what's next.
4. Under the first line, say once how the percent is split (a small table: step → its sections) so the Owner can read it.
