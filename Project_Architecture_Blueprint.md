# Project Architecture Blueprint

Generated on: 2026-07-29
Scope: AI Software Engineering Mentor CLI (current implemented state)

## 1) Executive Summary

> **Terminology note:** this is a multi-agent architecture, described here with its concrete class names. Read as agent roles: **Orchestrator = supervisor agent**, each **Workflow's reasoning modules = specialist agents**, **KnowledgeSynthesizer = reviewer agent**, **Execution Modules = the agents' governed tool layer**. See [Resume_Alignment_Gap_Analysis.md](docs/Resume_Alignment_Gap_Analysis.md) for the full agent-framing rationale.

This project implements a CLI-first AI mentor using a hybrid architecture:

- Clean Architecture boundaries (Presentation -> Application -> Domain <- Infrastructure)
- Orchestrated multi-agent pipeline (workflow classes) for reasoning and synthesis
- Session-scoped persistence and artifact linking over SQLite
- Tool governance via explicit per-agent allow-lists and tool registry policies

The implementation strongly aligns with the intended architecture in README and docs, with three concrete specialist-agent workflows already implemented:

- ReviewWorkflow
- ExplainWorkflow
- RefactorWorkflow

Apply/Undo are now promoted to first-class workflow classes (ApplyWorkflow/UndoWorkflow) invoked through the Orchestrator, matching the same supervisor-delegates-to-specialist-agent pattern as Review/Explain/Refactor.

## 2) Technology & Runtime Detection

Detected from implementation:

- Language/runtime: Python >= 3.13
- Packaging/execution: uv, Typer entrypoint
- Validation/modeling: Pydantic v2
- Logging: structlog
- Persistence: sqlite3 via SQLiteSessionRepository
- VCS access: GitPython + shell git through execution modules
- Parsing/indexing: tree-sitter (with regex fallback)
- Prompt templates: text files loaded via PromptLoader
- LLM provider abstraction: IModelProvider + provider factory
- Default local model option: Ollama provider

Primary entrypoint:

- mentor command -> mentor.presentation.cli:run

## 3) Architectural Pattern Assessment

Primary pattern: Layered Clean Architecture with an orchestration-centric application layer that implements a supervisor/specialist/reviewer multi-agent pattern.

Observed adaptation patterns:

- Stateless reasoners (specialist agents) with typed parser boundaries
- Workflow-level (agent-level) composition instead of direct reasoner-to-reasoner calls
- Session workspace as cross-task reference state
- Tool access constrained by explicit policies (default-deny at lookup time)

This is not microservices; it is a modular monolith with strict layering, explicit domain models, and an in-process multi-agent orchestration layer (no external agent framework required).

## 4) High-Level Component Map

> Agent-role legend: ORCH = supervisor agent, WF1/WF2/WF3 = specialist-agent workflows, RSN1-4 = specialist agents (reasoners), SYN = reviewer agent.

```mermaid
flowchart TD
    CLI[Presentation: Typer CLI] --> ORCH[Application: Orchestrator - supervisor agent]
    CLI --> EXEC[Execution path: apply/undo helpers]

    ORCH --> WF1[ReviewWorkflow - specialist agent]
    ORCH --> WF2[ExplainWorkflow - specialist agent]
    ORCH --> WF3[RefactorWorkflow - specialist agent]

    WF1 --> RSN1[ArchitectureReviewer]
    WF1 --> RSN2[CodeReviewer]
    WF1 --> RSN3[ConceptTeacher]
    WF1 --> SYN[KnowledgeSynthesizer - reviewer agent]

    WF2 --> RSN3
    WF3 --> RSN4[RefactoringPlanner]

    WF1 --> TOOLREG[ToolRegistry]
    WF3 --> TOOLREG
    TOOLREG --> ADAPT[LocalToolAdapter]
    ADAPT --> SCAN[RepositoryScanner]

    ORCH --> CTX[ContextBroker + policy filter]
    ORCH --> REPO[SessionRepository]
    REPO --> SQLITE[(SQLite DB)]

    RSN1 --> PROMPTS[PromptLoader + prompt templates]
    RSN2 --> PROMPTS
    RSN3 --> PROMPTS
    RSN4 --> PROMPTS
    RSN1 --> MODEL[IModelProvider]
    RSN2 --> MODEL
    RSN3 --> MODEL
    RSN4 --> MODEL
```

## 5) Layer Responsibilities and Dependency Direction

### Presentation layer

- Typer command surface and CLI UX
- Session selection and command argument normalization
- Human approval gate before patch application

### Application layer

- Orchestrator (supervisor agent) creates/loads session, prepares filtered context, runs workflows (specialist agents)
- Workflows compose scanners, reasoners (specialist agents), synthesizer (reviewer agent)
- Context broker decides cache reuse of repository knowledge
- Tool registry enforces per-agent tool authorization

### Domain layer

- Canonical artifact schemas:
  - RepositoryKnowledge
  - Finding
  - Recommendation
  - EngineeringInsight
  - PatchProposal
  - VerificationResult
- Session and task ownership models

### Infrastructure layer

- SQLiteSessionRepository persistence implementation
- PromptLoader + prompt assets
- Provider implementations and settings

### Execution layer

- Deterministic side-effect tools:
  - RepositoryScanner
  - DiffApplier
  - RealPatchApplier
  - Verifier
  - GitExecutor

## 6) Data and Artifact Architecture

Artifact lifecycle:

1. Workflow generates typed artifacts.
2. Orchestrator persists artifacts via SessionRepository.
3. Artifacts are linked to both:
   - task-local collections on EngineeringTask
   - session workspace reference collections
4. Session and task entities are re-saved with updated IDs.

Persistence schema highlights:

- sessions(id, payload)
- tasks(id, session_id, payload)
- artifacts(id, type, payload)
- artifact_sessions(artifact_id, session_id)

Current behavior note:

- Findings are currently persisted into session.workspace.insights path in run_review persistence loop; this appears semantically inconsistent with the domain vocabulary and should be corrected.

## 7) End-to-End Workflow Blueprints

## 7.1 Session Lifecycle Workflow

Entry: mentor ingest or any command with --session

```mermaid
sequenceDiagram
    participant User
    participant CLI
    participant SessionManager
    participant SessionRepo

    User->>CLI: mentor ingest [--session id]
    alt new session
        CLI->>SessionManager: create_session()
        SessionManager->>SessionRepo: save_session()
        SessionRepo-->>SessionManager: ok
        SessionManager-->>CLI: session_id
    else resume
        CLI->>SessionManager: resume_session(session_id)
        SessionManager->>SessionRepo: load_session(session_id)
        SessionRepo-->>SessionManager: MentorSession
        SessionManager-->>CLI: session
    end
```

Enrichment opportunities:

- Add explicit session status command (active, artifact counts, last task).
- Add session expiration policy and workspace cleanup strategy.

## 7.2 Review Workflow (mentor review / mentor analyze / mentor suggest)

Purpose:

- Generate findings, recommendations, and teaching insight from repository context.

Actual chain:

1. CLI builds TaskContext with workspace path.
2. Orchestrator optionally loads session and filtered context bundle.
3. If cache is fresh, repository knowledge is injected as cached_repository_knowledge.
4. ReviewWorkflow executes:
   - repository scan (or cache hit)
   - ArchitectureReviewer.run
   - CodeReviewer.run
   - ConceptTeacher.run
   - KnowledgeSynthesizer.synthesize
   - report construction
5. Orchestrator persists typed artifacts and links them to task/session.

```mermaid
sequenceDiagram
    participant CLI
    participant Orchestrator
    participant ContextBroker
    participant ReviewWF
    participant ToolRegistry
    participant Scanner
    participant Reasoners
    participant Synth
    participant Repo

    CLI->>Orchestrator: run_review(TaskContext, session_id)
    Orchestrator->>ContextBroker: get_cached_repository_knowledge()
    ContextBroker-->>Orchestrator: RepositoryKnowledge or None
    Orchestrator->>ReviewWF: execute(context)

    alt cache miss
        ReviewWF->>ToolRegistry: get_tool(repo_scanner, review_workflow)
        ToolRegistry-->>ReviewWF: ToolDefinition
        ReviewWF->>Scanner: scan() via LocalToolAdapter
        Scanner-->>ReviewWF: RepositoryKnowledge
    else cache hit
        ReviewWF-->>ReviewWF: reuse cached RepositoryKnowledge
    end

    ReviewWF->>Reasoners: Architecture + Code + Teaching
    Reasoners-->>ReviewWF: typed outputs
    ReviewWF->>Synth: synthesize(...)
    Synth-->>ReviewWF: findings/recommendations/insights
    ReviewWF-->>Orchestrator: WorkflowResult

    Orchestrator->>Repo: save artifacts + link + save task/session
    Orchestrator-->>CLI: report text
```

Enrichment opportunities:

- Strong grounding injection: copy RepositoryKnowledge summary into context.workspace_snapshot.repository_knowledge before reasoners run, so prompts operate on real scan facts.
- Remove duplicate unreachable return block at end of review workflow.
- Add severity calibration policy in synthesizer (dedupe key currently only title/description text).
- Persist findings into a dedicated session workspace findings list (or introduce one), not insights.

## 7.3 Explain Workflow (mentor explain)

Purpose:

- Provide educational explanation for symbol/concept.

Actual chain:

1. CLI builds ExplainRequest(symbol + context).
2. Orchestrator calls ExplainWorkflow.execute.
3. ExplainWorkflow invokes ConceptTeacher and formats output.
4. Orchestrator persists resulting EngineeringInsight.

```mermaid
sequenceDiagram
    participant CLI
    participant Orchestrator
    participant ExplainWF
    participant Teacher
    participant Repo

    CLI->>Orchestrator: run_explain(ExplainRequest)
    Orchestrator->>ExplainWF: execute(context, symbol)
    ExplainWF->>Teacher: run(topic=symbol)
    Teacher-->>ExplainWF: EngineeringInsight
    ExplainWF-->>Orchestrator: WorkflowResult(report, insights)
    Orchestrator->>Repo: save insight + save task/session
    Orchestrator-->>CLI: explanation text
```

Enrichment opportunities:

- Add optional repository-aware explain mode (symbol lookup from RepositoryKnowledge).
- Add Explain Recommendation flow by ID (cross-link recommendation -> insight).
- Add confidence/quality metadata to explanation report output.

## 7.4 Refactor Workflow (mentor refactor)

Purpose:

- Produce a PatchProposal for a target symbol/module.

Actual chain:

1. CLI builds TaskContext(target, path).
2. Orchestrator optionally injects cached repository knowledge.
3. RefactorWorkflow scans repo (or reuses cache).
4. Workflow stores repository_knowledge snapshot into context.workspace_snapshot.
5. RefactoringPlanner emits PatchProposal.
6. Orchestrator persists patch proposal and repository knowledge.

```mermaid
sequenceDiagram
    participant CLI
    participant Orchestrator
    participant RefactorWF
    participant Scanner
    participant Planner
    participant Repo

    CLI->>Orchestrator: run_refactor(context, target)
    Orchestrator->>RefactorWF: execute(context, target)
    alt cache miss
        RefactorWF->>Scanner: scan()
        Scanner-->>RefactorWF: RepositoryKnowledge
    else cache hit
        RefactorWF-->>RefactorWF: reuse cached RepositoryKnowledge
    end
    RefactorWF->>Planner: run(target, context)
    Planner-->>RefactorWF: PatchProposal
    RefactorWF-->>Orchestrator: WorkflowResult(patch_proposals)
    Orchestrator->>Repo: save patch + link + save task/session
    Orchestrator-->>CLI: summary
```

Enrichment opportunities:

- Attach recommendation/finding lineage to PatchProposal.related_id consistently.
- Add patch risk metadata: estimated blast radius, touched files, rollback plan quality.
- Add dry-run verifier pass before presenting proposal.

## 7.5 Apply Workflow (mentor apply) - promoted to a first-class specialist agent (ApplyWorkflow)

Purpose:

- Human-approved patch application and verification.

Actual chain:

1. CLI locates PatchProposal by id or latest, shows change summary + files, asks confirmation unless --yes (human-approval gate stays in the presentation layer).
2. CLI delegates to Orchestrator.run_apply -> ApplyWorkflow.execute (preflight checks, applier selection, verification, rollback).
3. ApplyWorkflow raises ApplyPreflightError if the working tree is dirty (blocking, unless --force); warns (non-blocking) if applying directly on a protected branch (main/master).
4. ApplyWorkflow selects applier:
   - RealPatchApplier for simplified patch envelope
   - DiffApplier otherwise
5. Runs Verifier-integrated apply (or dry-run verification only, when --dry-run is passed).
6. On failure with commit_id, attempts hard revert of last commit.
7. Orchestrator persists VerificationResult and links it (and the patch) to the session.

```mermaid
sequenceDiagram
    participant User
    participant CLI
    participant Orchestrator
    participant ApplyWF
    participant Verifier
    participant GitExec
    participant Repo

    CLI->>Repo: get patch proposal
    CLI->>User: show why/trade-offs/files + confirm
    User-->>CLI: approve/abort
    alt approved
        CLI->>Orchestrator: run_apply(patch, repo_path, dry_run, force)
        Orchestrator->>ApplyWF: execute(context, patch, repo_path, dry_run, force)
        ApplyWF->>ApplyWF: preflight (dirty tree blocks; protected branch warns)
        ApplyWF->>Verifier: apply + verify result
        Verifier-->>ApplyWF: VerificationResult
        alt failed and commit created
            ApplyWF->>GitExec: revert_last_commit(hard=True)
            GitExec-->>ApplyWF: rollback status
        end
        ApplyWF-->>Orchestrator: WorkflowResult(verification_result)
        Orchestrator->>Repo: save VerificationResult + link
    end
```

Enrichment opportunities:

- Replace hard reset rollback with safer explicit revert commit mode option.
- Add post-apply test profile tiers (smoke, targeted, full).
- Add confidence/risk metadata to drive graduated HITL escalation levels (see [Resume_Alignment_Gap_Analysis.md](docs/Resume_Alignment_Gap_Analysis.md)).

## 7.6 Undo Workflow (mentor undo) - promoted to a first-class specialist agent (UndoWorkflow)

Purpose:

- Revert the last commit in target repository.

Actual chain:

- CLI -> Orchestrator.run_undo -> UndoWorkflow.execute -> GitExecutor.revert_last_commit(hard=True)

Enrichment opportunities:

- Add confirmation and preview of affected commit hash/message.
- Provide reversible mode (soft/mixed) and safety policy hooks.

## 8) Cross-Cutting Concerns

### Security and authorization

Implemented:

- Tool-level authorization via AgentToolPolicy + ToolRegistry.get_tool checks
- Human-in-the-loop confirmation for apply path

Gaps:

- No authenticated identity boundary yet (agent_id is internal assertion string)
- No scope-based context filtering by symbol/target; only coarse type-level filtering

### Error handling and resilience

Implemented:

- Tool definitions include retry and circuit-breaker policy metadata
- LocalToolAdapter emits success, duration, attempt metadata

Gaps:

- Reasoner/provider failures mostly degrade to fallback parsing; error taxonomy can be richer
- Persistence exceptions are intentionally swallowed in selected paths, reducing observability

### Logging and observability

Implemented:

- structlog usage across orchestrator/workflows
- task_id and trace_id bound in workflow logs

Gaps:

- No end-to-end span model or standardized event schema for all layers
- No metrics aggregation for workflow latency/failure rates

### Configuration management

Implemented:

- centralized Settings + .env strategy

Gaps:

- no environment profile matrix (dev/test/prod) with explicit policy toggles

## 9) Testing Architecture Snapshot

Observed test organization is layered and extensive:

- application workflows, adapters, persistence, context
- execution tools
- domain models
- infrastructure provider/prompt loading

Recommended enrichment:

- Add workflow contract tests asserting context filtering behavior and artifact linkage invariants.
- Add regression tests for the review workflow duplicate return removal and findings persistence mapping.

## 10) Blueprint for New Development

## 10.1 New workflow implementation template

1. Add Workflow subclass returning WorkflowResult with typed artifacts only.
2. Add AGENT_ID and register tool policy in tool definitions.
3. Add context policy in AGENT_CONTEXT_POLICIES.
4. Wire orchestrator entrypoint run_<workflow> with:
   - session load/create
   - filtered context bundle prep
   - workflow execute
   - artifact persistence and linking
5. Add CLI command thin wrapper only.
6. Add tests:
   - happy path
   - policy denial path
   - persistence/linking invariants

## 10.2 New reasoner implementation template

1. Prompt template under infrastructure/prompts.
2. Reasoner class loads prompt, invokes provider, parses robustly.
3. Parser returns typed domain artifacts.
4. Synthesizer integration if artifact merges with other reasoners.

## 10.3 Common pitfalls to avoid

- Passing unfiltered full session context into prompts.
- Writing raw dict artifacts instead of typed domain models.
- Putting state mutations inside reasoners.
- Coupling CLI command logic with orchestration internals.

## 11) Prioritized Enrichment Backlog

Priority 1 (high impact, low-medium effort) - **done**:

- [x] Fix ReviewWorkflow duplicate unreachable block and add regression test.
- [x] Ground review reasoners with explicit repository knowledge payload in context.
- [x] Correct findings persistence destination in session workspace model/path.
- [x] Add apply preflight checks (clean working tree, branch safety, dry-run option).

Priority 2 (architectural consistency):

- [x] Promote apply/undo into first-class application workflows (ApplyWorkflow/UndoWorkflow, agent-parity with Review/Explain/Refactor).
- [ ] Add symbol/target-scoped context filtering beyond type-level policy.
- [ ] Introduce standardized workflow (agent) metrics (latency, retries, success rate).

Priority 3 (extensibility and safety):

- Rich patch proposal metadata (risk, blast radius, rollback confidence).
- Branch-aware session mode (bind session to repo + branch fingerprint).
- Add provider fallback strategy and structured error taxonomy.

## 12) Governance Checklist

Use this checklist for architecture consistency on every substantial change:

- Does dependency direction remain Presentation -> Application -> Domain <- Infrastructure?
- Are reasoners stateless and side-effect free?
- Are all emitted artifacts typed domain models?
- Is context filtered by policy before workflow execution?
- Are session/task/artifact links persisted coherently?
- Is human approval still required before code mutation?

## 13) Concluding Assessment

The project is already a strong implementation of a modular, multi-**agent** orchestration architecture for a CLI mentor (supervisor Orchestrator, specialist-agent workflows, reviewer-agent synthesizer, governed tool layer) even though it deliberately doesn't depend on a third-party agent framework. The Priority-1/2 fidelity fixes are complete: grounding quality in review prompts, correct findings persistence semantics, and apply/undo now at the same orchestrated agent standard as Review/Explain/Refactor.

The next highest-value work is not new subsystems but agent-capability depth - see [Resume_Alignment_Gap_Analysis.md](docs/Resume_Alignment_Gap_Analysis.md) for the prioritized roadmap (semantic memory, graduated human-in-the-loop escalation, observability/tracing, MCP tool completion).
