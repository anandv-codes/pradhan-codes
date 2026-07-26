# Pydantic v2: `model_dump()` vs deprecated `dict()` usage

Date: 2026-07-26

Summary

- While working on Task 8 (Reasoning Modules), several reasoner implementations used `TaskContext.dict()` to serialize Pydantic models into prompts. Running tests emitted `PydanticDeprecatedSince20` warnings because `dict()` is deprecated in Pydantic v2 in favor of `model_dump()`.

Fix applied

- Replaced all occurrences of `TaskContext.dict()` with `TaskContext.model_dump()` in:
  - `src/mentor/application/reasoning/architecture_reviewer.py`
  - `src/mentor/application/reasoning/code_reviewer.py`
  - `src/mentor/application/reasoning/concept_teacher.py`
  - `src/mentor/application/reasoning/refactoring_planner.py`

Rationale

- Pydantic v2 introduced `model_dump()` to replace `dict()`; using the new API avoids deprecation warnings and future compatibility issues.

Prevention / Best practices

- Prefer `model_dump()` when serializing Pydantic v2 models. If the project needs a plain dict with non-default options (e.g., by_alias, exclude_unset), use `model_dump()` with the appropriate arguments.
- Add a lint rule or test that fails on deprecation warnings during CI to catch these regressions early.

Follow-ups

- Audit the codebase for other deprecated Pydantic v1 APIs (e.g., `model.json()` -> `model_dump_json()`, `parse_obj()` changes) and standardize on v2 equivalents.
