# Fix: broken CLI entry point, Reasoner return-type mismatch, and lint/type errors

Date: 2026-07-26

Summary

- During a Phase 0 progress review against the architecture/coding-standards docs, `mypy` and `ruff`
  were run for the first time against `mentor/` (previously only `pytest` had been run locally).
  This surfaced 7 mypy errors and 117 ruff lint errors that had accumulated silently across
  Tasks 1-9 because lint/type checks were not part of the per-task verification loop.

Issues found & fixed

1. **Broken CLI entry point**
   - `pyproject.toml` had `mentor = "mentor.presentation.cli:main"`, but `main` is the
     `@app.callback()` function that requires a `typer.Context` argument — it is not the Typer
     app runner. Invoking the installed `mentor` console script would fail immediately.
   - Fix: point the entry point at `run` (which calls `app()`), and fix the
     `if __name__ == "__main__": main()` guard at the bottom of `cli.py` to call `run()` instead.
   - Files: `pyproject.toml`, `src/mentor/presentation/cli.py`.

2. **`Reasoner` base class return-type contract violated**
   - `base.py` declared `run(...) -> str`, but every concrete reasoner
     (`ArchitectureReviewer`, `CodeReviewer`, `ConceptTeacher`, `RefactoringPlanner`) returns typed
     domain artifacts (`dict[str, list[...]]`, `EngineeringInsight`, or `PatchProposal`) — not `str`.
     Mypy flagged 4 `[override]` errors.
   - Fix: introduced `ReasonerOutput = dict[str, list[Any]] | EngineeringInsight | PatchProposal`
     in `base.py` and updated the abstract method and all four subclasses to use it.
   - Files: `src/mentor/application/reasoning/{base,architecture_reviewer,code_reviewer,concept_teacher,refactoring_planner}.py`.

3. **`Settings` used the wrong `ConfigDict` type**
   - `settings.py` imported `ConfigDict` from `pydantic` and used it for `model_config`, but
     `env_file` is a `pydantic_settings`-specific key that only exists on `SettingsConfigDict`.
     Mypy raised `typeddict-unknown-key` and an `assignment` error.
   - Fix: import and use `SettingsConfigDict` from `pydantic_settings` instead.
   - File: `src/mentor/infrastructure/settings.py`.

4. **117 ruff errors (mostly auto-fixable)**
   - Import ordering (`I001`), `Optional[X]` → `X | None` modernization (`UP045`/`UP007`),
     `str, Enum` → `enum.StrEnum` (`UP042`), `%`-formatting → f-strings (`UP031`), and several
     lines exceeding the configured 100-char limit (`E501`).
   - Ran `uv run ruff check mentor --fix` (fixed 116 automatically), then manually wrapped the
     remaining long prompt strings/docstrings/list-comprehensions and converted `Severity`/
     `RecommendationStatus` to inherit from `enum.StrEnum`.

Verification

```powershell
cd C:\Agentic\src
uv run mypy mentor      # Success: no issues found in 38 source files
uv run ruff check mentor  # All checks passed!
uv run pytest -q          # 13 passed
```

Prevention / Best practices

- Run `mypy` and `ruff check` as part of the definition-of-done for _every_ task, not just at
  milestone checkpoints — the docs already require "no linting or type errors" but this wasn't
  enforced per-task, letting 117 lint errors accumulate silently across 9 tasks.
- When a base class method's return type is a placeholder (e.g. `str`) during early scaffolding,
  revisit it as soon as concrete subclasses diverge — don't let `mypy --override` errors linger.
- `pydantic` vs `pydantic_settings` both export a `ConfigDict`-like type; always use
  `SettingsConfigDict` on `BaseSettings` subclasses to get the settings-specific keys
  (`env_file`, `env_prefix`, etc.) type-checked correctly.
- Consider wiring `pre-commit` (already configured with ruff + mypy hooks in
  `.pre-commit-config.yaml`) into local dev via `pre-commit install` so these issues are caught
  at commit time instead of during a later manual review.
