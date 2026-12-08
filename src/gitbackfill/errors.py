"""Exception hierarchy and CLI exit code mappings for gitbackfill."""


class GitBackfillError(Exception):
    """Base exception for all gitbackfill errors."""

    exit_code: int = 1


class ConfigError(GitBackfillError):
    """Raised when configuration arguments or schedule inputs are invalid."""

    exit_code: int = 2


class MessagesError(GitBackfillError):
    """Raised when the messages file is missing, unreadable, or invalid."""

    exit_code: int = 2


class PlanError(GitBackfillError):
    """Raised when a commit plan cannot be constructed."""

    exit_code: int = 2


class GitError(GitBackfillError):
    """Raised when a git command fails."""

    exit_code: int = 3


class SafetyError(GitBackfillError):
    """Raised when repository pre-flight safety checks fail."""

    exit_code: int = 4
