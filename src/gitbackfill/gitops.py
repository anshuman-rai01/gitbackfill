"""Git client abstraction and subprocess-based implementation."""

import os
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Protocol

from gitbackfill.errors import GitError


class GitClient(Protocol):
    """Protocol for git repository operations used by safety checks and runner."""

    def is_repo(self) -> bool:
        """Return True if the target path is inside a non-bare git working tree."""
        ...

    def is_clean(self) -> bool:
        """Return True if the working tree has no modified or untracked files."""
        ...

    def latest_commit_date(self) -> datetime | None:
        """Return the author timestamp of HEAD, or None if the repository has no commits."""
        ...

    def commit(self, message: str, when: datetime) -> None:
        """Stage all changes and create a commit with explicit author/committer dates."""
        ...

    def push(self) -> None:
        """Push commits to the configured remote without forcing."""
        ...


class SubprocessGitClient:
    """GitClient implementation backed by ``subprocess.run`` without shell invocation."""

    def __init__(self, repo_path: Path) -> None:
        self.repo_path = repo_path

    def _run_git(
        self,
        args: list[str],
        *,
        input_text: str | None = None,
        extra_env: dict[str, str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        env: dict[str, str] | None = None
        if extra_env is not None:
            env = os.environ.copy()
            env.update(extra_env)

        try:
            return subprocess.run(
                ["git", *args],
                cwd=self.repo_path,
                input=input_text,
                env=env,
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
        except OSError as exc:
            raise GitError(f"Failed to execute git {' '.join(args)}: {exc}") from exc

    def _format_failure(self, args: list[str], proc: subprocess.CompletedProcess[str]) -> str:
        detail = proc.stderr.strip() or proc.stdout.strip() or f"exit code {proc.returncode}"
        return f"git {' '.join(args)} failed (exit {proc.returncode}): {detail}"

    def is_repo(self) -> bool:
        """Return True if ``self.repo_path`` is an existing git working tree."""
        if not self.repo_path.is_dir():
            return False
        proc = self._run_git(["rev-parse", "--is-inside-work-tree"])
        return proc.returncode == 0 and proc.stdout.strip() == "true"

    def is_clean(self) -> bool:
        """Return True if ``git status --porcelain`` produces no output."""
        proc = self._run_git(["status", "--porcelain"])
        if proc.returncode != 0:
            raise GitError(self._format_failure(["status", "--porcelain"], proc))
        return proc.stdout.strip() == ""

    def latest_commit_date(self) -> datetime | None:
        """Return the latest commit author date, or None when HEAD has no commits yet."""
        proc = self._run_git(["log", "-1", "--format=%aI"])
        if proc.returncode != 0:
            # Distinguish an empty repo (unborn HEAD) from genuine git errors.
            if self.is_repo():
                head_check = self._run_git(["rev-parse", "--verify", "--quiet", "HEAD"])
                if head_check.returncode == 1 and not head_check.stderr.strip():
                    return None
            raise GitError(self._format_failure(["log", "-1", "--format=%aI"], proc))

        raw_date = proc.stdout.strip()
        if not raw_date:
            return None

        # Python 3.10's datetime.fromisoformat does not accept a trailing 'Z' (Git %aI uses 'Z'
        # for UTC on some platforms/versions).
        normalized_date = f"{raw_date[:-1]}+00:00" if raw_date.endswith(("Z", "z")) else raw_date
        try:
            parsed = datetime.fromisoformat(normalized_date)
        except ValueError as exc:
            raise GitError(f"Unable to parse git commit date '{raw_date}': {exc}") from exc

        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise GitError(f"Git returned naive commit timestamp '{raw_date}'")
        return parsed

    def commit(self, message: str, when: datetime) -> None:
        """Stage all changes and commit with ``GIT_AUTHOR_DATE`` and ``GIT_COMMITTER_DATE``."""
        if when.tzinfo is None or when.utcoffset() is None:
            raise ValueError("when must be timezone-aware")

        add_proc = self._run_git(["add", "-A"])
        if add_proc.returncode != 0:
            raise GitError(self._format_failure(["add", "-A"], add_proc))

        iso_when = when.isoformat()
        commit_proc = self._run_git(
            ["commit", "-F", "-"],
            input_text=message,
            extra_env={
                "GIT_AUTHOR_DATE": iso_when,
                "GIT_COMMITTER_DATE": iso_when,
            },
        )
        if commit_proc.returncode != 0:
            raise GitError(self._format_failure(["commit", "-F", "-"], commit_proc))

    def push(self) -> None:
        """Push commits to the remote with plain ``git push``."""
        proc = self._run_git(["push"])
        if proc.returncode != 0:
            raise GitError(self._format_failure(["push"], proc))
