# Phase 0 -- Product Requirements Document (PRD)

## Project Name

**AI Software Engineering Mentor (CLI)**

---

# Vision

Build a production-oriented AI Software Engineering Mentor centered
around **Mentor Sessions**. A session contains multiple Engineering
Tasks that progressively build understanding while keeping the human in
control.

The primary objective is **teaching software engineering**, not simply
generating code.

---

# Problem Statement

Junior engineers often receive recommendations such as:

- "Extract this service."
- "This violates SOLID."
- "Split this module."
- "Use dependency injection."

These recommendations rarely explain _why_ they improve the system.

Existing AI coding assistants focus primarily on code generation rather
than engineering education and architectural reasoning.

---

# Primary Goal

Help developers build better software engineering instincts by analyzing
real repositories, explaining design trade-offs, and applying safe,
approved improvements.

---

# Secondary Goal

Serve as a resume-quality showcase demonstrating:

- Multi-agent systems
- Clean Architecture
- SOLID principles
- Production-ready software design
- AI orchestration
- Extensible tooling

---

# Target Users

## Primary

- Junior Software Engineers (0--5 years)
- Students
- Career switchers

## Secondary

- Engineering mentors
- Small software teams
- Open-source contributors

---

# Product Principles

## Teach Before Automating

Every recommendation must explain **why** before suggesting or applying
changes.

## Human-in-the-Loop

No repository modification occurs without explicit approval.

## Engineering First

Optimize for maintainability, readability, modularity, and architectural
quality---not just producing working code.

## Extensible by Design

New agents, tools, analyzers, and LLM providers should be addable with
minimal changes.

## KISS

Prefer simple, understandable implementations over unnecessary
complexity.

---

# Core Value Proposition

Every recommendation follows the same educational flow:

1.  Problem
2.  Why it matters
3.  Engineering principle involved
4.  Trade-offs
5.  Suggested implementation
6.  Files affected
7.  Optional automated refactor

Example:

    Problem:
    UserService contains 1,200 lines.

    Why:
    Violates Single Responsibility Principle.

    Trade-offs:
    Smaller services improve maintainability and testing but increase the number of classes.

    Recommendation:
    Split into:

    - AuthenticationService
    - ProfileService
    - NotificationService

    Apply changes? (Y/N)

---

# MVP Scope

## Repository Understanding

The system can:

- Open or clone repositories
- Index project structure
- Understand architecture
- Build repository knowledge
- Explain request and dependency flow

Example:

    mentor explain authentication

---

## Code Understanding

Answer repository questions:

    mentor explain UserService

    mentor ask "How does login work?"

    mentor ask "Where is caching implemented?"

---

## Software Engineering Review

Detect:

- SOLID violations
- Long methods
- God classes
- Tight coupling
- Duplicate code
- Dead code
- Poor naming
- Layer violations
- Cyclic dependencies

---

## Architecture Review

Suggest improvements such as:

- Folder restructuring
- Better modularity
- Dependency inversion
- Interface extraction
- Feature-based organization
- Clearer domain boundaries
- Service decomposition

---

## Guided Refactoring

Instead of silently editing code, present:

    Problem

    ↓

    Why

    ↓

    Trade-offs

    ↓

    Benefits

    ↓

    Files affected

    ↓

    Approve?

    (Y/N)

---

## Learning Mode

Every recommendation includes:

- Definition
- Current implementation
- Improved implementation
- Advantages
- Possible disadvantages
- Relevant engineering principle

---

# CLI Commands (Initial)

    mentor ingest .

    mentor analyze

    mentor review

    mentor explain <symbol>

    mentor suggest

    mentor refactor

    mentor apply

    mentor undo

---

# Non-Goals (Phase 0)

The following are intentionally out of scope:

- IDE plugins
- Browser automation
- Pull request creation
- Autonomous feature implementation
- Multi-repository orchestration
- Team collaboration
- Cloud deployment
- Voice interfaces

---

# Functional Requirements

The application must:

- Analyze local Git repositories
- Understand project structure
- Produce architecture recommendations
- Explain every recommendation
- Generate safe refactoring plans
- Apply approved changes
- Undo applied changes
- Support multiple LLM providers through abstraction

---

# Non-Functional Requirements

- CLI-first experience
- Cross-platform
- Provider agnostic
- Structured logging
- Deterministic workflows where possible
- Configurable model selection
- Configurable token limits
- Testable architecture
- Reversible repository changes

---

# Constraints

- Python implementation
- Local repositories only
- Single-user operation
- Human approval required before edits
- Educational output is mandatory

---

# Success Metrics

A successful Phase 0 MVP should enable a user to:

- Analyze an unfamiliar repository
- Understand system architecture
- Identify maintainability issues
- Learn the engineering rationale behind recommendations
- Apply safe refactors with confidence

---

# Deliverables

- CLI application
- Repository analysis pipeline
- Engineering review workflow
- Guided refactoring workflow
- Educational explanation engine
- Initial multi-agent orchestration design (implemented in later
  phases)

---

# Out of Scope for Future Phases

Later phases may introduce:

- Web UI
- IDE integrations
- GitHub Pull Requests
- Playwright automation
- Autonomous implementation
- Long-term memory
- Team collaboration
- CI/CD integration

---

# Definition of Done

Phase 0 is complete when a user can:

1.  Point the CLI at a repository.
2.  Ask architectural questions.
3.  Receive engineering-focused explanations.
4.  Receive prioritized improvement suggestions.
5.  Approve safe refactors.
6.  Understand _why_ each recommendation improves the software.

# Phase 0 -- Product Requirements Document (PRD) v2

## Project Name

**AI Software Engineering Mentor (CLI)**

> Revision: Incorporates insights from Phase 2 domain modeling.

---

## Vision

Build a production-oriented AI Software Engineering Mentor centered
around **Mentor Sessions**. A session contains multiple Engineering
Tasks that progressively build understanding while keeping the human in
control.

## Product Model

    Mentor Session
     ├─ Engineering Task
     ├─ Engineering Task
     ├─ Engineering Task
     └─ Session Summary

## New Product Principles

- Teach Before Automating
- Learning Compounds Within a Session
- Human-in-the-Loop
- Engineering First
- Extensible by Design
- KISS

## Repository Understanding

Repository knowledge is session-scoped, regenerated when analysis is
required, and never reused across sessions.

## Learning Mode

Engineering Tasks produce reusable Engineering Insights (explanations,
rationale, trade-offs, examples and engineering principles) available
throughout the current Mentor Session.

## Success Metrics

- Repository understanding
- Recommendation acceptance rate
- Engineering insights generated
- Follow-up explanation requests
- Session completion rate

## CLI Model

Each command creates an Engineering Task within the active Mentor
Session.
