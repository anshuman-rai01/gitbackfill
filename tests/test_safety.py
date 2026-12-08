"""Fake-based unit tests for pre-flight safety checks."""

from datetime import datetime, timezone
from pathlib import Path

import pytest

from gitbackfill.errors import SafetyError
from gitbackfill.models import PlannedCommit, RunOptions
from gitbackfill.safety import check_preconditions


class FakeGitClient:
    """Hand-written fake GitClient recording call sequence."""

    def __init__(
        self,
        *,
        repo: bool = True,
        clean: bool = True,
        latest: datetime | None = None,
    ) -> None:
        self._repo = repo
        self._clean = clean
        self._latest = latest
        self.calls: list[str] = []

    def is_repo(self) -> bool:
        self.calls.append("is_repo")
        return self._repo

    def is_clean(self) -> bool:
        self.calls.append("is_clean")
        return self._clean

    def latest_commit_date(self) -> datetime | None:
        self.calls.append("latest_commit_date")
        return self._latest

    def commit(self, message: str, when: datetime) -> None:
        raise AssertionError("commit should not be called during safety checks")

    def push(self) -> None:
        raise AssertionError("push should not be called during safety checks")


def _options(tmp_path: Path) -> RunOptions:
    return RunOptions(
        repo_path=tmp_path,
        messages_path=tmp_path / "messages.txt",
        dry_run=False,
        push=False,
        assume_yes=False,
    )


def _sample_plan() -> list[PlannedCommit]:
    tz = timezone.utc
    return [
        PlannedCommit(when=datetime(2024, 1, 10, 12, 0, tzinfo=tz), message="first"),
        PlannedCommit(when=datetime(2024, 1, 11, 12, 0, tzinfo=tz), message="second"),
    ]


def test_fails_when_not_a_repo_and_short_circuits(tmp_path: Path) -> None:
    git = FakeGitClient(repo=False)

    with pytest.raises(SafetyError, match="not a git repository"):
        check_preconditions(_sample_plan(), git, _options(tmp_path))

    assert git.calls == ["is_repo"]


def test_fails_when_working_tree_dirty(tmp_path: Path) -> None:
    git = FakeGitClient(repo=True, clean=False)

    with pytest.raises(SafetyError, match="uncommitted changes"):
        check_preconditions(_sample_plan(), git, _options(tmp_path))

    assert git.calls == ["is_repo", "is_clean"]


def test_passes_for_empty_repo(tmp_path: Path) -> None:
    git = FakeGitClient(repo=True, clean=True, latest=None)

    check_preconditions(_sample_plan(), git, _options(tmp_path))

    assert git.calls == ["is_repo", "is_clean", "latest_commit_date"]


def test_passes_when_latest_commit_is_before_first_planned(tmp_path: Path) -> None:
    latest = datetime(2024, 1, 10, 11, 59, 59, tzinfo=timezone.utc)
    git = FakeGitClient(repo=True, clean=True, latest=latest)

    check_preconditions(_sample_plan(), git, _options(tmp_path))

    assert git.calls == ["is_repo", "is_clean", "latest_commit_date"]


@pytest.mark.parametrize(
    "latest",
    [
        datetime(2024, 1, 10, 12, 0, 0, tzinfo=timezone.utc),  # equal
        datetime(2024, 1, 10, 13, 0, 0, tzinfo=timezone.utc),  # after
    ],
)
def test_fails_when_latest_commit_is_on_or_after_first_planned(
    tmp_path: Path, latest: datetime
) -> None:
    git = FakeGitClient(repo=True, clean=True, latest=latest)

    with pytest.raises(SafetyError, match="on or after"):
        check_preconditions(_sample_plan(), git, _options(tmp_path))


def test_empty_plan_passes_on_clean_repo(tmp_path: Path) -> None:
    git = FakeGitClient(repo=True, clean=True, latest=datetime.now(timezone.utc))

    check_preconditions([], git, _options(tmp_path))

    assert git.calls == ["is_repo", "is_clean"]
