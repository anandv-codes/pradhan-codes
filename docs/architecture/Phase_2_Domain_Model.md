# Phase 2 -- Domain Model (Architecture & Flow)

> Purpose: Define the business domain independently of implementation so
> future development (and AI assistants such as GitHub Copilot)
> understand **what the system models** rather than **how it is
> implemented**.

------------------------------------------------------------------------

# Philosophy

This project is **not** a generic coding agent.

It models a software engineering mentoring interaction.

A user does not execute isolated commands. Instead, they participate in
a **Mentor Session** consisting of multiple **Engineering Tasks**.

    Mentor Session
        │
        ├── Task: Review Repository
        ├── Task: Explain Dependency Injection
        ├── Task: Refactor UserService
        └── Task: Apply Patch

Every task contributes knowledge back into the active session.

------------------------------------------------------------------------

# Core Domain Model

    MentorSession
    │
    ├── SessionWorkspace
    │
    ├── EngineeringTask
    │      ├── RepositoryKnowledge
    │      ├── Finding
    │      ├── Recommendation
    │      ├── EngineeringInsight
    │      └── PatchProposal
    │
    ├── EngineeringTask
    │      └── ...
    │
    └── EngineeringReport

------------------------------------------------------------------------

# Entity Responsibilities

## MentorSession

Aggregate Root.

Represents one continuous mentoring interaction.

Responsibilities:

-   Own Engineering Tasks.
-   Own Session Workspace.
-   Preserve conversation history.
-   Allow resuming later.
-   Define session lifetime.

Does **not** permanently cache repository understanding.

------------------------------------------------------------------------

## EngineeringTask

Represents one engineering activity initiated by a CLI command.

Examples:

    mentor review .
    mentor explain dependency-injection
    mentor refactor UserService

Owns:

-   RepositoryKnowledge
-   Findings
-   Recommendations
-   EngineeringInsights
-   PatchProposals

A task is immutable once completed.

------------------------------------------------------------------------

## RepositoryKnowledge

Represents understanding generated for **one Engineering Task**.

Examples:

-   project structure
-   dependency graph
-   symbol graph
-   architecture map

Important invariant:

RepositoryKnowledge is **never reused across Mentor Sessions**.

It may be regenerated multiple times inside the same session.

------------------------------------------------------------------------

## Finding

An observed fact.

Examples:

-   Long method
-   Circular dependency
-   Tight coupling

A Finding never recommends an action.

------------------------------------------------------------------------

## Recommendation

Suggested engineering improvement.

Examples:

-   Split UserService
-   Introduce Dependency Injection
-   Remove dead code

Recommendations belong only to the task that generated them.

The same issue discovered tomorrow creates a **new Recommendation**.

------------------------------------------------------------------------

## EngineeringInsight

Educational artifact.

Contains:

-   explanation
-   rationale
-   trade-offs
-   examples
-   engineering principles

Generated independently of recommendations.

Examples:

    mentor explain dependency injection

or

    Explain Recommendation #4

Both produce an EngineeringInsight.

------------------------------------------------------------------------

## SessionWorkspace

Shared knowledge accumulated during a Mentor Session.

Contains references to:

-   EngineeringInsights
-   Recommendations
-   RepositoryKnowledge
-   Previous task outputs

The workspace **references** artifacts.

It does not own them.

------------------------------------------------------------------------

# Ownership

    MentorSession
    │
    ├── owns EngineeringTask
    │        │
    │        ├── owns Findings
    │        ├── owns Recommendations
    │        ├── owns EngineeringInsights
    │        ├── owns RepositoryKnowledge
    │        └── owns PatchProposals
    │
    └── owns SessionWorkspace
               │
               ├── references Insights
               ├── references Recommendations
               └── references RepositoryKnowledge

------------------------------------------------------------------------

# Execution Flow

## Step 1 -- User Command

    mentor review .

↓

Create EngineeringTask.

------------------------------------------------------------------------

## Step 2 -- Build Task Context

The orchestrator creates immutable Task Context using:

-   CLI arguments
-   configuration
-   SessionWorkspace
-   repository state

------------------------------------------------------------------------

## Step 3 -- Repository Understanding

If required:

-   scan repository
-   build RepositoryKnowledge
-   attach to task

------------------------------------------------------------------------

## Step 4 -- Reasoning

Reasoning modules execute independently.

Each produces typed artifacts.

Example:

    Architecture Reviewer

    ↓

    Finding

    ↓

    Recommendation

    ↓

    Engineering Insight

------------------------------------------------------------------------

## Step 5 -- Knowledge Synthesis

The Knowledge Synthesizer:

-   merges artifacts
-   removes duplicates
-   resolves conflicts
-   publishes references into SessionWorkspace

------------------------------------------------------------------------

## Step 6 -- User Interaction

User reviews recommendations.

Possible next tasks:

    mentor explain recommendation 5

    mentor refactor UserService

    mentor apply

These become **new Engineering Tasks** while reusing the
SessionWorkspace.

------------------------------------------------------------------------

# Lifecycle Diagram

    Mentor Session
          │
          ├──────────────┐
          ▼              │
    Engineering Task     │
          │              │
    RepositoryKnowledge  │
          │              │
    Reasoning Modules    │
          │              │
    Artifacts            │
          ▼              │
    Knowledge Synthesizer│
          │              │
    SessionWorkspace ◄───┘
          │
    Next Engineering Task

------------------------------------------------------------------------

# Domain Invariants

-   A MentorSession owns many EngineeringTasks.
-   Every CLI command creates one EngineeringTask.
-   RepositoryKnowledge is task-scoped.
-   SessionWorkspace is session-scoped.
-   Reasoning modules are stateless.
-   EngineeringTasks own their artifacts.
-   SessionWorkspace references artifacts but does not own them.
-   Recommendations never persist across sessions.
-   EngineeringInsights may be regenerated or retrieved from cache
    without changing the domain model.

------------------------------------------------------------------------

# Guidance for Future Implementation

When implementing:

-   Keep entities free of infrastructure concerns.
-   Avoid LLM-specific terminology inside the domain.
-   Keep workflows in the application layer.
-   Prefer typed artifacts over free-form text.
-   Preserve ownership boundaries.
-   Treat SessionWorkspace as shared session knowledge, not long-term
    memory.

If an implementation detail conflicts with this document, preserve the
domain model and adapt the implementation---not the other way around.
