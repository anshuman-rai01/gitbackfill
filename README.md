# gitbackfill

`gitbackfill` is a transparent, deterministic Python CLI that creates **real, backdated git commits** with explicit author and committer timestamps inside a past date range, using commit messages read sequentially from a text file.

> See [docs/RESPONSIBLE_USE.md](docs/RESPONSIBLE_USE.md) before using this tool. Backdated commits are not evidence of real engineering work, and anyone inspecting a repository can see its contents and history.

## Features

- **Backdated commits in strict chronological order**: sets both `GIT_AUTHOR_DATE` and `GIT_COMMITTER_DATE` (ISO-8601 with timezone offset) per commit.
- **Deterministic scheduling**: evenly spaces `--per-day` commits at slot midpoints inside `--window` with no randomization, jitter, or artificial noise.
- **Sequential message consumption**: reads one message per line from `--messages` (skipping blanks and `#` comments) without recycling.
- **Dry-run preview**: `--dry-run` displays the exact commit count, timestamps, and messages without touching any files or git state.
- **Safety checks**: refuses to run on non-git directories, dirty working trees, or repositories whose latest commit is on or after the first planned commit.
- **Standard library only at runtime**: requires Python 3.10+ and `git` in `PATH`, with zero third-party runtime dependencies.

## Installation

From the repository root:

```bash
pip install -e .
```

For development and running tests/linting:

```bash
pip install -e ".[dev]"
```

You can invoke the CLI either as `gitbackfill` (when installed) or via `python -m gitbackfill`.

## Quick Start

1. Initialize or select a clean, dedicated local git repository (`user.name` and `user.email` configured).
2. Prepare a UTF-8 messages file (see [examples/messages.txt](examples/messages.txt)).
3. Preview the exact schedule with `--dry-run`:

```bash
python -m gitbackfill \
  --repo /path/to/activity-repo \
  --messages examples/messages.txt \
  --start 2025-01-06 \
  --end 2025-01-10 \
  --weekdays mon-fri \
  --window 10:00-18:00 \
  --per-day 2 \
  --tz UTC \
  --dry-run
```

4. Remove `--dry-run` to create the commits in the repository (appending one line per commit to `LOG.md`):

```bash
python -m gitbackfill \
  --repo /path/to/activity-repo \
  --messages examples/messages.txt \
  --start 2025-01-06 \
  --end 2025-01-10 \
  --weekdays mon-fri \
  --window 10:00-18:00 \
  --per-day 2 \
  --tz UTC
```

## CLI Options

| Flag | Required | Default | Description |
| --- | --- | --- | --- |
| `--repo` | Yes | — | Path to the target git repository |
| `--messages` | Yes | — | Path to UTF-8 commit messages file |
| `--start` | Yes | — | Inclusive start date (`YYYY-MM-DD`, starts at `00:00:00`) |
| `--end` | Yes | — | Inclusive end date (`YYYY-MM-DD`, ends at `23:59:59`, must not be in the future) |
| `--tz` | No | System local timezone | IANA timezone name (e.g. `UTC`, `America/New_York`) |
| `--weekdays` | No | All days | Weekday list or ranges (`mon-fri`, `mon,wed,fri`, `mon-wed,fri`) |
| `--window` | No | `10:00-18:00` | Daily commit time window (`HH:MM-HH:MM`) |
| `--per-day` | No | `1` | Commits per active day (`>= 1`) |
| `--dry-run` | No | `false` | Print summary and full commit plan without modifying the repo |
| `--push` | No | `false` | Run plain `git push` after all commits complete |
| `--yes` | No | `false` | Skip interactive confirmation when creating more than 100 commits |

## Exit Codes

- `0`: Success (including `--dry-run`)
- `1`: Aborted at interactive confirmation prompt
- `2`: Invalid configuration, messages file error, or insufficient messages (`ConfigError`, `MessagesError`, `PlanError`)
- `3`: Git command failure (`GitError`)
- `4`: Pre-flight safety check failure (`SafetyError`)

## Unverified assumptions, check GitHub docs

`gitbackfill` only invokes local `git` commands and makes no claims about how GitHub or any other hosting provider indexes commits for contribution graphs. Before pushing backdated commits to a hosted profile, verify the official GitHub documentation for:

- **Email matching**: whether commit author emails must match a verified email on your GitHub account.
- **Default branch rules**: whether commits must land on the repository's default branch (or `gh-pages`) to be counted.
- **Forks**: whether commits in forked repositories are excluded unless merged upstream.
- **Timezone bucketing**: how GitHub buckets commit timestamps with timezone offsets into calendar days on the contribution graph.

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Responsible Use](docs/RESPONSIBLE_USE.md)
- [Contributing](CONTRIBUTING.md)
- [License](LICENSE)
