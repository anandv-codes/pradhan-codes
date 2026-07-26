# Phase 1 -- High-Level Architecture (v2)

> **Status:** Revised after Phase 2 domain discovery
>
> **Purpose:** Define the system architecture, component boundaries and
> lifecycle before detailed domain modeling.

------------------------------------------------------------------------

# Architectural Goals

The architecture should:

-   Prioritize teaching over automation.
-   Support long-lived Mentor Sessions.
-   Keep reasoning modules stateless.
-   Separate reasoning from execution.
-   Enable extensibility through workflows and typed artifacts.
-   Keep humans in control of repository modifications.

------------------------------------------------------------------------

# Core Architectural Concepts

## Mentor Session

A Mentor Session represents a developer's mentoring conversation. It may
span multiple commands and can be resumed later.

    Mentor Session
        │
        ├── Engineering Task
        ├── Engineering Task
        ├── Engineering Task
        └── Session Workspace

## Engineering Task

Every CLI command creates exactly one Engineering Task.

Examples:

``` text
mentor review .
mentor explain dependency-injection
mentor refactor UserService
mentor apply
```

Each task owns its own:

-   Repository Knowledge
-   Findings
-   Recommendations
-   Engineering Insights
-   Patch Proposals

------------------------------------------------------------------------

# High-Level Architecture

``` text
                        CLI
                         │
                         ▼
                 Mentor Session
                         │
          ┌──────────────┴──────────────┐
          ▼                             ▼
  Session Workspace             Engineering Task
                                        │
                                        ▼
                             Workflow Orchestrator
                                        │
                ┌───────────────────────┼──────────────────────┐
                ▼                       ▼                      ▼
        Reasoning Modules      Execution Modules        Tool Registry
                │
                ▼
       Knowledge Synthesizer
                │
                └──────────────► Session Workspace
```

------------------------------------------------------------------------

# Component Responsibilities

## Workflow Orchestrator

Responsible for:

-   Selecting workflows
-   Building Task Context
-   Supplying Session Workspace
-   Invoking reasoning modules
-   Coordinating execution
-   Collecting task artifacts

------------------------------------------------------------------------

## Reasoning Modules

Reason about engineering.

Examples:

-   Architecture Reviewer
-   Code Reviewer
-   Teaching Module
-   Refactoring Planner

Properties:

-   Stateless
-   Receive immutable Task Context
-   Never communicate directly

------------------------------------------------------------------------

## Execution Modules

Perform actions only.

Examples:

-   Filesystem
-   Git
-   AST
-   Test Runner
-   Patch Applier

------------------------------------------------------------------------

## Knowledge Synthesizer

Receives typed artifacts from reasoning modules.

Responsibilities:

-   Merge findings
-   Remove duplicates
-   Register Engineering Insights
-   Update Session Workspace
-   Produce coherent reports

------------------------------------------------------------------------

## Session Workspace

Shared knowledge available to all tasks in the current Mentor Session.

Contains references to:

-   Repository Knowledge
-   Recommendations
-   Engineering Insights
-   Previous task outputs

Destroyed when the session ends.

------------------------------------------------------------------------

# Context Model

Two different context scopes exist.

## Task Context

-   Immutable
-   Built per Engineering Task
-   Destroyed after completion

## Session Workspace

-   Shared across tasks
-   Evolves during the session
-   Never reused across Mentor Sessions

------------------------------------------------------------------------

# Repository Knowledge

Repository Knowledge is generated per Engineering Task.

It is:

-   session-scoped
-   regenerated when analysis is required
-   never trusted across sessions

------------------------------------------------------------------------

# Request Lifecycle

``` text
CLI Command
      │
      ▼
Engineering Task
      │
      ▼
Build Task Context
      │
      ▼
Workflow Orchestrator
      │
      ▼
Reasoning Modules
      │
      ▼
Typed Artifacts
      │
      ▼
Knowledge Synthesizer
      │
      ▼
Update Session Workspace
      │
      ▼
Engineering Report
      │
      ▼
(Optional)
Execution Workflow
```

------------------------------------------------------------------------

# Design Principles

-   Mentor Session centric
-   Workflow-oriented architecture
-   Stateless reasoning
-   Immutable Task Context
-   Shared Session Workspace
-   Typed artifacts between components
-   Human approval before code changes
-   Clear separation of reasoning and execution

------------------------------------------------------------------------

# Definition of Done

Phase 1 is complete when:

-   Component boundaries are defined.
-   Session lifecycle is documented.
-   Task lifecycle is documented.
-   Context ownership is clear.
-   High-level architecture is stable.
-   Domain modeling can begin without changing architectural boundaries.
