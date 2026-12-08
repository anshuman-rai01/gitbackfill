"""Module entry point for ``python -m gitbackfill``."""

import sys

from gitbackfill.cli import main

if __name__ == "__main__":
    sys.exit(main())
