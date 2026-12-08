"""Command-line interface entry point, output formatting, and exit code mapping."""

import sys
from collections.abc import Sequence

from gitbackfill.config import parse_args
from gitbackfill.content import LogFileStrategy
from gitbackfill.errors import (
    ConfigError,
    GitBackfillError,
    GitError,
    MessagesError,
    PlanError,
    SafetyError,
)
from gitbackfill.gitops import SubprocessGitClient
from gitbackfill.messages import load_messages
from gitbackfill.models import PlannedCommit
from gitbackfill.plan import build_plan
from gitbackfill.runner import execute
from gitbackfill.safety import check_preconditions
from gitbackfill.schedule import build_schedule

_EXIT_CODES: dict[type[GitBackfillError], int] = {
    ConfigError: 2,
    MessagesError: 2,
    PlanError: 2,
    GitError: 3,
    SafetyError: 4,
}

_CONFIRMATION_THRESHOLD = 100


def _print_summary(plan: list[PlannedCommit]) -> None:
    count = len(plan)
    print(f"Planned commits: {count}")
    if count > 0:
        print(f"First commit:    {plan[0].when.isoformat()}")
        print(f"Last commit:     {plan[-1].when.isoformat()}")


def _print_dry_run_plan(plan: list[PlannedCommit]) -> None:
    if not plan:
        print("Dry run: no commits scheduled.")
        return
    print("\nDry run plan:")
    for index, item in enumerate(plan, start=1):
        print(f"  {index:>4}. {item.when.isoformat()}  {item.message}")


def _confirm_execution(count: int) -> bool:
    try:
        answer = input(
            f"About to create {count} commits. Continue? [y/N]: "
        )
    except EOFError:
        return False
    return answer.strip().lower() in {"y", "yes"}


def main(argv: Sequence[str] | None = None) -> int:
    """Run the gitbackfill CLI pipeline and return an exit status code."""
    try:
        spec, options = parse_args(argv)
        messages = load_messages(options.messages_path)
        dates = build_schedule(spec)
        plan = build_plan(dates, messages)

        _print_summary(plan)

        if options.dry_run:
            _print_dry_run_plan(plan)
            return 0

        git = SubprocessGitClient(options.repo_path)
        check_preconditions(plan, git, options)

        if not plan:
            print("No commits scheduled; nothing to do.")
            return 0

        if (
            len(plan) > _CONFIRMATION_THRESHOLD
            and not options.assume_yes
            and not _confirm_execution(len(plan))
        ):
            print("Aborted by user.", file=sys.stderr)
            return 1

        content = LogFileStrategy()

        def on_progress(current: int, total: int) -> None:
            print(f"[{current}/{total}] Committed: {plan[current - 1].when.isoformat()}")

        execute(plan, git, content, options.repo_path, on_progress=on_progress)

        if options.push:
            print("Pushing commits to remote...")
            git.push()

        print(f"Done. Created {len(plan)} commit(s).")
        return 0
    except GitBackfillError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return _EXIT_CODES.get(type(exc), exc.exit_code)
