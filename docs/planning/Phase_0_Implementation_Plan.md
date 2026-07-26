# Phase 0 — Implementation Plan

> Status: Active
> Scope: Turns the finalized Phase 0–3 architecture/domain docs into an executable, ordered list of tasks.
> Audience: This document is written so that **any model or developer, regardless of prior context, can execute Task 1 without needing to open any other document.** Later tasks are intentionally lighter-weight; expand them into the same level of detail (following Task 1's format) immediately before starting them.
> Governing references: [PRD](../architecture/Phase_0_PRD_AI_Software_Engineering_Mentor.md) · [Architecture](../architecture/Phase_1_High_Level_Architecture_v2_Rewrite.md) · [Domain Model](../architecture/Phase_2_Domain_Model.md) · [Component Design](../architecture/Phase_3_Component_Design_and_Interfaces.md) · [Engineering Handbook](../engineering/engineering-handbook.md) · [Technical Decisions](../engineering/techincal-decisions.md) · [ADR-0001](../adr/ADR-0001-project-bootstrap-and-dependency-strategy.md) · [Coding Practices](../engineering/coding-practices.md)

---

## How to Use This Plan

- Work through tasks **in order**. Do not start Task N+1 until Task N's "Definition of Done" checklist is fully satisfied.
- Every subtask lists **exact commands** where possible. Run them from the repository root (`c:\Agentic`) in PowerShell unless stated otherwise.
- If a command's actual output doesn't match the "Expected result," **stop and fix it before continuing** — do not proceed on a broken foundation.
- Do not invent package names, folder names, or config keys not listed here. If something is genuinely ambiguous, add a note under "Open Questions" at the bottom of this file instead of guessing.
- "Ignore versions" means: never type a version number when adding a dependency. Let `uv` pick and lock it.

---

## Task Index

| # | Task | Depth in this doc |
|---|---|---|
| 1 | Project Bootstrap & Dependency Setup | Full detail (do this now) |
| 2 | Domain Layer Skeleton (entities only) | Outline |
| 3 | Configuration & Logging Infrastructure | Outline |
| 4 | CLI Skeleton (Typer, stub commands) | Outline |
| 5 | Session & Task Lifecycle (Application layer) | Outline |
| 6 | Repository Intelligence (deterministic analysis) | Outline |
| 7 | Model Provider Abstraction (Ollama) | Outline |
| 8 | Reasoning Modules (MVP set) | Outline |
| 9 | Orchestrator + Knowledge Synthesizer | Outline |
| 10 | Execution Modules & Guided Apply Flow | Outline |
| 11 | Persistence (SQLite) | Outline |
| 12 | Testing & Phase 0 Definition-of-Done Validation | Outline |

---

## Task 1 — Project Bootstrap & Dependency Setup

**Goal:** An empty `docs/`-only repository becomes a runnable Python project with the approved package structure, all approved dependencies installed, tooling configured, and a CLI that responds to `--help` with stub commands — ready for real logic to be added in Task 2 onward.

**Depends on:** Nothing (this is the first task).

**Governing decisions:** [Technical Decisions](../engineering/techincal-decisions.md), [ADR-0001](../adr/ADR-0001-project-bootstrap-and-dependency-strategy.md).

### Subtask 1.0 — Verify External Prerequisites (manual, one-time, machine-level)

These are **not** installed by any command in this repo — the developer installs them on their machine first. Ignore versions; install the current stable release of each.

| Tool | Why it's needed | Verify with |
|---|---|---|
| Python 3.13 | Language runtime | `python --version` |
| `uv` | Package/venv manager | `uv --version` |
| Git | Version control | `git --version` |
| Ollama (desktop/CLI app, not a Python package) | Local LLM runtime used by Task 7+ | `ollama --version` |

Steps:
1. Run all four verification commands above.
2. If any command fails ("not recognized" / not found), stop and install that tool manually before continuing (e.g. Python from python.org, `uv` via its official install script, Git from git-scm.com, Ollama from ollama.com).
3. Once Ollama is installed, pull at least one model so later tasks have something to call, e.g.: `ollama pull llama3.2`. Any reasonably small general-purpose model is fine — do not worry about picking the "right" one yet.

**Do not proceed to 1.1 until all four commands succeed.**

### Subtask 1.1 — Confirm/Initialize Git Repository

1. Run `git status`.
2. If it errors with "not a git repository," run `git init`.
3. If it succeeds, do nothing further — a repo already exists.

### Subtask 1.2 — Initialize the `uv` Project (src layout)

1. From the repo root, run:
   ```
   uv init --package --name mentor --python 3.13
   ```
2. This command will try to create a `README.md`. **This repo already has one** — if prompted to overwrite it, decline / choose no. If it overwrites silently, restore the existing README from git (`git checkout -- README.md`) after this step.
3. Confirm the following now exist:
   - `pyproject.toml`
   - `.python-version`
   - `src/mentor/__init__.py`
4. Open `src/mentor/__init__.py` and delete any placeholder code inside it, leaving the file empty (0 bytes is fine).

**Expected result:** `uv run python -c "import mentor"` runs with no error and no output.

### Subtask 1.3 — Create the Full Package Folder Structure

Create every folder below under `src/mentor/`, and put an empty `__init__.py` file directly inside each one (this makes it an importable Python package). Use `New-Item -ItemType Directory -Force -Path <path>` for folders and `New-Item -ItemType File -Force -Path <path>\__init__.py` for the marker files, or create them however is convenient — the end state is what matters.

```
src/mentor/
├── presentation/
├── application/
│   ├── workflows/
│   ├── orchestrator/
│   ├── synthesizer/
│   └── dto/
├── domain/
│   ├── mentor_session/
│   ├── engineering_task/
│   ├── repository/
│   ├── recommendation/
│   ├── insight/
│   └── shared/
├── execution/
├── reasoning/
└── infrastructure/
    └── prompts/
```

Also create the mirrored test folders (each with an empty `__init__.py`):

```
tests/
├── domain/
├── application/
├── reasoning/
├── execution/
├── infrastructure/
└── presentation/
```

Also create:
```
scripts/.gitkeep
```
(so the empty `scripts/` folder is tracked by git — it will hold future one-off dev scripts per [technical-decisions.md](../engineering/techincal-decisions.md)'s project layout).

**Expected result:** running (PowerShell) `Get-ChildItem -Recurse -Directory src, tests, scripts` shows every folder listed above.

### Subtask 1.4 — Install Core Runtime Dependencies

Run this single command from the repo root (all on one line, space-separated package names, **no version numbers**):

```
uv add typer pydantic pydantic-settings structlog jinja2 ollama gitpython tree-sitter tree-sitter-language-pack python-dotenv
```

| Package | Purpose | Traces to |
|---|---|---|
| `typer` | CLI framework | Technical Decisions → CLI |
| `pydantic` | Typed structured artifacts/schemas | Technical Decisions → Structured Outputs |
| `pydantic-settings` | Typed app configuration | Technical Decisions → Configuration |
| `python-dotenv` | Loads `.env` file (used by `pydantic-settings`) | Technical Decisions → Configuration |
| `structlog` | Structured logging | Technical Decisions → Logging |
| `jinja2` | Prompt templates | Technical Decisions → Prompt Management |
| `ollama` | Official client for the local Ollama LLM runtime | ADR-0001 |
| `gitpython` | Git operations | Technical Decisions → Repository Intelligence |
| `tree-sitter` | AST parsing engine | Technical Decisions → Repository Intelligence |
| `tree-sitter-language-pack` | Prebuilt grammars for `tree-sitter` | ADR-0001 |

If the combined command fails partway, install the remaining packages one at a time with individual `uv add <package>` calls to isolate the failing one.

**Do not add a version specifier to any of these.** `uv` will write resolved versions into `uv.lock` automatically.

### Subtask 1.5 — Install Development Dependencies

```
uv add --dev pytest pytest-cov ruff mypy pre-commit
```

| Package | Purpose |
|---|---|
| `pytest` | Test framework |
| `pytest-cov` | Coverage reporting for pytest |
| `ruff` | Linting + formatting |
| `mypy` | Static type checking |
| `pre-commit` | Git hook runner |

### Subtask 1.6 — Configure Ruff and mypy

Append the following to `pyproject.toml` (create the sections if `uv init` didn't already add a `[tool.ruff]` section; do not duplicate a section if one already exists — merge into it instead):

```toml
[tool.ruff]
line-length = 100
src = ["src", "tests"]

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B"]

[tool.mypy]
python_version = "3.13"
packages = ["mentor"]
mypy_path = "src"
strict = false
ignore_missing_imports = true
```

**Expected result:** `uv run ruff check .` and `uv run mypy src` both run without a "configuration error" (lint/type warnings on empty stub files are fine at this stage; hard errors are not).

### Subtask 1.7 — Configure pytest

Append to `pyproject.toml`:

```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
```

Create a placeholder test so the suite has something to run, at `tests/test_smoke.py`:

```python
def test_smoke() -> None:
    import mentor

    assert mentor is not None
```

**Expected result:** `uv run pytest` reports `1 passed`.

### Subtask 1.8 — Configure pre-commit

Create `.pre-commit-config.yaml` at the repo root:

```yaml
repos:
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.6.9
    hooks:
      - id: ruff
        args: [--fix]
      - id: ruff-format
  - repo: https://github.com/pre-commit/mirrors-mypy
    rev: v1.11.2
    hooks:
      - id: mypy
        additional_dependencies: []
```

> Note: these are pre-commit *hook framework* pin versions (required by pre-commit's own model), not project dependency versions — they are not covered by the "ignore versions" instruction. If `uv run pre-commit autoupdate` suggests newer tags after installation, that's fine to accept.

Then run:
```
uv run pre-commit install
```

**Expected result:** output confirms `pre-commit installed at .git\hooks\pre-commit`.

### Subtask 1.9 — Create `.env.example`

Create `.env.example` at the repo root:

```
# Copy this file to .env and adjust values for your machine.

# Ollama connection
OLLAMA_HOST=http://localhost:11434
OLLAMA_MODEL=llama3.2

# Logging
LOG_LEVEL=INFO
```

Do **not** create a real `.env` file with secrets in it as part of this task; `.env.example` is the committed template only.

Add `.env` to `.gitignore` (create `.gitignore` if `uv init` didn't produce one, or append to the existing one) — ensure it contains at least:
```
.env
.venv
__pycache__/
*.pyc
.pytest_cache/
.mypy_cache/
.ruff_cache/
```

### Subtask 1.10 — CLI Entry-Point Skeleton

Create `src/mentor/presentation/cli.py`:

```python
import typer

app = typer.Typer(help="AI Software Engineering Mentor CLI")


@app.command()
def ingest(path: str = ".") -> None:
    """Ingest and index a repository."""
    typer.echo("Not implemented yet.")


@app.command()
def analyze() -> None:
    """Analyze the ingested repository."""
    typer.echo("Not implemented yet.")


@app.command()
def review() -> None:
    """Run an engineering review of the repository."""
    typer.echo("Not implemented yet.")


@app.command()
def explain(symbol: str) -> None:
    """Explain a symbol, concept, or recommendation."""
    typer.echo("Not implemented yet.")


@app.command()
def suggest() -> None:
    """Suggest engineering improvements."""
    typer.echo("Not implemented yet.")


@app.command()
def refactor(target: str) -> None:
    """Propose a guided refactor for a target symbol/module."""
    typer.echo("Not implemented yet.")


@app.command()
def apply() -> None:
    """Apply an approved patch proposal."""
    typer.echo("Not implemented yet.")


@app.command()
def undo() -> None:
    """Undo the most recently applied patch."""
    typer.echo("Not implemented yet.")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
```

Add the console-script entry point in `pyproject.toml` under the `[project.scripts]` section (create it if missing):

```toml
[project.scripts]
mentor = "mentor.presentation.cli:main"
```

Then re-sync so the script is installed into the environment:
```
uv sync
```

**Expected result:** `uv run mentor --help` lists all 8 commands (`ingest`, `analyze`, `review`, `explain`, `suggest`, `refactor`, `apply`, `undo`).

### Subtask 1.11 — Full Verification Pass

Run each command below from the repo root and confirm the expected result before moving on:

| Command | Expected result |
|---|---|
| `uv sync` | Completes with no errors |
| `uv run mentor --help` | Shows CLI help with all 8 stub commands |
| `uv run mentor review` | Prints `Not implemented yet.` |
| `uv run pytest` | `1 passed` |
| `uv run ruff check .` | No errors (warnings acceptable) |
| `uv run mypy src` | No hard errors |

### Subtask 1.12 — Commit the Scaffold

```
git add -A
git commit -m "Bootstrap project: uv src-layout, dependencies, tooling, CLI skeleton"
```

### Definition of Done — Task 1

- [ ] `uv --version`, `python --version`, `git --version`, `ollama --version` all succeed.
- [ ] At least one Ollama model has been pulled.
- [ ] `pyproject.toml` exists with `[project.scripts]`, `[tool.ruff]`, `[tool.mypy]`, `[tool.pytest.ini_options]` sections.
- [ ] `src/mentor/` contains every folder listed in Subtask 1.3, each with `__init__.py`.
- [ ] `tests/` mirrors the same structure.
- [ ] `uv.lock` exists and is committed.
- [ ] `.env.example` and `.gitignore` exist; no real `.env` is committed.
- [ ] `.pre-commit-config.yaml` exists and `pre-commit install` has been run.
- [ ] All six checks in Subtask 1.11 pass.
- [ ] Changes are committed to git.

---

## Task 2 — Domain Layer Skeleton (entities only, no behavior)

**Goal:** Create the domain entities from the [Domain Model](../architecture/Phase_2_Domain_Model.md) as plain, framework-free Pydantic models — no orchestration, no persistence, no LLM calls.

- 2.1 In `domain/shared/`, define common value types (IDs, timestamps, enums for `severity`, `status`).
- 2.2 In `domain/mentor_session/`, define `MentorSession` and `SessionWorkspace` (workspace holds *references* — IDs — not owned copies, per the domain invariants).
- 2.3 In `domain/engineering_task/`, define `EngineeringTask` and `TaskContext`.
- 2.4 In `domain/repository/`, define `RepositoryKnowledge`.
- 2.5 In `domain/recommendation/`, define `Finding`, `Recommendation`, `PatchProposal`, `VerificationResult` (field tables are in the [Engineering Handbook](../engineering/engineering-handbook.md#artifact-contracts-typed-schemas)).
- 2.6 In `domain/insight/`, define `EngineeringInsight`.
- 2.7 Add unit tests under `tests/domain/` that construct one instance of each entity and assert required fields are enforced (e.g. missing required field raises a `pydantic.ValidationError`).

**Definition of Done:** every entity from the Domain Model doc exists as a typed class; `uv run pytest tests/domain` passes; no entity imports anything from `application/`, `reasoning/`, `execution/`, or `infrastructure/`.

---

## Task 3 — Configuration & Logging Infrastructure

- 3.1 In `infrastructure/`, add a `Settings` class (via `pydantic-settings`) reading from `.env`, exposing `ollama_host`, `ollama_model`, `log_level`.
- 3.2 Configure `structlog` once at CLI startup (in `presentation/cli.py`) using `log_level` from `Settings`.
- 3.3 Add a smoke test that reads `Settings()` with a temp `.env` and asserts values load correctly.

**Definition of Done:** `Settings()` loads from `.env.example`-shaped input; a log line emitted via `structlog` appears as structured (JSON or key=value) output.

---

## Task 4 — CLI Skeleton Wiring

- 4.1 Replace the "Not implemented yet." bodies from Task 1 one command at a time, wiring each to a not-yet-implemented `SessionManager`/`Orchestrator` call behind a clear `NotImplementedError` marker, so command signatures (arguments, options) are finalized before Task 5.
- 4.2 Add `--session <id>` global option groundwork (even if unused) so resuming a session is possible later without a breaking CLI change.

**Definition of Done:** all 8 commands have finalized argument signatures matching the [PRD](../architecture/Phase_0_PRD_AI_Software_Engineering_Mentor.md#cli-commands-initial); `--help` output reviewed against the PRD command list.

---

## Task 5 — Session & Task Lifecycle (Application Layer)

- 5.1 Implement `SessionManager` (create new session / resume by ID).
- 5.2 Implement in-memory `SessionWorkspace` operations (add reference, get references) — no persistence yet (Task 11 adds that).
- 5.3 Implement `TaskContext` builder: assembles CLI args + config + current `SessionWorkspace` snapshot into an immutable object.
- 5.4 Unit tests: creating two tasks in the same session share workspace references; a new session starts with an empty workspace.

**Definition of Done:** a script/test can create a session, run two fake tasks, and show the second task sees data the first task published to the workspace.

---

## Task 6 — Repository Intelligence (Deterministic Analysis)

- 6.1 Filesystem scanner (`pathlib`) producing a file list respecting `.gitignore`.
- 6.2 Git metadata reader (`GitPython`) — current branch, last commit, changed files (read-only, no writes).
- 6.3 Tree-sitter integration: parse source files into ASTs, build a basic symbol index (functions/classes per file).
- 6.4 Assemble the above into a `RepositoryKnowledge` instance (Task 2's entity).

**Definition of Done:** running the scanner against this repo (or a small demo repo) produces a non-empty `RepositoryKnowledge` object with file list, symbols, and git metadata populated.

---

## Task 7 — Model Provider Abstraction

- 7.1 Define an `IModelProvider` protocol/ABC (`chat`/`generate` methods).
- 7.2 Implement `OllamaProvider` using the `ollama` package, reading host/model from `Settings`.
- 7.3 Jinja2 prompt template loader reading from `infrastructure/prompts/`.
- 7.4 Structured-output parsing: given a raw LLM string response, parse into a Pydantic model, raising a typed exception (e.g. `PromptParseException`) on schema mismatch.

**Definition of Done:** a manual smoke script sends a trivial prompt to Ollama and gets back a parsed Pydantic object (or a clear parse error) — proves the LLM path works end-to-end before any reasoning module depends on it.

---

## Task 8 — Reasoning Modules (MVP Set)

- 8.1 `ArchitectureReviewer` — emits `Finding`/`Recommendation` for structural issues.
- 8.2 `CodeReviewer` — emits `Finding`/`Recommendation` for SOLID/code-smell issues.
- 8.3 `ConceptTeacher` — emits `EngineeringInsight` for `mentor explain <concept>`.
- 8.4 `RefactoringPlanner` — emits `PatchProposal` from an accepted `Recommendation`.

Each module: stateless function/class, takes `TaskContext` in, returns typed artifacts out, never calls another reasoning module directly (per the Handbook's anti-patterns list).

**Definition of Done:** each module has at least one unit test using a mocked `IModelProvider` returning canned JSON, proving artifact parsing works without a live LLM call.

---

## Task 9 — Orchestrator + Knowledge Synthesizer

- 9.1 `WorkflowOrchestrator`: given a command name, selects and runs the right reasoning modules in order.
- 9.2 `ReviewWorkflow`: repository scan → architecture review → code review → teaching → synthesis (per the Handbook's example flow).
- 9.3 `ExplainWorkflow`: concept/recommendation → `ConceptTeacher` → synthesis.
- 9.4 `KnowledgeSynthesizer`: merges/deduplicates artifacts, updates `SessionWorkspace`, produces an `EngineeringReport`.

**Definition of Done:** `uv run mentor review` on a demo repo produces a printed report containing at least one `Finding`, `Recommendation`, and `EngineeringInsight`, end-to-end through real (not mocked) modules using the local Ollama model.

---

## Task 10 — Execution Modules & Guided Apply Flow

- 10.1 `GitExecutor` (branch/diff/apply/commit helpers), `ASTRefactorTool` or simple text-patch applier.
- 10.2 CLI approval prompt: show Problem → Why → Trade-offs → Files affected → `(Y/N)` before any write.
- 10.3 `mentor apply`: applies the most recent approved `PatchProposal`.
- 10.4 `mentor undo`: reverts the most recently applied patch (via git).
- 10.5 `VerificationResult`: run `pytest`/`ruff` on the target repo after applying, report pass/fail.

**Definition of Done:** on a disposable demo repo, `mentor refactor <target>` → approve → `mentor apply` produces a real file change + git commit; `mentor undo` reverts it cleanly.

---

## Task 11 — Persistence (SQLite)

- 11.1 SQLite schema for `MentorSession`/`EngineeringTask` metadata (per [technical-decisions.md](../engineering/techincal-decisions.md#persistence) — metadata only, not embeddings).
- 11.2 Repository interfaces (`ISessionRepository`, etc.) + SQLite implementations, injected via constructor (no DI framework, per ADR/technical decisions).

**Definition of Done:** stopping and restarting the CLI, then `mentor --session <id> ...`, resumes a prior session's workspace references from SQLite.

---

## Task 12 — Testing & Phase 0 Definition-of-Done Validation

- 12.1 Fill out unit test coverage for domain entities, synthesizer merge/dedupe logic, and orchestrator step sequencing.
- 12.2 Integration test: `mentor review` against a small fixture repo checked into `tests/fixtures/`.
- 12.3 Scenario test: `mentor review` → `mentor explain recommendation <id>` → `mentor refactor` → `mentor apply` in one session, asserting the workspace evolves as expected.
- 12.4 Manually walk through the [PRD's Definition of Done](../architecture/Phase_0_PRD_AI_Software_Engineering_Mentor.md#definition-of-done) checklist end-to-end and confirm every bullet is satisfied.

**Definition of Done:** all bullets in the PRD's "Definition of Done" section are demonstrably true on a real (non-toy) repository.

---

## Open Questions

_(Add items here if something in this plan turns out to be ambiguous or contradicted by the source docs — do not silently resolve conflicts by guessing.)_

- None yet.
