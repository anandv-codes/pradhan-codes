# Phase 3 -- Component Design & Interfaces

> Purpose: Bridge the gap between architecture (Phase 1) and
> implementation.

## Objectives

This document defines: - package boundaries - component
responsibilities - interfaces and contracts - workflow execution -
dependency direction - artifact contracts - implementation roadmap

------------------------------------------------------------------------

# Proposed Package Structure

``` text
mentor/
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
├── infrastructure/
└── tests/
```

------------------------------------------------------------------------

# Dependency Rules

``` text
Presentation
      ↓
Application
      ↓
Domain
      ↑
Infrastructure
```

The Domain layer depends on nothing.

------------------------------------------------------------------------

# Workflow Contract

Every Engineering Task follows:

``` text
Command
 → Create Task
 → Build Task Context
 → Execute Workflow
 → Produce Typed Artifacts
 → Knowledge Synthesizer
 → Update Session Workspace
 → Render Result
```

------------------------------------------------------------------------

# Typed Artifacts

All reasoning modules emit typed artifacts instead of free-form text.

Artifacts include: - Finding - Recommendation - EngineeringInsight -
PatchProposal - VerificationResult

------------------------------------------------------------------------

# Component Contracts

## Workflow Orchestrator

Responsibilities: - select workflow - invoke reasoning modules - collect
artifacts - invoke synthesizer

## Knowledge Synthesizer

Responsibilities: - merge artifacts - deduplicate - update Session
Workspace

## Tool Registry

Provides capability-based tools rather than concrete implementations.

------------------------------------------------------------------------

# Sequence Diagram

``` text
CLI
 │
 ▼
EngineeringTask
 │
 ▼
Workflow Orchestrator
 │
 ├── Architecture Reviewer
 ├── Teaching Module
 ├── Refactoring Planner
 │
 ▼
Typed Artifacts
 │
 ▼
Knowledge Synthesizer
 │
 ▼
Session Workspace
 │
 ▼
CLI Report
```

------------------------------------------------------------------------

# Dependency Injection

Register components through interfaces.

Application depends on abstractions.

Infrastructure provides implementations.

------------------------------------------------------------------------

# Testing Strategy

Unit: - Domain entities - Synthesizer - Workflows

Integration: - Repository analysis - Tool adapters

End-to-End: - Complete mentoring sessions

------------------------------------------------------------------------

# Four-Week Implementation Plan

## Week 1

-   Project structure
-   Domain model
-   DI container
-   Workflow framework
-   Session lifecycle

## Week 2

-   Repository analysis
-   AST integration
-   Review workflow
-   Session Workspace
-   Knowledge Synthesizer

## Week 3

-   Explain workflow
-   Refactor planning
-   Patch generation
-   Verification
-   Persistence

## Week 4

-   Polish
-   Tests
-   Documentation
-   Demo repositories
-   Resume-ready examples

------------------------------------------------------------------------

# Definition of Done

Implementation may begin once: - Domain model is finalized. - Interfaces
are frozen. - Package boundaries are agreed. - Workflow contracts are
documented. - Typed artifact schema is stable.
