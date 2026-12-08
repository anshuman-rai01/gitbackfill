"""Unit tests for commit messages loading and validation."""

from pathlib import Path

import pytest

from gitbackfill.errors import MessagesError
from gitbackfill.messages import load_messages


def test_load_messages_strips_and_skips_blanks_and_comments(tmp_path: Path) -> None:
    msg_file = tmp_path / "messages.txt"
    msg_file.write_text(
        "\n"
        "   \n"
        "# header comment\n"
        "  # indented comment\n"
        "  first commit  \n"
        "\tsecond commit\t\n"
        "# inline note\n"
        "third commit # keep trailing hash\n",
        encoding="utf-8",
    )

    assert load_messages(msg_file) == [
        "first commit",
        "second commit",
        "third commit # keep trailing hash",
    ]


def test_load_messages_accepts_exact_200_chars(tmp_path: Path) -> None:
    msg_file = tmp_path / "messages.txt"
    msg_200 = "a" * 200
    msg_file.write_text(f"{msg_200}\n", encoding="utf-8")

    assert load_messages(msg_file) == [msg_200]


def test_load_messages_rejects_over_200_chars(tmp_path: Path) -> None:
    msg_file = tmp_path / "messages.txt"
    msg_file.write_text("ok\n" + ("x" * 201) + "\n", encoding="utf-8")

    with pytest.raises(MessagesError, match="line 2.*200"):
        load_messages(msg_file)


def test_load_messages_rejects_missing_file(tmp_path: Path) -> None:
    missing = tmp_path / "does_not_exist.txt"

    with pytest.raises(MessagesError, match="Failed to read"):
        load_messages(missing)


def test_load_messages_rejects_directory(tmp_path: Path) -> None:
    with pytest.raises(MessagesError, match="Failed to read"):
        load_messages(tmp_path)


def test_load_messages_rejects_invalid_utf8(tmp_path: Path) -> None:
    bad_file = tmp_path / "bad.txt"
    bad_file.write_bytes(b"\xff\xfe\xfd")

    with pytest.raises(MessagesError, match="Failed to read"):
        load_messages(bad_file)


def test_load_messages_rejects_empty_or_comments_only(tmp_path: Path) -> None:
    empty_file = tmp_path / "empty.txt"
    empty_file.write_text("   \n\n# only comments\n", encoding="utf-8")

    with pytest.raises(MessagesError, match="no commit messages"):
        load_messages(empty_file)
