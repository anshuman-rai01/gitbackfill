"""Integration tests exercising the real git CLI on a temporary repository."""

import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest

from gitbackfill.config import parse_args
from gitbackfill.content import LogFileStrategy
from gitbackfill.errors import GitError, SafetyError
from gitbackfill.gitops import SubprocessGitClient
from gitbackfill.messages import load_messages
from gitbackfill.plan import build_plan
from gitbackfill.runner import execute
from gitbackfill.safety import check_preconditions
from gitbackfill.schedule import build_schedule

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")


def _parse_iso_datetime(value: str) -> datetime:
    # Python 3.10 fromisoformat does not support trailing 'Z'.
    normalized = f"{value[:-1]}+00:00" if value.endswith(("Z", "z")) else value
    return datetime.fromisoformat(normalized)


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return proc.stdout


def _init_repo(repo: Path) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init")
    _git(repo, "config", "user.name", "Test Student")
    _git(repo, "config", "user.email", "student@example.com")


def test_full_pipeline_creates_chronological_commits(tmp_path: Path) -> None:
    repo = tmp_path / "activity-repo"
    _init_repo(repo)

    messages_file = tmp_path / "messages.txt"
    messages_file.write_text(
        "# Sample backlog\n"
        "init project notes\n"
        "add parser module\n"
        "write unit tests\n"
        "extra unused message\n",
        encoding="utf-8",
    )

    fixed_now = datetime(2025, 2, 1, 12, 0, tzinfo=timezone.utc)
    spec, options = parse_args(
        [
            "--repo",
            str(repo),
            "--messages",
            str(messages_file),
            "--start",
            "2025-01-01",
            "--end",
            "2025-01-03",
            "--tz",
            "UTC",
            "--per-day",
            "1",
        ],
        now=fixed_now,
    )

    messages = load_messages(options.messages_path)
    dates = build_schedule(spec)
    plan = build_plan(dates, messages)

    git = SubprocessGitClient(options.repo_path)
    check_preconditions(plan, git, options)
    execute(plan, git, LogFileStrategy(), options.repo_path)

    raw_dates = _git(repo, "log", "--reverse", "--format=%aI").splitlines()
    raw_committer_dates = _git(repo, "log", "--reverse", "--format=%cI").splitlines()
    raw_subjects = _git(repo, "log", "--reverse", "--format=%s").splitlines()

    assert len(raw_dates) == 3
    parsed_dates = [_parse_iso_datetime(d) for d in raw_dates]
    assert all(parsed_dates[i] < parsed_dates[i + 1] for i in range(len(parsed_dates) - 1))
    assert parsed_dates == [commit.when for commit in plan]
    assert [_parse_iso_datetime(d) for d in raw_committer_dates] == [c.when for c in plan]
    assert raw_subjects == ["init project notes", "add parser module", "write unit tests"]

    log_lines = (repo / "LOG.md").read_text(encoding="utf-8").splitlines()
    assert len(log_lines) == 3
    assert log_lines[0] == "2025-01-01T14:00:00+00:00 init project notes"

    # Re-running with an overlapping date must fail safety check.
    with pytest.raises(SafetyError, match="on or after"):
        check_preconditions(plan, git, options)

    # Dirty working tree must fail safety check.
    (repo / "scratch.txt").write_text("untracked", encoding="utf-8")
    with pytest.raises(SafetyError, match="uncommitted changes"):
        check_preconditions(plan, git, options)


def test_gitops_push_without_remote_raises_git_error(tmp_path: Path) -> None:
    repo = tmp_path / "no-remote-repo"
    _init_repo(repo)
    git = SubprocessGitClient(repo)

    assert git.is_repo() is True
    assert git.is_clean() is True
    assert git.latest_commit_date() is None

    with pytest.raises(GitError, match="git push failed"):
        git.push()
