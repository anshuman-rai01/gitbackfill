# Responsible Use

`gitbackfill` creates **real, backdated git commits** with explicit `GIT_AUTHOR_DATE` and `GIT_COMMITTER_DATE` timestamps in strict chronological order. It is a transparent developer utility, not an obfuscation tool.

## Legitimate Uses

- **History migration**: Replaying dated log entries or milestones when importing an external journal or archive into git.
- **Practice and demo repositories**: Populating a dedicated sandbox repository with deterministic historical timestamps to test git tooling, log parsers, or CI scripts.
- **Contribution-graph experiments**: Studying how git hosting platforms render dated commit timelines in a dedicated activity repository.

## Important Transparency Notes

- **Backdated commits are not evidence of real work.** A dated commit history only proves that commits were recorded with those timestamps, not when the work was authored or whether real engineering took place.
- **Repository contents are inspectable.** Anyone reviewing a profile or repository can inspect commit diffs, `LOG.md` entries, author/committer metadata, and commit patterns directly.
- **Deterministic by design.** `gitbackfill` intentionally avoids randomization, jitter, or "organic-looking" noise; timestamps are evenly spaced inside your chosen window, and `--dry-run` previews every scheduled commit before any file or git state is touched.
- **Dedicated repositories only.** Avoid running `gitbackfill` against shared repositories, active team branches, or repositories whose history you do not intend to append dated log commits to.
