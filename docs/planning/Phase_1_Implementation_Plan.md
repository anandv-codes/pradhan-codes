# Phase 1 — Implementation Plan for Iterative Development

Status: Draft
Date: 2026-07-27

## Purpose

This document continues the development work from the Phase 0 scaffolding into a more complete, testable MVP. It is written so that a lower-capacity model or a new contributor can start from this file alone and make steady progress without needing to open the wider architecture set first.

## Operating rules

- Work in order. Do not start a later task until the previous task is verified.
- Use the repository root as the working directory.
- Prefer small, reversible changes.
- Add or update tests before claiming a task is complete.
- If a command fails, fix the root cause before moving on.

## Repository root

```powershell
cd c:\Development\pradhan-codes\pradhan-codes
```

## Task 1 — Repair the baseline runtime

Goal
- Make the repository runnable from the project root.

Why this comes first
- If imports, entrypoints, or dependency resolution are broken, every later task will be harder to verify.

Steps
1. Confirm the package root is importable from the repository root.
2. Fix any import path or packaging mismatch.
3. Make the CLI entrypoint resolve to the real Typer app runner.
4. Run the initial test suite and collect any remaining failures.

Acceptance criteria
- python -m pytest -q starts collecting tests from the repo root.
- The CLI help output is available without crashing.

Commands
```powershell
cd c:\Development\pradhan-codes\pradhan-codes
python -m pytest -q
python -m mentor.presentation.cli --help
```

Definition of done
- No import errors during test collection.
- The CLI responds to --help.

---

## Task 2 — Make the CLI workflow explicit

Goal
- Ensure the main commands match the product requirements and engineering docs.

Scope
- mentor/presentation/cli.py

Steps
1. Review the documented commands: ingest, analyze, review, explain, suggest, refactor, apply, undo.
2. Make each command return a useful result or a clear unsupported message.
3. Ensure the help text describes the intended purpose of each command.
4. Keep the command signatures simple and predictable.

Acceptance criteria
- The help output shows the intended command set.
- The commands that are meant to work do so without generic placeholders.

Commands
```powershell
cd c:\Development\pradhan-codes\pradhan-codes
python -m mentor.presentation.cli --help
```

Definition of done
- The CLI behaves like a documented MVP entrypoint rather than a scaffold.

---

## Task 3 — Finish session and task lifecycle behavior

Goal
- Make sessions and tasks behave in a way the architecture docs describe.

Scope
- mentor/application/session_manager.py
- mentor/domain/mentor_session/models.py
- mentor/domain/engineering_task/models.py
- mentor/infrastructure/sqlite_store.py

Steps
1. Create a session.
2. Create one or more tasks inside that session.
3. Confirm that the session records the task ids and that the workspace can be read back.
4. Resume a session and verify the state is preserved.

Acceptance criteria
- Session ids are stable and usable.
- Task creation attaches the task to the parent session.
- Session state is retrievable after resume.

Commands
```powershell
cd c:\Development\pradhan-codes\pradhan-codes
python -m pytest -q tests/application/test_session_lifecycle.py
```

Definition of done
- The session lifecycle works end-to-end in a small test scenario.

---

## Task 4 — Build deterministic repository understanding

Goal
- Produce repository knowledge that can be used safely by the orchestration layer.

Scope
- mentor/execution/repo_scanner.py
- mentor/domain/repository/models.py

Steps
1. Scan a demo repository and collect files and Python symbols.
2. Make the scanner deterministic for the same repository snapshot.
3. Add tests for nested files, empty repositories, and basic Python symbols.
4. Ensure results can be serialized into the domain model without errors.

Acceptance criteria
- The scanner returns file paths and detected symbols in a predictable way.
- The repository knowledge object is usable by later phases.

Commands
```powershell
cd c:\Development\pradhan-codes\pradhan-codes
python -m pytest -q tests/execution/test_repo_scanner.py
```

Definition of done
- Repository scanning is stable and covered by automated tests.

---

## Task 5 — Connect the orchestrator to the repository scan and reasoners

Goal
- Move from disconnected components to a coherent review workflow.

Scope
- mentor/application/orchestrator/orchestrator.py
- mentor/application/reasoning/*
- mentor/application/synthesizer/synthesizer.py

Steps
1. Build a task context from the current CLI args and repository state.
2. Run the repository scan.
3. Run architecture and code reasoning modules.
4. Pass the outputs into the synthesizer and collect typed artifacts.
5. Add a test case that confirms the review workflow produces output without crashing.

Acceptance criteria
- The orchestrator produces findings and recommendations for a simple repository.
- The workflow uses the repository scan as input instead of relying solely on the prompt.

Commands
```powershell
cd c:\Development\pradhan-codes\pradhan-codes
python -m pytest -q tests/application/test_orchestrator_workflow.py
```

Definition of done
- Review flow is demonstrably functional in tests.

---

## Task 6 — Make explain and refactor flows usable

Goal
- Move from placeholder behavior to a usable reasoning experience for explain and refactor commands.

Scope
- mentor/application/reasoning/concept_teacher.py
- mentor/application/reasoning/refactoring_planner.py
- mentor/presentation/cli.py

Steps
1. Make explain produce a clear explanation from the current context.
2. Make refactor produce a patch proposal artifact with a usable description.
3. Store artifacts in the repository when a session id is available.
4. Ensure the output is readable by humans and testable by automation.

Acceptance criteria
- Explain returns a non-empty explanation for a known target.
- Refactor creates a PatchProposal artifact that can be inspected later.

Commands
```powershell
cd c:\Development\pradhan-codes\pradhan-codes
python -m pytest -q tests/application/test_reasoners.py tests/application/test_refactor_persistence.py
```

Definition of done
- The explain and refactor flows are functional and persist their output in a structured way.

---

## Task 7 — Complete apply and undo with verification

Goal
- Make repository mutations safe and reversible.

Scope
- mentor/presentation/cli.py
- mentor/execution/patch_applier.py
- mentor/execution/real_patch_applier.py
- mentor/execution/verifier.py

Steps
1. Apply a patch proposal against a temporary demo repo.
2. Verify the repository state changed as expected.
3. Undo the change and confirm the repo is restored.
4. Record verification results as artifacts.

Acceptance criteria
- A successful patch changes the repo state and creates a verification result.
- An unsuccessful patch leaves the repo unchanged.
- Undo reverts the last successful patch.

Commands
```powershell
cd c:\Development\pradhan-codes\pradhan-codes
python -m pytest -q tests/presentation/test_cli_apply_flow.py
```

Definition of done
- The guided apply workflow is safe and test-backed.

---

## Task 8 — Add configuration, logging, and provider handling

Goal
- Make the system easier to run and debug in local development.

Scope
- mentor/infrastructure/settings.py
- mentor/infrastructure/logging_setup.py
- mentor/infrastructure/ollama_provider.py

Steps
1. Make settings load from .env in a reliable way.
2. Ensure logging initializes without crashing.
3. Make provider selection explicit and documented.
4. Add tests for the default configuration path and logging initialization.

Acceptance criteria
- Local runs can use the mock provider by default and Ollama when configured.
- Exceptions in provider setup surface clear messages.

Commands
```powershell
cd c:\Development\pradhan-codes\pradhan-codes
python -m pytest -q tests/infrastructure/test_settings_logging.py tests/infrastructure/test_ollama_provider_http.py
```

Definition of done
- Configuration and provider handling are stable and documented.

---

## Task 9 — Add quality gates to every task

Goal
- Keep the project healthy as it grows.

Steps
1. Run relevant tests after every code change.
2. Run ruff and mypy before closing a task.
3. Keep the change set small and focused.

Acceptance criteria
- The project remains free of new lint or type regressions.
- Each task has a brief verification section.

Commands
```powershell
cd c:\Development\pradhan-codes\pradhan-codes
python -m pytest -q
python -m ruff check src/mentor tests
python -m mypy src/mentor
```

Definition of done
- The implementation work is verified and maintainable.

---

## Phase 1 definition of done

The Phase 1 iteration is complete when:

- The runtime is stable and importable from the repo root.
- The CLI can run the core MVP commands predictably.
- Sessions, tasks, repository knowledge, and artifacts behave as intended.
- Apply/undo is safe and covered by tests.
- The project can be developed further without needing large amounts of extra context.
