# Contributing to gitbackfill

Thank you for contributing! Please keep these project constraints in mind when making changes:

1. **Runtime dependencies**: Standard library only (`Python 3.10+`). Do not add third-party runtime dependencies.
2. **One-way dependencies**: `schedule.py`, `plan.py`, and `messages.py` must not import `gitops`, `runner`, or `cli`. Nothing may import `cli.py` (except `__main__.py`).
3. **Deterministic scheduling**: Do not add randomization, jitter, or obfuscation logic.
4. **Timezone-aware datetimes**: Reject naive `datetime` objects everywhere.
5. **Safe subprocesses**: Never pass `shell=True` to `subprocess.run`.

## Development Setup

```bash
pip install -e ".[dev]"
ruff check src tests
pytest -v
```

Please ensure both `ruff check src tests` and `pytest -v` pass before opening a pull request.
