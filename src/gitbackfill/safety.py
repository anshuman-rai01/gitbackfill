"""Pre-flight repository safety checks."""

from collections.abc import Sequence

from gitbackfill.errors import SafetyError
from gitbackfill.gitops import GitClient
from gitbackfill.models import PlannedCommit, RunOptions


def check_preconditions(
    plan: Sequence[PlannedCommit],
    git: GitClient,
    options: RunOptions,
) -> None:
    """Verify repository state and chronological ordering before executing a plan.

    Raises ``SafetyError`` if:
    - ``options.repo_path`` is not a git working tree,
    - the working tree has uncommitted or untracked changes, or
    - the latest existing commit date is on or after the first planned commit.
    """
    if not git.is_repo():
        raise SafetyError(f"Target path is not a git repository: '{options.repo_path}'")

    if not git.is_clean():
        raise SafetyError(
            f"Repository '{options.repo_path}' has uncommitted changes; working tree must be clean"
        )

    if not plan:
        return

    latest = git.latest_commit_date()
    if latest is not None:
        if latest.tzinfo is None or latest.utcoffset() is None:
            raise SafetyError("Existing repository commit timestamp is naive")
        first_planned = plan[0].when
        if latest >= first_planned:
            raise SafetyError(
                f"Latest existing commit ({latest.isoformat()}) is on or after "
                f"the first planned commit ({first_planned.isoformat()})"
            )
