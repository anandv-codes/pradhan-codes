# Gap Plan for Phase 0 Completion

Status: Draft
Date: 2026-07-27

## Purpose

This document turns the Phase 0 architecture and implementation notes into a concrete backlog of coding tasks. It is meant to be used as a working checklist for the next implementation pass and to close the gaps between the documented MVP and the current repository state.

## Working assumptions

- Repository root: c:\Development\pradhan-codes\pradhan-codes
- Python runtime: Python 3.13+
- Package manager: uv (preferred). If uv is not available, use the equivalent Python tooling already installed on the machine.
- The goal is not to rewrite the system. The goal is to make the existing scaffold behave like the documented MVP.

## What is already in place

The current codebase already has important scaffolding:

- Domain models for sessions, tasks, recommendations, repository knowledge, and insights
- A Typer-based CLI entrypoint
- Provider abstraction with mock and Ollama implementations
- Orchestrator, repository scanner, patch applier, verifier, and SQLite-backed persistence pieces
- A test suite that exercises core flows such as session lifecycle, repo scanning, and patch apply/undo

## Main gaps to close

The current implementation is still a prototype in several areas:

1. Runtime and packaging consistency
   - The repository layout and import expectations are not yet fully aligned with the documented topology.
   - The project should be runnable from the repository root with predictable imports and test discovery.

2. Command completeness
   - Some documented commands are only partially implemented or return placeholder messages.
   - The CLI should map clearly to the intended workflow: ingest, analyze, review, explain, suggest, refactor, apply, undo.

3. Session lifecycle and persistence
   - Session creation and task creation work, but the end-to-end session flow should be verified and made consistent with the architecture docs.
   - Persistence should be clearly integrated rather than used only as a partial implementation detail.

4. Deterministic repository understanding
   - Repository scanning exists, but the workflow should produce predictable task context and repository knowledge that can be reused safely within a task/session.

5. Reasoning/Orchestrator integration
   - The orchestrator exists, but the reasoning modules and synthesizer should be connected in a more robust flow with typed artifacts and better error handling.

6. Safe patch application and verification
   - Apply/undo flow exists, but it should be hardened so that failed patches do not leave inconsistent repo state and successful patches generate verifiable evidence.

7. Quality gates
   - Linting, typing, and tests should be part of each task’s definition-of-done rather than treated as milestone-only checks.

---

## Implementation tasks

### Task 1 — Stabilize the runtime and project entrypoint

Goal
- Make the project importable and testable from the repository root without manual path hacks.

Files likely involved
- pyproject.toml
- mentor/__init__.py
- tests/*

Steps
1. Confirm the repository root is the working directory for commands.
2. Ensure Python can import the mentor package from that directory.
3. Make sure the console entrypoint resolves to the actual Typer runner.
4. Verify that running the CLI with --help works.

Acceptance criteria
- Running python -m pytest -q from the repo root starts the suite without import errors.
- Running python -m mentor.presentation.cli --help (or the installed console script) shows the expected commands.

Verification commands
```powershell
cd c:\Development\pradhan-codes\pradhan-codes
python -m pytest -q
python -m mentor.presentation.cli --help
```

---

### Task 2 — Make the CLI surface match the documented MVP

Goal
- Turn the CLI skeleton into a complete, predictable interface for the Phase 0 commands.

Files likely involved
- mentor/presentation/cli.py

Steps
1. Review each command in the CLI and decide whether it should be implemented, stubbed, or exposed as a future-work placeholder.
2. Make the command names and help text consistent with the docs.
3. Ensure the CLI uses the shared session context consistently across commands.
4. Add explicit error messages for commands that cannot yet run.

Acceptance criteria
- The help output lists the intended commands clearly.
- The commands that should be functional return useful output rather than placeholder text.

Verification commands
```powershell
cd c:\Development\pradhan-codes\pradhan-codes
python -m mentor.presentation.cli --help
```

---

### Task 3 — Finalize session lifecycle behavior

Goal
- Ensure that a user can create, resume, and use sessions in a way that matches the architecture docs.

Files likely involved
- mentor/application/session_manager.py
- mentor/domain/mentor_session/models.py
- mentor/domain/engineering_task/models.py
- mentor/infrastructure/sqlite_store.py

Steps
1. Make sure session creation returns a usable session id.
2. Ensure tasks are created and attached to the active session.
3. Verify that session workspace data is updated as tasks produce artifacts.
4. Make sure resumed sessions can continue from existing state.

Acceptance criteria
- Creating a session and then creating a task produces a task id attached to the session.
- Resuming a session returns the same session state that was saved earlier.

Verification commands
```powershell
cd c:\Development\pradhan-codes\pradhan-codes
python -m pytest -q tests/application/test_session_lifecycle.py
```

---

### Task 4 — Harden repository analysis and task context building

Goal
- Turn repository scanning into a deterministic, testable input for the reasoning pipeline.

Files likely involved
- mentor/execution/repo_scanner.py
- mentor/application/task_context.py
- mentor/domain/repository/models.py

Steps
1. Make repo scanning deterministic and reproducible for the same repository snapshot.
2. Ensure symbol extraction handles common Python constructs gracefully.
3. Build a task context object that includes repository state, CLI args, and session workspace details.
4. Add tests for empty repos, small repos, and repos with nested Python files.

Acceptance criteria
- The scanner returns file paths and symbol names for a small demo repository.
- The built task context is serializable and predictable.

Verification commands
```powershell
cd c:\Development\pradhan-codes\pradhan-codes
python -m pytest -q tests/execution/test_repo_scanner.py
```

---

### Task 5 — Make the reasoning workflow reliable

Goal
- Ensure the orchestrator and reasoning modules produce structured outputs consistently.

Files likely involved
- mentor/application/orchestrator/orchestrator.py
- mentor/application/reasoning/*
- mentor/application/synthesizer/synthesizer.py

Steps
1. Ensure the orchestrator uses the task context and repository scan results instead of relying on incomplete ad-hoc prompt construction.
2. Make the reasoners return well-formed typed artifacts or clear fallback values.
3. Ensure the synthesizer de-duplicates and normalizes findings/recommendations.
4. Add a test for the full review workflow using a mock provider.

Acceptance criteria
- The review workflow produces findings, recommendations, and a summary without crashing.
- The orchestrator does not depend on external model calls for the basic happy path.

Verification commands
```powershell
cd c:\Development\pradhan-codes\pradhan-codes
python -m pytest -q tests/application/test_orchestrator_workflow.py
```

---

### Task 6 — Finish safe patch application and undo flow

Goal
- Make apply/undo safe, observable, and verifiable.

Files likely involved
- mentor/presentation/cli.py
- mentor/execution/patch_applier.py
- mentor/execution/real_patch_applier.py
- mentor/execution/verifier.py

Steps
1. Ensure the patch application flow creates a patch proposal artifact, applies it safely, and records a verification result.
2. Ensure a failed patch leaves the repository unchanged.
3. Ensure undo reverts the last successful patch without damaging unrelated state.
4. Add or tighten tests for decline, apply, and failure cases.

Acceptance criteria
- The apply command works for a known patch proposal.
- The undo command restores the repository to the previous commit state.
- Verification artifacts are stored and readable.

Verification commands
```powershell
cd c:\Development\pradhan-codes\pradhan-codes
python -m pytest -q tests/presentation/test_cli_apply_flow.py
```

---

### Task 7 — Add consistent observability and configuration handling

Goal
- Make logging and settings predictable so debugging and later extension are straightforward.

Files likely involved
- mentor/infrastructure/settings.py
- mentor/infrastructure/logging_setup.py
- mentor/infrastructure/ollama_provider.py

Steps
1. Ensure settings are loaded from .env in a predictable way.
2. Make logging available for CLI runs and core workflows.
3. Ensure provider selection is explicit and documented.
4. Add tests for settings defaults and logging behavior.

Acceptance criteria
- A user can set MODEL_PROVIDER and see the selected provider behavior without code changes.
- Logging initialization does not crash on the default configuration.

Verification commands
```powershell
cd c:\Development\pradhan-codes\pradhan-codes
python -m pytest -q tests/infrastructure/test_settings_logging.py
```

---

### Task 8 — Enforce quality gates for every task

Goal
- Prevent new issues from being introduced silently.

Steps
1. Add linting and type checks to the per-task verification loop.
2. Run the relevant test subset before marking any task complete.
3. If an implementation change touches multiple modules, run the broader suite.

Acceptance criteria
- Every completed task has a small verification section in the task notes.
- The project remains free of import issues and known lint/type regressions.

Verification commands
```powershell
cd c:\Development\pradhan-codes\pradhan-codes
python -m pytest -q
python -m ruff check mentor tests
python -m mypy mentor
```

---

## Definition of done for the gap plan

The Phase 0 gap plan is complete when:

- The project runs from the repository root without import or packaging surprises.
- The CLI exposes a working, documented MVP workflow.
- Sessions, tasks, artifacts, and patch application work end-to-end.
- Repository scanning and orchestration produce structured outputs consistently.
- The core test suite passes and the project remains maintainable.
