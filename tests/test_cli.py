"""CLI wiring and exit-code tests."""

import shutil
import subprocess
from pathlib import Path

import pytest

from gitbackfill.cli import main


def _init_repo(repo: Path) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
    subprocess.run(
        ["git", "config", "user.name", "Test"],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"],
        cwd=repo,
        check=True,
        capture_output=True,
    )


def test_cli_config_error_exits_2(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["--repo", "/tmp/r"])
    captured = capsys.readouterr()
    assert code == 2
    assert "Error:" in captured.err


def test_cli_messages_error_exits_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main([
        "--repo",
        str(tmp_path),
        "--messages",
        str(tmp_path / "missing.txt"),
        "--start",
        "2024-01-01",
        "--end",
        "2024-01-02",
    ])
    captured = capsys.readouterr()
    assert code == 2
    assert "Error:" in captured.err


def test_cli_plan_error_exits_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    msg_file = tmp_path / "messages.txt"
    msg_file.write_text("only one\n", encoding="utf-8")

    code = main([
        "--repo",
        str(tmp_path),
        "--messages",
        str(msg_file),
        "--start",
        "2024-01-01",
        "--end",
        "2024-01-03",
        "--tz",
        "UTC",
    ])
    captured = capsys.readouterr()
    assert code == 2
    assert "3" in captured.err and "1" in captured.err


def test_cli_dry_run_does_not_require_git_repo_and_exits_0(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    msg_file = tmp_path / "messages.txt"
    msg_file.write_text("alpha\nbeta\n", encoding="utf-8")

    code = main([
        "--repo",
        str(tmp_path / "nonexistent-repo"),
        "--messages",
        str(msg_file),
        "--start",
        "2024-01-01",
        "--end",
        "2024-01-02",
        "--tz",
        "UTC",
        "--dry-run",
    ])
    captured = capsys.readouterr()
    assert code == 0
    assert "Planned commits: 2" in captured.out
    assert "2024-01-01T14:00:00+00:00  alpha" in captured.out
    assert "2024-01-02T14:00:00+00:00  beta" in captured.out


def test_cli_safety_error_exits_4(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    msg_file = tmp_path / "messages.txt"
    msg_file.write_text("alpha\n", encoding="utf-8")

    code = main([
        "--repo",
        str(tmp_path / "not-a-repo"),
        "--messages",
        str(msg_file),
        "--start",
        "2024-01-01",
        "--end",
        "2024-01-01",
        "--tz",
        "UTC",
    ])
    captured = capsys.readouterr()
    assert code == 4
    assert "Error:" in captured.err


@pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")
def test_cli_confirmation_prompt_aborts_over_100_without_yes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    repo = tmp_path / "bulk-repo"
    _init_repo(repo)
    msg_file = tmp_path / "messages.txt"
    msg_file.write_text("\n".join(f"commit {i}" for i in range(105)), encoding="utf-8")

    monkeypatch.setattr("builtins.input", lambda _prompt: "n")
    code = main([
        "--repo",
        str(repo),
        "--messages",
        str(msg_file),
        "--start",
        "2024-01-01",
        "--end",
        "2024-04-14",
        "--tz",
        "UTC",
    ])
    captured = capsys.readouterr()
    assert code == 1
    assert "Aborted by user." in captured.err


@pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")
def test_cli_push_error_exits_3(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = tmp_path / "push-repo"
    _init_repo(repo)
    msg_file = tmp_path / "messages.txt"
    msg_file.write_text("init log\n", encoding="utf-8")

    code = main([
        "--repo",
        str(repo),
        "--messages",
        str(msg_file),
        "--start",
        "2024-01-01",
        "--end",
        "2024-01-01",
        "--tz",
        "UTC",
        "--push",
    ])
    captured = capsys.readouterr()
    assert code == 3
    assert "Error:" in captured.err
