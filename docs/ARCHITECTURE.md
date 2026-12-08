# Architecture

`gitbackfill` is organized around single-responsibility modules with strictly downward dependencies and dependency injection at the execution boundary.

## Module Layout

| Module | Responsibility | Side Effects / I/O |
| --- | --- | --- |
| `models.py` | Frozen dataclasses (`ScheduleSpec`, `RunOptions`, `PlannedCommit`) and tz-awareness invariants | None |
| `errors.py` | `GitBackfillError` hierarchy and exit codes | None |
| `schedule.py` | Pure deterministic schedule calculation (`build_schedule`) | None |
| `plan.py` | Pure pairing of timestamps and messages (`build_plan`) | None |
| `messages.py` | Reads and validates UTF-8 message files (`load_messages`) | Reads messages file |
| `config.py` | Parses CLI flags into `(ScheduleSpec, RunOptions)` (`parse_args`) | Reads local timezone if `--tz` omitted |
| `content.py` | `ContentStrategy` protocol and `LogFileStrategy` (`LOG.md` appender) | Appends to repo file |
| `gitops.py` | `GitClient` protocol and `SubprocessGitClient` (`subprocess.run` without `shell=True`) | Runs `git` subprocesses |
| `safety.py` | Pre-flight repository checks (`check_preconditions`) | Queries `GitClient` |
| `runner.py` | Executes a commit plan with injected `GitClient` and `ContentStrategy` | Orchestrates commits |
| `cli.py` | CLI wiring, output formatting, confirmation prompt, and exit code mapping | Terminal I/O |
| `__main__.py` | `python -m gitbackfill` entry point | Invokes `cli.main()` |

## Dependency Direction

Dependencies flow strictly downward:

```text
cli.py
 ├── config.py   ──▶ models.py, errors.py
 ├── messages.py ──▶ errors.py
 ├── schedule.py ──▶ models.py
 ├── plan.py     ──▶ models.py, errors.py
 ├── safety.py   ──▶ gitops.py, models.py, errors.py
 ├── runner.py   ──▶ gitops.py, content.py, models.py
 ├── content.py  ──▶ models.py
 └── gitops.py   ──▶ errors.py
```

Key architectural rules:
- `schedule.py`, `plan.py`, and `messages.py` never import `gitops`, `runner`, or `cli`.
- Nothing in the package imports `cli.py` (except `__main__.py`).
- `runner.py` accepts `GitClient` and `ContentStrategy` protocols as arguments and never instantiates concrete implementations.

## Execution Pipeline

1. `parse_args()` validates CLI arguments and builds `(ScheduleSpec, RunOptions)`.
2. `load_messages()` reads and validates the commit messages file.
3. `build_schedule()` computes strictly ascending, timezone-aware `datetime` values.
4. `build_plan()` pairs scheduled dates with messages in order without recycling.
5. `cli.py` prints a summary and, if `--dry-run` is set, prints the full plan and exits `0`.
6. `check_preconditions()` ensures the target is a clean git repo whose latest commit is strictly older than the first planned commit.
7. If more than 100 commits are planned without `--yes`, `cli.py` prompts for confirmation.
8. `runner.execute()` calls `content.apply()` then `git.commit()` for each item, stopping immediately on error.
9. If `--push` is set, `cli.py` runs `git.push()` (plain `git push`, never `--force`).

## Exit Codes

| Exit Code | Meaning |
| --- | --- |
| `0` | Success (including `--dry-run`) |
| `1` | User declined confirmation prompt |
| `2` | `ConfigError`, `MessagesError`, or `PlanError` |
| `3` | `GitError` |
| `4` | `SafetyError` |
