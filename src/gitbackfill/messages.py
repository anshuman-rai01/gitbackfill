"""Loading and validation for commit message files."""

from pathlib import Path

from gitbackfill.errors import MessagesError

MAX_MESSAGE_LENGTH = 200


def load_messages(path: Path) -> list[str]:
    """Load commit messages from a UTF-8 text file.

    Strips each line, skips blank lines and comment lines starting with ``#``,
    rejects messages exceeding 200 characters, and raises ``MessagesError`` if the
    file cannot be read or produces zero messages.
    """
    try:
        raw_text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise MessagesError(f"Failed to read messages file '{path}': {exc}") from exc

    messages: list[str] = []
    for line_no, raw_line in enumerate(raw_text.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if len(line) > MAX_MESSAGE_LENGTH:
            raise MessagesError(
                f"Message on line {line_no} in '{path}' exceeds {MAX_MESSAGE_LENGTH} "
                f"characters ({len(line)})"
            )
        messages.append(line)

    if not messages:
        raise MessagesError(f"Messages file '{path}' contains no commit messages")

    return messages
