# Technology Stack & Technical Decisions

> Status: Finalized (MVP)
>
> This document defines the approved technologies, libraries, tooling,
> and implementation decisions for the project.
>
> It complements the Architecture and Engineering Handbook by specifying
> **how** the system will be implemented, while remaining consistent with
> the project's architectural principles.
>
> Unless superseded by an ADR, all contributors should follow this document.

---

# Guiding Principles

Technology choices are evaluated in the following order:

1. Simplicity
2. Maintainability
3. Extensibility
4. Developer Experience
5. Community Adoption
6. Performance

Avoid introducing frameworks solely because they are popular.

Every dependency should solve a real engineering problem.

---

# Core Language

| Technology          | Decision    |
| ------------------- | ----------- |
| Language            | Python 3.13 |
| Package Manager     | uv          |
| Virtual Environment | uv          |

## Why

- Modern typing support
- Excellent AI ecosystem
- Fast iteration
- Cross-platform CLI support

---

# CLI

| Technology    | Decision |
| ------------- | -------- |
| CLI Framework | Typer    |

## Why

- Type-safe commands
- Automatic help generation
- Excellent developer experience
- Built on Click
- Minimal boilerplate

---

# Dependency Injection

| Technology | Decision                     |
| ---------- | ---------------------------- |
| DI         | Manual Constructor Injection |

Frameworks intentionally avoided.

Examples:

- dependency-injector
- punq
- wired

## Why

- Better understanding of architecture
- Explicit dependencies
- Easier debugging
- No framework lock-in
- Educational value

---

# Configuration

| Technology    | Decision          |
| ------------- | ----------------- |
| Configuration | pydantic-settings |
| Environment   | .env              |

Configuration should be strongly typed.

---

# Logging

| Technology         | Decision       |
| ------------------ | -------------- |
| Logging            | Python logging |
| Structured Logging | structlog      |

Future

- OpenTelemetry (if required)

---

# AI Layer

## Model Runtime

| Technology      | Decision |
| --------------- | -------- |
| Initial Runtime | Ollama   |

Future providers

- OpenAI
- Claude
- Gemini

The application communicates only through:

```
IModelProvider
```

Provider SDKs remain infrastructure concerns.

---

# Agent Framework

## Decision

No agent framework for the MVP.

Examples intentionally deferred:

- LangGraph
- CrewAI
- AutoGen

## Why

The project already defines:

- Workflow Orchestrator
- Engineering Workflows
- Reasoning Modules
- Knowledge Synthesizer

An external orchestration framework would duplicate these abstractions.

Future adoption should occur only if it provides measurable value
(checkpointing, distributed execution, workflow persistence, etc.).

---

# Prompt Management

| Technology       | Decision |
| ---------------- | -------- |
| Prompt Templates | Jinja2   |

Reasons

- Version control
- Reusability
- Easier testing
- Separation from Python code

---

# Structured Outputs

| Technology | Decision |
| ---------- | -------- |
| Validation | Pydantic |

Reasoning modules should return structured domain models instead of raw
Markdown whenever possible.

---

# Repository Intelligence

## Parser

Tree-sitter

## Filesystem

pathlib

## Git Operations

GitPython

## Repository Analysis

The MVP relies entirely on deterministic repository analysis.

Examples

- AST parsing
- Symbol indexing
- Dependency graphs
- Import graphs
- Repository metadata

Semantic retrieval is intentionally deferred.

---

# Persistence

| Technology | Decision |
| ---------- | -------- |
| Database   | SQLite   |

SQLite stores project metadata and future session data.

Repository understanding is generated from analysis rather than stored as
embeddings.

---

# Testing

| Technology     | Decision |
| -------------- | -------- |
| Test Framework | pytest   |

Testing priorities

1. Unit Tests
2. Workflow Tests
3. Integration Tests

Coverage goals will evolve after the MVP.

---

# Documentation

Markdown

Mermaid

Architecture Decision Records (ADR)

Diagrams should use Mermaid unless another format provides significant
advantages.

---

# Code Quality

| Purpose       | Tool        |
| ------------- | ----------- |
| Linting       | Ruff        |
| Formatting    | Ruff Format |
| Type Checking | mypy        |
| Git Hooks     | pre-commit  |

Black, Flake8 and isort are intentionally omitted because Ruff replaces
their functionality.

---

# Project Layout

```
docs/
src/
tests/
scripts/
```

Implementation follows the repository structure defined by the
Engineering Handbook.

---

# Versioning Strategy

Prefer stable releases.

Avoid pre-release dependencies unless required.

Pin major versions.

Review dependency upgrades periodically.

---

# Deferred Technologies

These technologies are intentionally excluded from the MVP.

| Technology       | Reason                                               |
| ---------------- | ---------------------------------------------------- |
| LangGraph        | Custom orchestrator sufficient for current workflows |
| CrewAI           | Architecture already defines orchestration model     |
| AutoGen          | Not required for deterministic workflows             |
| Vector Database  | Semantic retrieval not required initially            |
| Hybrid Retrieval | Deferred until natural-language repository queries   |
| PostgreSQL       | SQLite sufficient for single-user CLI                |
| Redis            | No distributed execution or caching requirements     |
| OpenTelemetry    | Deferred until production observability requirements |

---

# Evolution Roadmap

## Iteration 1 — Repository Intelligence (Current)

Focus

- Repository analysis
- AST parsing
- Symbol indexing
- Dependency graphs
- Engineering workflows

No semantic retrieval.

---

## Iteration 2 — Semantic Repository Search

Planned additions

- Code chunking
- Embeddings
- Vector database
- Hybrid retrieval
- Context ranking

Reasoning modules remain unchanged.

Only the Context Builder evolves.

---

## Iteration 3 — Engineering Memory

Potential additions

- Session memory
- Repository memory
- User learning history
- Personalized explanations

---

## Iteration 4 — Production Scale

Potential additions

- Cloud model providers
- LangGraph Runtime (if justified)
- OpenTelemetry
- PostgreSQL
- Distributed execution

---

# Decision Philosophy

Technology choices are driven by architecture rather than trends.

New dependencies should satisfy at least one of the following:

- Simplify implementation
- Improve maintainability
- Improve developer experience
- Enable a new capability
- Replace a clearly inferior solution

If none apply, prefer the existing solution.

---

# Definition of Done

A technology may be adopted only when:

- Its purpose is clearly documented.
- Alternatives have been considered.
- It aligns with the architecture.
- It does not introduce unnecessary coupling.
- It can be replaced with reasonable effort.
