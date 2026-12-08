"""Commit plan execution engine using injected GitClient and ContentStrategy."""

from collections.abc import Callable, Sequence
from pathlib import Path

from gitbackfill.content import ContentStrategy
from gitbackfill.gitops import GitClient
from gitbackfill.models import PlannedCommit


def execute(
    plan: Sequence[PlannedCommit],
    git: GitClient,
    content: ContentStrategy,
    repo: Path,
    on_progress: Callable[[int, int], None] | None = None,
) -> None:
    """Execute each planned commit in order using injected dependencies.

    For each commit, calls ``content.apply(repo, commit)``, then
    ``git.commit(commit.message, commit.when)``, and finally ``on_progress(i, total)``
    with 1-based index ``i`` if provided. Any exception propagates immediately.
    """
    total = len(plan)
    for index, planned in enumerate(plan, start=1):
        content.apply(repo, planned)
        git.commit(planned.message, planned.when)
        if on_progress is not None:
            on_progress(index, total)
