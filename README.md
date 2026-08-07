# AI Software Engineering Mentor (CLI)

> A production-oriented, CLI-first AI mentor that teaches software engineering while safely improving real codebases — not just another code-generation agent.

This README is the **single source of truth for quick context**. It summarizes everything in [docs/](docs/) so contributors and AI agents can make small/medium decisions without re-reading the full architecture docs. For deep detail or edge cases, follow the links to the source documents.

---

## 1. What This Project Is

**Vision:** Build a CLI-based AI mentor centered on **Mentor Sessions**. A session contains multiple **Engineering Tasks** that progressively build a developer's understanding while keeping the human in control of every repository change.

**Primary goal:** Teach software engineering — explain _why_ a change matters (principle, trade-offs), not just apply it.

**Secondary goal:** Resume-quality showcase of multi-agent systems, Clean Architecture, SOLID, and AI orchestration.

**Target users:** Junior engineers (0–5 yrs), students, career switchers; secondarily mentors, small teams, OSS contributors.

Every recommendation follows this fixed educational flow:

```
Problem → Why it matters → Engineering principle → Trade-offs → Suggested implementation → Files affected → (optional) Apply?
```

Full detail: [Phase 0 — PRD](docs/architecture/Phase_0_PRD_AI_Software_Engineering_Mentor.md)

### Product Principles (non-negotiable)

- **Teach Before Automating** — explain why before suggesting/applying.
- **Human-in-the-Loop** — no repo modification without explicit approval.
- **Engineering First** — optimize for maintainability/readability over "just works."
- **Extensible by Design** — new agents/tools/providers pluggable with minimal changes.
- **KISS** — simplicity over unnecessary abstraction.
- **Learning Compounds Within a Session** — insights accumulate across tasks in one session, never persisted across sessions (MVP).

### MVP Scope (in) vs Non-Goals (out)

**In scope:** repo ingestion/indexing, code Q&A (`mentor explain`, `mentor ask`), SOLID/code-smell review, architecture review, guided (approve-before-apply) refactoring, learning mode explanations.

**Explicitly out of scope for now:** IDE plugins, browser automation, PR creation, autonomous feature implementation, multi-repo orchestration, team collaboration, cloud deployment, voice interfaces, long-term/cross-session memory, CI/CD integration.

### CLI Surface (initial)

```
mentor ingest .
mentor analyze
mentor review
mentor explain <symbol>
mentor suggest
mentor refactor
mentor apply
mentor undo
```

Every command creates exactly **one Engineering Task** in the active Mentor Session.

---

## 1.1 Run Locally with Ollama

These steps start the mentor from a fresh clone using a local Ollama model. The
project is tested with Python 3.13 and `uv`; run the commands from the cloned
repository root (the directory containing `pyproject.toml`).

### Prerequisites

Install the following tools before continuing:

- Python 3.13 or newer
- [`uv`](https://docs.astral.sh/uv/)
- Git
- [Ollama](https://ollama.com/download)

Verify the installations:

```powershell
python --version
uv --version
git --version
ollama --version
```

### Install the project

```powershell
git clone <repository-url>
cd <repository-directory>
uv sync
```

`uv sync` creates or updates the project virtual environment and installs the
locked runtime and development dependencies.

### Start Ollama and download a 7–8B model

Start Ollama if it is not already running. On Windows, the Ollama desktop
application normally starts the local service automatically. Alternatively,
run this in a separate terminal:

```powershell
ollama serve
```

Download one general-purpose model in the 7–8B range. For example:

```powershell
ollama pull llama3.1:8b
```

Other compatible models can be used; the value in `OLLAMA_MODEL` must exactly
match the model tag shown by `ollama list`.

Confirm the model is available:

```powershell
ollama list
```

### Configure the local provider

Copy the example configuration and select Ollama as the provider:

```powershell
Copy-Item .env.example .env
```

Then edit `.env` so it contains values similar to:

```dotenv
OLLAMA_HOST=http://localhost:11434
OLLAMA_MODEL=llama3.1:8b
MODEL_PROVIDER=ollama
LOG_LEVEL=INFO
```

Keep `.env` local and do not commit it. The default provider is `mock`, which
is useful for deterministic tests but does not call Ollama.

### Run the CLI

Check the available commands:

```powershell
uv run mentor --help
```

Run a local review or explanation from the repository root:

```powershell
uv run mentor review
uv run mentor explain "dependency injection"
```

To propose a refactor, specify a target symbol or module. The proposal is
stored locally and is not applied automatically:

```powershell
uv run mentor refactor "src/mentor/presentation/cli.py"
```

Applying a proposal requires explicit confirmation. Use `--yes` only when the
patch has been reviewed:

```powershell
uv run mentor apply --repo .
uv run mentor undo --repo .
```

### Run checks

```powershell
uv run pytest -q
uv run ruff check mentor tests
uv run mypy mentor
```

If Ollama is unavailable, set `MODEL_PROVIDER=mock` in `.env` to exercise the
CLI without making model requests.

---

## 2. Domain Model (the vocabulary — use these exact names)

```
MentorSession (aggregate root)
 ├─ SessionWorkspace              (shared, session-scoped, references-only)
 ├─ EngineeringTask                (one per CLI command; immutable once complete)
 │    ├─ RepositoryKnowledge       (task-scoped; regenerated; NEVER reused across sessions)
 │    ├─ Finding                   (observed fact, no action implied)
 │    ├─ Recommendation            (suggested action; belongs only to its task)
 │    ├─ EngineeringInsight        (educational: explanation/rationale/trade-offs/principles)
 │    └─ PatchProposal
 └─ EngineeringReport
```

**Key invariants:**

- A `MentorSession` owns many `EngineeringTask`s; each CLI command = exactly one task.
- `RepositoryKnowledge` is **task-scoped** — never trusted/reused across sessions, may regenerate within a session.
- `SessionWorkspace` is **session-scoped**, shared across tasks, **references** artifacts (doesn't own them), destroyed when session ends.
- Reasoning modules are **stateless** and never call each other directly.
- A `Finding` never recommends an action; a `Recommendation` is the actionable follow-up.
- `EngineeringInsight` is generated independently of recommendations (e.g. `mentor explain <concept>` or "Explain Recommendation #4").
- If an implementation detail conflicts with the domain model, **fix the implementation, not the model**.

Full detail: [Phase 2 — Domain Model](docs/architecture/Phase_2_Domain_Model.md)

---

## 3. Architecture (component map + request lifecycle)

> **Agent vocabulary:** this is a multi-agent architecture even though it doesn't depend on an agent framework (see §4). Reading the component map through that lens: the **Orchestrator is the supervisor agent** — it decomposes each task, delegates to specialists, and enforces tool/context policy. Each **Reasoning Module is a specialist agent** with a single domain and its own governed toolset. The **Knowledge Synthesizer is the reviewer agent** — it aggregates and deduplicates specialist output before it reaches the user. The **Execution Modules are the deterministic tool layer** the agents are authorized to invoke.

```
CLI
 │
 ▼
Mentor Session ── Session Workspace (shared knowledge, session-lived)
 │
 ▼
Engineering Task
 │
 ▼
Supervisor Agent (Workflow Orchestrator) ── decomposes the task, selects which specialist agent (workflow) to delegate to, builds immutable Task Context
 │
 ├─► Specialist Agents (stateless reasoning modules: ArchitectureReviewer, CodeReviewer, TeachingModule, RefactoringPlanner)
 │        │  emit typed artifacts (Finding, Recommendation, EngineeringInsight, PatchProposal, VerificationResult)
 │        ▼
 ├─► Reviewer Agent (Knowledge Synthesizer) ── merges/deduplicates artifacts → updates Session Workspace → produces report
 │
 └─► Execution Modules (Filesystem, Git, AST, Test Runner, Patch Applier) — the agents' governed tools; actions only, no reasoning
```

**Two context scopes — don't confuse them:**
| Scope | Lifetime | Mutability |
|---|---|---|
| `TaskContext` | One Engineering Task | Immutable |
| `SessionWorkspace` | One Mentor Session | Evolves across tasks, never reused across sessions |

**Dependency direction (strict):**

```
Presentation → Application → Domain ← Infrastructure
```

Domain depends on nothing. Reasoning modules never call each other — they only communicate via the Knowledge Synthesizer + Session Workspace.

Full detail: [Phase 1 — High-Level Architecture](docs/architecture/Phase_1_High_Level_Architecture_v2_Rewrite.md)

### Proposed Package Structure

```
mentor/
├── presentation/       # CLI handlers, I/O, report formatting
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
├── execution/           # Git, AST, filesystem, test runner (tools, no LLMs)
├── reasoning/           # LLM-calling modules (Reviewers, Teachers, Analyzers)
├── infrastructure/      # Model providers, prompt templates, config
└── tests/
```

**Typed artifacts only** — reasoning modules must emit `Finding` / `Recommendation` / `EngineeringInsight` / `PatchProposal` / `VerificationResult` schemas (Pydantic models), never free-form text or `Map<string,object>`.

Full detail: [Phase 3 — Component Design & Interfaces](docs/architecture/Phase_3_Component_Design_and_Interfaces.md) · [Engineering Handbook](docs/engineering/engineering-handbook.md) (artifact field tables, prompt engineering rules, naming cheat-sheet)

### Golden Rules (frequently needed, easy to violate by accident)

1. **LLMs never mutate state.** They only return text/JSON → parsed into typed artifacts. All state changes are explicit application-layer code.
2. **Filtered context only.** Never dump the whole repo/session into a prompt — Orchestrator selects what's relevant.
3. **No cross-module calls.** Reasoning modules read/write only through the Knowledge Synthesizer.
4. **One orchestrator (supervisor agent) per task** owns the execution plan; modules don't self-schedule.
5. **Every specialist agent (workflow) produces an educational artifact**, not just a code change.
6. **Human approval required** before any patch is applied.
7. **Structured logging is mandatory** for every agent step (task/module/event correlation IDs).

---

## 4. Technology Stack (approved — see [technical-decisions.md](docs/engineering/techincal-decisions.md) for rationale)

| Concern                      | Choice                                                                               |
| ---------------------------- | ------------------------------------------------------------------------------------ |
| Language                     | Python 3.13                                                                          |
| Package/venv manager         | uv                                                                                   |
| CLI framework                | Typer                                                                                |
| Dependency Injection         | Manual constructor injection (no DI framework)                                       |
| Configuration                | pydantic-settings + `.env`                                                           |
| Logging                      | Python `logging` + `structlog`                                                       |
| LLM runtime (initial)        | Ollama (local-first, privacy); OpenAI/Claude/Gemini deferred behind `IModelProvider` |
| Agent framework               | **None** for MVP — no third-party agent framework (LangGraph/CrewAI/AutoGen). The multi-agent *architecture* (supervisor/specialist/reviewer roles, see §3) is implemented directly in the custom Orchestrator/Workflow layer, which is sufficient for the current scope. |
| Prompt templates             | Jinja2, stored in `infrastructure/prompts/`, version-controlled                      |
| Structured output validation | Pydantic                                                                             |
| Code parsing                 | Tree-sitter                                                                          |
| Filesystem                   | `pathlib`                                                                            |
| Git                          | GitPython                                                                            |
| Persistence                  | SQLite (metadata only; repo understanding is regenerated, not embedded)              |
| Testing                      | pytest (unit → workflow → integration, in that priority)                             |
| Linting/format/types         | Ruff, Ruff Format, mypy, pre-commit (Black/Flake8/isort intentionally omitted)       |
| Docs                         | Markdown + Mermaid + ADRs                                                            |

**Deliberately deferred (don't introduce without an ADR):** LangGraph, CrewAI, AutoGen, vector DB / hybrid retrieval, PostgreSQL, Redis, OpenTelemetry.

**Repository analysis is 100% deterministic for MVP** (AST/symbol/dependency graphs via Tree-sitter) — no embeddings/semantic retrieval yet (planned for Iteration 2).

### Roadmap (Iterations, from technical-decisions.md)

1. **Repository Intelligence** (current) — AST parsing, symbol indexing, dependency graphs, engineering workflows.
2. **Semantic Repository Search** — chunking, embeddings, vector DB, hybrid retrieval (Context Builder evolves; reasoning modules unchanged).
3. **Engineering Memory** — session/repo memory, user learning history, personalized explanations.
4. **Production Scale** — cloud model providers, OpenTelemetry, PostgreSQL, distributed execution.

---

## 5. Coding Standards (quick reference — full detail in [coding-practices.md](docs/engineering/coding-practices.md))

**Priority order when making decisions:** Correctness → Readability → Maintainability → Testability → Performance.

- SOLID always; prefer composition over inheritance; DRY but not after a single usage (avoid premature abstraction); KISS/YAGNI.
- Functions: 5–30 lines, one logical operation, early returns, max nesting depth ~3, no boolean parameters, no long parameter lists (use request objects).
- Naming: descriptive vars, plural collections, boolean prefixes (`is/has/can/should`), verb methods, noun classes, `Async` suffix for async methods, named constants (no magic values).
- Comments explain **why**, not what.
- Never swallow exceptions — log and rethrow (or handle explicitly with a typed exception).
- Logging: log business events, failures, external calls; never log secrets/PII/passwords.
- Favor Factory pattern for interchangeable implementations (model providers, exporters, parsers) — not for single-implementation objects.
- One class per file; class size ~100–300 lines, split before ~500.
- Method order in a class: fields → constructor → public methods → private/helper methods.
- Commit messages describe intent (e.g. "Implement JWT authentication"), not vague filler ("fix", "update").

---

## 6. Where to Look for What

| Question                                                                                                   | Document                                                                                                |
| ---------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| What are we building and why?                                                                              | [Phase 0 — PRD](docs/architecture/Phase_0_PRD_AI_Software_Engineering_Mentor.md)                        |
| What are the core entities & their ownership rules?                                                        | [Phase 2 — Domain Model](docs/architecture/Phase_2_Domain_Model.md)                                     |
| How do components fit together / request lifecycle?                                                        | [Phase 1 — High-Level Architecture](docs/architecture/Phase_1_High_Level_Architecture_v2_Rewrite.md)    |
| Package layout, interfaces, artifact contracts, 4-week plan?                                               | [Phase 3 — Component Design & Interfaces](docs/architecture/Phase_3_Component_Design_and_Interfaces.md) |
| Vision + architecture + artifact schemas + prompt engineering + observability + anti-patterns, all in one? | [Engineering Handbook](docs/engineering/engineering-handbook.md)                                        |
| Approved libraries/frameworks and why?                                                                     | [Technical Decisions](docs/engineering/techincal-decisions.md)                                          |
| General code style (naming, SRP, error handling, etc.)?                                                    | [Coding Practices](docs/engineering/coding-practices.md)                                                |
| Step-by-step task list to actually build Phase 0?                                                          | [Phase 0 Implementation Plan](docs/planning/Phase_0_Implementation_Plan.md)                             |
| Bootstrap-specific decisions (src layout, Ollama client, Tree-sitter grammars, version pinning)?           | [ADR-0001](docs/adr/ADR-0001-project-bootstrap-and-dependency-strategy.md)                              |

---

## 7. Anti-Patterns to Avoid (from the Handbook — check before proposing a design)

- Embedding LLM logic directly in the Domain layer.
- Global/shared mutable state outside `SessionWorkspace`.
- Reasoning modules calling each other directly (must go through the Synthesizer).
- Hardcoding secrets/paths into prompts.
- Catch-all "helper"/"utils" modules with mixed responsibilities.
- Bypassing the Orchestrator to call executors directly.
- Stringly-typed artifacts (`Map<string, object>`) instead of typed schemas.

---

## 8. Project Status

Architecture and domain modeling (Phases 0–3) are finalized for the MVP. Implementation has not yet started — `src/` does not exist yet. The authoritative, task-by-task build plan is [Phase 0 Implementation Plan](docs/planning/Phase_0_Implementation_Plan.md) (start with Task 1 — Project Bootstrap & Dependency Setup); it supersedes the high-level four-week outlines in [Phase 3](docs/architecture/Phase_3_Component_Design_and_Interfaces.md#four-week-implementation-plan) / [Engineering Handbook](docs/engineering/engineering-handbook.md#checklists--roadmap) for day-to-day execution.

**Definition of Done for Phase 0 MVP:** a user can point the CLI at a repository, ask architectural questions, receive engineering-focused explanations, receive prioritized improvement suggestions, approve safe refactors, and understand _why_ each recommendation improves the software.
