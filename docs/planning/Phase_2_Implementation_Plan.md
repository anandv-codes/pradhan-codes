# Phase 2 — Implementation Plan

Status: Draft
Date: 2026-07-27

---

## Purpose

Phase 1 produced a working MVP: the CLI runs, sessions are in-memory,
the orchestrator produces typed artifacts, apply/undo is safe, and all
quality gates pass. Phase 2 closes the gap between the Phase 1 MVP and
the fully documented architecture (engineering-handbook.md,
Phase_2_Domain_Model.md, Phase_3_Component_Design_and_Interfaces.md).

This document is self-contained. A contributor or a lower-capacity model
can pick it up, read each task in order, implement it, and verify it
without needing to cross-reference other files first.

---

## What exists after Phase 1

- CLI commands: ingest, analyze, review, explain, suggest, refactor,
  apply, undo.
- In-memory `SessionManager` — sessions are lost between CLI
  invocations.
- `SQLiteSessionRepository` — persists artifacts and links them to
  sessions, but sessions themselves are not persisted across
  invocations.
- `EngineeringTask` domain model exists but is never persisted and is
  not attached to artifacts produced by the orchestrator.
- `Orchestrator` exposes `run_review`, `run_explain`, `run_refactor` as
  inline methods — no discrete Workflow objects.
- `structlog` is configured in `init_logging` but never called inside
  the orchestrator or any reasoning module.
- `TaskContext.workspace_snapshot["path"]` is never populated by the
  CLI, so the orchestrator always scans `"."`.
- Prompt strings are inline inside each reasoner — no externalised
  templates.

---

## Operating rules

- Work tasks in order. Do not start the next task until the current one
  is verified.
- Run `python -m pytest -q` after every change.
- Run `python -m ruff check src/mentor tests` and `python -m mypy` before
  closing any task.
- Prefer small, reversible changes.
- Write or update tests before claiming a task is done.

## Repository root

```powershell
cd c:\Development\pradhan-codes\pradhan-codes
```

---

## Task 1 — Persist sessions across CLI invocations

### Goal

When the user runs `mentor ingest .` it creates a session and prints its
id. Any later command run with `--session <id>` must be able to resume
that session even after the process exits and restarts. Currently the
`SessionManager` is purely in-memory and the session is gone as soon as
the process exits.

### Root cause

`SessionManager` stores sessions in a `dict[UUID, MentorSession]` that
lives for the duration of one process. `SQLiteSessionRepository` already
has `save_session`/`load_session`, but `SessionManager` never uses it.

### Scope

- `src/mentor/application/session_manager.py`
- `src/mentor/presentation/cli.py`
- `tests/application/test_session_lifecycle.py`

### Steps

1. Give `SessionManager.__init__` an optional `repository:
   SessionRepository | None = None` parameter.
2. When `repository` is supplied, call `repository.save_session` after
   `create_session` and after every `create_task`.
3. In `resume_session`, try the in-memory dict first; if not found and a
   repository is present, call `repository.load_session`. Raise
   `KeyError` only if both fail.
4. Update the CLI `ingest` command to pass a `SQLiteSessionRepository`
   to `SessionManager` so sessions survive restarts.
5. Update the CLI `--session` flow in `main` to pass the same repository
   so `resume_session` can find sessions that were persisted in a
   previous run.
6. Update `tests/application/test_session_lifecycle.py`: add a test that
   creates a `SessionManager` backed by a temporary SQLite file, creates
   a session, constructs a *second* `SessionManager` backed by the same
   file, and verifies the session is resumable from the new instance.

### Acceptance criteria

- `mentor ingest .` prints a session id.
- A new process running `mentor review --session <id>` can load the same
  session from SQLite without error.
- Existing in-memory tests still pass.

### Definition of done

- All lifecycle tests pass.
- `python -m pytest -q tests/application/test_session_lifecycle.py`
  passes.

---

## Task 2 — Attach EngineeringTask to every CLI workflow

### Goal

Every CLI command must create one `EngineeringTask`, persist it, and
link its id back to the session. The orchestrator's artifact outputs
(findings, recommendations, insights, patch proposals) must be stored on
the task, not only on the session workspace. This matches the domain
model in Phase_2_Domain_Model.md: "Every CLI command creates exactly one
Engineering Task."

### Root cause

The orchestrator's `run_review`, `run_explain`, and `run_refactor`
methods never call `SessionManager.create_task`. They attach artifacts
directly to the session workspace but not to a task. `EngineeringTask`'s
`findings`, `recommendations`, `insights`, and `patch_proposals` lists
are always empty.

### Scope

- `src/mentor/application/orchestrator/orchestrator.py`
- `src/mentor/application/session_manager.py`
- `src/mentor/infrastructure/sqlite_store.py`
- `tests/application/test_orchestrator_workflow.py`

### Steps

1. Add an `EngineeringTask` persistence path to
   `SQLiteSessionRepository`: add a `save_task` and `load_task` method
   that serialise/deserialise the model as JSON (same pattern as
   `save_session`/`load_session`).
2. Add `save_task(task: EngineeringTask) -> None` to the
   `SessionRepository` abstract interface and the SQLite implementation.
3. In `Orchestrator.run_review`, `run_explain`, and `run_refactor`: when
   a `session_id` and `session_repo` are available, call
   `session_repo.save_task(task)` after creating a task via
   `SessionManager`. Attach artifact ids to both the task *and* the
   session workspace (task.findings, task.recommendations, etc.).
4. Add a test to `test_orchestrator_workflow.py` that verifies
   `run_review` with a session id produces a persisted task containing
   at least one finding id.

### Acceptance criteria

- After `mentor review --session <id>`, a task exists in the SQLite db
  with non-empty `findings` or `recommendations`.
- The session workspace's insights/recommendations lists still work as
  before.

### Definition of done

- `python -m pytest -q tests/application/test_orchestrator_workflow.py`
  passes with the new task-attachment assertion.

---

## Task 3 — Pass repository path through the full CLI → orchestrator chain

### Goal

`mentor review /some/repo` must actually scan `/some/repo`, not always
`"."`. Currently `TaskContext.workspace_snapshot["path"]` is never set
by any CLI command, so every scan silently defaults to the current
working directory.

### Root cause

The CLI commands call `orch.run_review(ctx.obj or {}, ...)` where
`ctx.obj` contains `{"session": ..., "settings": ...}` — no `path` key.
The orchestrator reads `tc.workspace_snapshot.get("path", ".")` which
always falls back to `"."`.

### Scope

- `src/mentor/presentation/cli.py`
- `src/mentor/application/orchestrator/orchestrator.py`
- `tests/presentation/test_cli_apply_flow.py` (add a repo-path test)

### Steps

1. Add a `--repo` / `-r` option (type `str`, default `"."`) to the
   `analyze`, `review`, and `suggest` commands.
2. Pass the resolved path as `workspace_snapshot={"path": repo}` when
   building the context passed to `run_review`.
3. Add the same option to `refactor` (the planner already reads
   `workspace_snapshot["path"]`).
4. Add a test that invokes `analyze` with a `--repo` pointing to a
   temporary git repo and asserts "Repository files: 1" appears in the
   output (monkey-patching `Orchestrator` is fine here).

### Acceptance criteria

- `mentor review --repo /path/to/repo` scans the correct directory.
- Omitting `--repo` still defaults to `"."`.

### Definition of done

- `python -m pytest -q tests/presentation/test_cli_apply_flow.py`
  passes.

---

## Task 4 — Extract Workflow objects from the Orchestrator

### Goal

The orchestrator currently has three large inline methods. Phase 3
documents a workflow pattern where each CLI command maps to a discrete
Workflow class (ReviewWorkflow, ExplainWorkflow, RefactorWorkflow). Each
workflow owns its own step sequence and returns a typed result. This
keeps the orchestrator thin and workflows independently testable.

### Root cause

All workflow logic lives in `Orchestrator.run_review`,
`Orchestrator.run_explain`, and `Orchestrator.run_refactor` as inline
code. The `src/mentor/application/workflows/` directory exists but is
empty (only `__init__.py`).

### Scope

- `src/mentor/application/workflows/` (new files)
- `src/mentor/application/orchestrator/orchestrator.py`
- `tests/application/` (new test per workflow)

### Steps

1. Create `src/mentor/application/workflows/base.py` with an abstract
   `Workflow` base class:
   ```python
   class Workflow(ABC):
       @abstractmethod
       def execute(self, context: TaskContext) -> WorkflowResult: ...
   ```
   where `WorkflowResult` is a dataclass holding `report: str`,
   `findings: list[Finding]`, `recommendations: list[Recommendation]`,
   `insights: list[EngineeringInsight]`.

2. Create `src/mentor/application/workflows/review_workflow.py`.
   Move the scan → arch → code → teaching → synthesize steps from
   `Orchestrator.run_review` into `ReviewWorkflow.execute`. The workflow
   receives the provider and synthesizer via `__init__`.

3. Create `src/mentor/application/workflows/explain_workflow.py`.
   Move the ConceptTeacher steps from `Orchestrator.run_explain` into
   `ExplainWorkflow.execute`. Accept `symbol: str` as a constructor
   parameter.

4. Create `src/mentor/application/workflows/refactor_workflow.py`.
   Move the scan + RefactoringPlanner steps from
   `Orchestrator.run_refactor` into `RefactorWorkflow.execute`. Accept
   `target: str` as a constructor parameter.

5. Update `Orchestrator.run_review`, `run_explain`, `run_refactor` to
   construct the appropriate Workflow and call `.execute(tc)`. Keep the
   persistence and session-update logic in the orchestrator — the
   workflows only reason and return typed results.

6. Add `tests/application/test_review_workflow.py`,
   `test_explain_workflow.py`, `test_refactor_workflow.py` — each
   asserting the workflow returns the correct `WorkflowResult` shape when
   given a `MockProvider` and a minimal `TaskContext`.

### Acceptance criteria

- Each workflow can be instantiated and exercised in a test without
  constructing a full `Orchestrator`.
- `Orchestrator.run_review` delegates entirely to `ReviewWorkflow`.
- All existing orchestrator tests still pass.

### Definition of done

- `python -m pytest -q tests/application/` passes with the three new
  workflow tests.

---

## Task 5 — Add structured logging to orchestrator and workflows

### Goal

Every workflow execution, reasoner call, and synthesizer run must emit a
structured JSON log event. The engineering handbook requires: task id,
module name, event type, and key fields (e.g. finding count, token-level
data not yet required). This is the observability requirement from
handbook section "Observability & Logging".

### Root cause

`structlog` is configured in `init_logging` but `structlog.get_logger()`
is never called anywhere in `src/mentor/application/` or
`src/mentor/execution/`.

### Scope

- `src/mentor/application/orchestrator/orchestrator.py`
- `src/mentor/application/workflows/*.py` (created in Task 4)
- `src/mentor/application/synthesizer/synthesizer.py`
- `src/mentor/infrastructure/logging_setup.py`

### Steps

1. Add a `trace_id` field to `TaskContext` (type `UUID`, default
   `uuid4()`). This becomes the correlation id for all log events in one
   task execution.

2. In each workflow's `execute` method, bind a structlog logger with
   `task_id` and `trace_id` from the context:
   ```python
   log = structlog.get_logger().bind(task_id=str(tc.id), trace_id=str(tc.trace_id))
   log.info("workflow.started", workflow=self.__class__.__name__)
   ```
   Emit `workflow.started` and `workflow.completed` events. Emit
   `reasoner.invoked` before each reasoner call and
   `reasoner.completed` after, including the count of artifacts
   returned.

3. In `KnowledgeSynthesizer.synthesize`, emit a `synthesizer.completed`
   event with finding count, recommendation count, insight count.

4. In `Orchestrator._persist_artifact`, emit `artifact.persisted` with
   the artifact type name and id when persistence succeeds.

5. Update `tests/infrastructure/test_settings_logging.py`: add a test
   that captures structlog output and verifies `workflow.started` is
   emitted when `ReviewWorkflow.execute` runs.

### Note on trace_id

Adding `trace_id: UUID` to `TaskContext` is a backward-compatible
change. Existing code that constructs `TaskContext(cli_args=...,
config_snapshot=..., workspace_snapshot=...)` gets a fresh uuid
automatically.

### Acceptance criteria

- Running `mentor review` with `LOG_LEVEL=DEBUG` emits at least three
  JSON log lines: `workflow.started`, `reasoner.completed` (twice), and
  `workflow.completed`.
- No existing tests break.

### Definition of done

- `python -m pytest -q tests/infrastructure/test_settings_logging.py`
  passes with the new logging assertion.

---

## Task 6 — Externalise prompt templates

### Goal

Prompt strings are currently inline Python string literals inside each
reasoner. The handbook specifies "Store all long prompts in
`infrastructure/prompts/`". Externalising them allows prompt tweaking
without touching Python code, and makes prompt review straightforward.

### Root cause

`ArchitectureReviewer`, `CodeReviewer`, `ConceptTeacher`, and
`RefactoringPlanner` each hard-code their system prompt as a Python
f-string inside `run()`.

### Scope

- `src/mentor/infrastructure/prompts/` (new directory and files)
- `src/mentor/application/reasoning/*.py`

### Steps

1. Create `src/mentor/infrastructure/prompts/` directory.

2. Create one plain-text `.txt` file per reasoner:
   - `architecture_review.txt`
   - `code_review.txt`
   - `concept_teacher.txt`
   - `refactoring_planner.txt`

   Each file contains the prompt template with `{context}` as the
   only placeholder (the serialised `TaskContext`).

3. Add a `PromptLoader` helper in
   `src/mentor/infrastructure/prompts/__init__.py`:
   ```python
   def load_prompt(name: str) -> str:
       """Load a prompt template by name from the prompts directory."""
   ```
   This reads the `.txt` file relative to its own module path so it
   works regardless of the working directory.

4. Update each reasoner to call `PromptLoader.load_prompt(name)` and
   `.format(context=tc.model_dump())` instead of the inline f-string.

5. Preserve the `"Respond with only JSON"` instruction at the end of
   each template so `MockProvider` continues to recognise and return
   structured output in tests.

6. Add a test in `tests/infrastructure/` that calls
   `load_prompt("architecture_review")` and asserts the result is a
   non-empty string containing `"Respond with only JSON"`.

### Acceptance criteria

- All four `.txt` files exist under `src/mentor/infrastructure/prompts/`.
- Deleting the inline prompt from a reasoner does not break any existing
  test.
- The `PromptLoader` test passes.

### Definition of done

- `python -m pytest -q tests/infrastructure/` passes.
- `python -m ruff check src/mentor tests` reports no new violations.

---

## Task 7 — End-to-end scenario test: ingest → review → explain

### Goal

Phase 2 is not complete until a full multi-task session can be exercised
in a single automated test: create a session, run a review, run an
explain against the same session, and verify that session workspace
accumulated artifacts from both tasks.

### Root cause

No current test exercises more than one orchestrator workflow in the
same session. The session workspace's value — that knowledge compounds
across tasks — is untested.

### Scope

- `tests/application/test_session_scenario.py` (new file)
- Depends on Tasks 1, 2, 3, 4 being complete.

### Steps

1. Create `tests/application/test_session_scenario.py`.

2. Write `test_review_then_explain_accumulates_workspace`:
   - Construct a `SQLiteSessionRepository` backed by a `tmp_path` db.
   - Create a `SessionManager(repository=repo)`.
   - Create a session: `session_id = mgr.create_session()`.
   - Construct an `Orchestrator(provider=MockProvider(), session_repo=repo)`.
   - Monkeypatch `RepositoryScanner` to return a small known
     `RepositoryKnowledge`.
   - Call `orch.run_review(session_id=session_id)`.
   - Call `orch.run_explain(symbol="dependency injection",
     session_id=session_id)`.
   - Load the session from the repository.
   - Assert `len(session.workspace.insights) >= 2` (one from review's
     teaching step, one from explain).
   - Assert `len(session.workspace.recommendations) >= 1`.
   - Assert `len(session.task_ids) >= 2`.

### Acceptance criteria

- Test passes with `MockProvider` — no real LLM needed.
- The test can be read by someone unfamiliar with the codebase and
  understands the full lifecycle.

### Definition of done

- `python -m pytest -q tests/application/test_session_scenario.py`
  passes.

---

## Task 8 — Quality gates and Phase 2 sign-off

### Goal

Close out Phase 2 the same way Phase 1 closed: run the full test suite,
lint, and type checks; fix any regressions; update the learning doc.

### Steps

1. Run `python -m pytest -q` — all tests must pass.
2. Run `python -m ruff check src/mentor tests` — zero violations.
3. Run `python -m mypy` — zero new errors (ignore pre-existing
   `ignore_missing_imports = true` suppressions).
4. Fix any issues found above before declaring Phase 2 complete.

### Commands

```powershell
cd c:\Development\pradhan-codes\pradhan-codes
python -m pytest -q
python -m ruff check src/mentor tests
python -m mypy
```

### Definition of done

- All three commands exit cleanly.
- No test is skipped to make the suite pass.

---

## Phase 2 definition of done

Phase 2 is complete when:

- Sessions survive process restarts (persisted to SQLite).
- Every CLI command creates and persists an `EngineeringTask` linked to
  its session.
- Repository path flows correctly from the CLI through the orchestrator
  to the scanner.
- Workflow logic lives in discrete `Workflow` classes, not inline
  orchestrator methods.
- Every workflow execution emits structured JSON log events with a
  `trace_id`.
- Prompt templates are externalised to `infrastructure/prompts/`.
- A multi-task session scenario test passes end-to-end with
  `MockProvider`.
- All quality gates pass.

---

## Open questions before starting

These are design decisions that need a brief answer before the relevant
task begins. Either answer them yourself or ask.

1. **Task 1 — Session storage location.** The current default is
   `mentor.db` in the working directory. Should the session db path be
   configurable via `Settings` (e.g. `db_path: str = "mentor.db"`) so
   tests and production runs use different files without monkeypatching?
   *Recommended: yes, add `db_path` to `Settings` with default
   `"mentor.db"`.*

2. **Task 2 — EngineeringTask persistence schema.** `SQLiteSessionRepository`
   currently has a single `artifacts` table. Tasks could go in that same
   table (type="EngineeringTask") or in a dedicated `tasks` table.
   *Recommended: dedicated `tasks` table — tasks have a different query
   pattern (filter by session_id) from general artifacts.*

3. **Task 4 — WorkflowResult shape.** The proposed `WorkflowResult`
   dataclass is internal to the workflow layer. Should it be a domain
   type under `domain/` or an application-layer DTO under
   `application/dto/`? *Recommended: application-layer DTO — it is not
   a domain concept, only a return value contract between the workflow
   and the orchestrator.*

4. **Task 5 — trace_id scope.** Should `trace_id` be generated at the
   CLI layer and injected into `TaskContext`, or generated inside the
   orchestrator when the workflow starts? *Recommended: generated inside
   `TaskContext.__init__` via `default_factory=uuid4` — this keeps the
   CLI unaware of it and makes it automatically available in tests.*
