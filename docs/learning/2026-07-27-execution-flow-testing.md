# Execution-flow testing lessons

## Scope

The Phase 0 execution path is tested as separate contracts:

- `Orchestrator.run_refactor()` must call the refactoring planner and persist the resulting `PatchProposal`.
- The CLI apply command must require approval unless `--yes` is supplied.
- A successful apply must modify the target repository, create a commit, and persist a `VerificationResult` with `commit_id`.
- Undo must restore the previous file contents and commit.
- A failed dry-run must not reset `HEAD` or remove the repository's initial commit.

These tests use `tmp_path` repositories and temporary SQLite files, so they do not depend on the developer's working tree or persistent `mentor.db`.

## Windows patch handling

GitPython can return diffs whose final changed lines contain carriage returns even when the visible output looks normal. Writing that content directly to a patch file can make `git apply` report `corrupt patch`. Normalize both CRLF and standalone CR characters to LF before invoking Git.

When file-based `git apply` is unreliable, passing the normalized patch through stdin is a useful fallback. The subprocess helper must accept optional input so that the same patch text is used for the check and apply attempts.

## Rollback invariant

Only roll back a commit when the execution result contains a `commit_id`. A failed preflight check has no commit to undo; resetting `HEAD~1` in that case can destroy the repository's initial commit.

## Test workflow

Prefer checked-in pytest files under `src/tests` over one-off inline terminal scripts. Run focused tests while iterating, then run the full suite and static checks before declaring the execution flow complete.
