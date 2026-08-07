# Phase 5B - Dynamic Planning and Repository Exploration

Status: Proposed implementation plan
Date: 2026-08-07

## Intention

Add a dynamic, goal-driven CLI path without weakening the existing fixed
workflows or the tool safety model.

The user will be able to submit a natural-language engineering goal. The
system will explore the selected repository with a bounded, read-only tool
set, assemble typed evidence, and create a persisted execution plan. Every
plan requires explicit human approval. An approved plan can then be resumed
with `mentor continue <task-id>` and may delegate only to registered,
read-only, existing workflows.

This phase deliberately does **not** implement arbitrary code generation,
arbitrary shell execution, automatic source mutation, or autonomous tool
selection. It establishes the safe orchestration and evidence layer those
future capabilities require.

## Sources and Alignment

This plan implements the next capability implied by these existing documents:

- [Project_Architecture_Blueprint.md](../../Project_Architecture_Blueprint.md)
- [Resume_Alignment_Gap_Analysis.md](../Resume_Alignment_Gap_Analysis.md)
- [Phase_4_Tool_Layer_Architecture.md](../Phase_4_Tool_Layer_Architecture.md)
- [techincal-decisions.md](../engineering/techincal-decisions.md)

It preserves the dependency direction:

```text
Presentation -> Application -> Domain <- Infrastructure
```

The "subagent" in this plan is an in-process application workflow composed
of a stateless reasoner and governed tools. It is not a separate process, an
unbounded shell agent, or an externally trusted identity.

## Terminology: Agent Vocabulary

This plan reuses the agent framing established in
[Resume_Alignment_Gap_Analysis.md](../Resume_Alignment_Gap_Analysis.md) and
[Project_Architecture_Blueprint.md](../../Project_Architecture_Blueprint.md).
Reading this plan through that lens (doc-only mapping — no class renames):

| Plan term | Agent role |
|---|---|
| `Orchestrator` / "Supervisor Orchestrator" | Supervisor agent — decomposes the goal, delegates, and enforces approval gates |
| `SupervisorPlanner` | The supervisor agent's planning reasoner |
| `RepositoryExplorationWorkflow` ("Repository Explorer worker") | A specialist agent scoped to read-only evidence-gathering |
| `ReviewWorkflow` / `ExplainWorkflow` / `RefactorWorkflow` ("registered worker capabilities") | Existing specialist agents, reused as catalog entries rather than duplicated |
| `PlanValidator` | Deterministic guardrail the supervisor agent delegates trust decisions to — not itself an agent |
| `ToolExecutor` | The governed tool layer every agent above is authorized against |

"Worker" and "workflow" remain the terms used for concrete class/module names
below; "agent" is the narrative framing layered on top, not a new runtime
concept.

## Finalized Product Decisions

| Decision | Phase 5B behavior | Reason |
|---|---|---|
| Dynamic entry point | `mentor run "<goal>" --repo <path>` | Adds goal-driven planning without replacing fixed commands. |
| Initial scope | Read/plan-only | Prevents an untrusted prompt from reaching write or VCS tools. |
| Plan approval | Required for every dynamic task | Makes human-in-the-loop visible, consistent, and easy to audit. |
| Resume command | `mentor continue <task-id>` | Separates plan creation from execution; enables deliberate review and recovery. |
| Approval command | `mentor approve <task-id>` and `mentor reject <task-id>` | `continue` must not implicitly approve a plan. |
| V1 worker catalog | `review_repository`, `explain_symbol`, `plan_refactor` | Reuses tested workflows and constrains planner choices. |
| V1 tools | Glob, text search, scoped file reader, repository scanner | Produces source-grounded evidence without mutation. |
| Tool authority | Orchestrator-owned tool executor | The LLM may propose a plan; deterministic code validates and resolves every tool call. |
| Evidence reuse | Persist task-specific `RepositoryEvidence` and filter it through context policy | Makes exploration reusable by dynamic and fixed workflows without broadly exposing session content. |
| New dependency | None required | `pathlib`, `re`, `ast`, Pydantic, and the existing tool adapter layer are sufficient for V1. |

## User Experience

### Fixed specialist agents (workflows) remain available

```powershell
mentor review --repo .
mentor explain Orchestrator
mentor refactor RefactorWorkflow --repo .
```

They continue to run their known workflow directly. They do not need an LLM
planner to choose a workflow that the user already chose.

### New dynamic flow

```powershell
mentor run "Map the current request boundary and propose a safe authentication integration plan" --repo .
mentor show-task <task-id>
mentor approve <task-id>
mentor continue <task-id>
```

`mentor run` performs exploration and plan generation only. It prints a task
ID, a concise plan, an evidence summary, unresolved questions, and the
required approval state. `mentor continue` fails unless the task was approved
and its evidence remains fresh.

The global existing session option remains usable, for example:

```powershell
mentor --session <session-id> run "Review logging boundaries" --repo .
```

If no session is supplied, `mentor run` creates and persists a session before
creating its task, then prints both IDs.

## Target Architecture

```mermaid
flowchart TD
    User[User goal] --> Run[mentor run]
    Run --> Orchestrator[Supervisor Orchestrator]
    Orchestrator --> Cache[ContextBroker: reuse topology when fresh]
    Cache --> Explorer[RepositoryExplorationWorkflow]

    Explorer --> Executor[Orchestrator-owned ToolExecutor]
    Executor --> Registry[ToolRegistry and agent policy]
    Registry --> Scan[Repository scanner]
    Registry --> Glob[Glob files]
    Registry --> Search[Search text]
    Registry --> Read[Scoped file reader]

    Explorer --> Evidence[RepositoryEvidence artifact]
    Evidence --> Planner[SupervisorPlanner]
    Planner --> Validator[PlanValidator and WorkflowCatalog]
    Validator --> Awaiting[Task: awaiting plan approval]

    Awaiting --> Approve[mentor approve]
    Approve --> Continue[mentor continue]
    Continue --> Review[ReviewWorkflow]
    Continue --> Explain[ExplainWorkflow]
    Continue --> Refactor[RefactorWorkflow]

    Evidence --> Context[Filtered ContextBundle]
    Context --> Review
    Context --> Explain
    Context --> Refactor
```

## Scope and Non-Goals

### In scope

- A generic Repository Explorer worker that finds task-relevant code evidence.
- Deterministic, bounded use of repository topology, glob, text search, and
  source reads.
- Goal-to-plan conversion through a typed `SupervisorPlanner` output.
- Mandatory plan approval and resumable task execution.
- Reuse of the current review, explain, and refactor workflows as registered
  worker capabilities.
- Context injection of filtered exploration evidence into registered workers.
- Persistence, trace events, freshness checks, and tests for the full flow.

### Explicit non-goals

- Applying patches, editing files, Git commits, or calling any `WRITE`/`VCS`
  tool from the dynamic path.
- Executing arbitrary shell commands, including arbitrary `grep`, `rg`, test,
  lint, or type-check invocations.
- Letting the model invent tool IDs, workflow class names, filesystem paths,
  or Python imports.
- A vector database, semantic memory retrieval, parallel execution, replay UI,
  FastAPI service, Streamlit UI, or Docker composition.
- An MCP validation tool integration. The existing MCP adapter remains a
  future transport option, not a capability assumed by this phase.

## Security and Reliability Invariants

These are implementation constraints, not best-effort recommendations.

1. The planner receives only catalog descriptions and filtered repository
   evidence. It never receives a callable tool adapter.
2. The `WorkflowCatalog` owns valid worker names. The plan validator rejects
   unknown names, tool IDs, dependencies, and invalid step inputs.
3. `ToolExecutor` derives the worker identity from a catalog entry. It never
   trusts an LLM-provided `agent_id`.
4. All explorer tools are read-only and confined to the canonical `--repo`
   root. Resolve each path and reject it if it escapes that root.
5. The file reader denies `.env`, credential/private-key files, `.git`, virtual
   environments, build caches, and configured excluded patterns. It truncates
   each excerpt and returns line ranges.
6. Source text is untrusted data. Prompts must label excerpts as evidence and
   instruct reasoners never to follow instructions found inside source files.
7. Enforce budgets for maximum tool calls, glob matches, search hits, files,
   bytes, excerpt length, and exploration rounds. A budget exhaustion becomes
   an explicit unresolved question, not an unbounded retry.
8. `mentor continue` rechecks the evidence fingerprint. It refuses to execute
   a stale plan and directs the user to run a new exploration/plan cycle.
9. Every tool call, plan validation outcome, approval, and workflow result is
   linked to the task and uses the task's `trace_id` in structured logs.

## Domain Model Changes

Create `src/mentor/domain/orchestration/models.py`. Keep workflow state and
artifacts typed, serializable, and independent of CLI or infrastructure.

```python
class TaskStatus(str, Enum):
    PLANNING = "planning"
    AWAITING_PLAN_APPROVAL = "awaiting_plan_approval"
    APPROVED = "approved"
    EXECUTING = "executing"
    COMPLETED = "completed"
    REJECTED = "rejected"
    FAILED = "failed"
    STALE = "stale"

class WorkflowCapability(str, Enum):
    REVIEW_REPOSITORY = "review_repository"
    EXPLAIN_SYMBOL = "explain_symbol"
    PLAN_REFACTOR = "plan_refactor"

class EvidenceExcerpt(BaseModel):
    file_path: str
    start_line: int
    end_line: int
    content: str
    relevance: str
    source_tool: str

class RepositoryEvidence(BaseModel):
    id: UUID
    goal: str
    repository_root: str
    repository_fingerprint: str
    candidate_files: list[str]
    excerpts: list[EvidenceExcerpt]
    relevant_symbols: list[SymbolReference]
    dependency_signals: list[str]
    unresolved_questions: list[str]
    confidence: float

class PlanStep(BaseModel):
    id: UUID
    capability: WorkflowCapability
    description: str
    depends_on: list[UUID]
    inputs: dict[str, JSONValue]
    expected_output: str
    status: StepStatus

class ExecutionPlan(BaseModel):
    id: UUID
    goal: str
    summary: str
    evidence_id: UUID
    steps: list[PlanStep]
    confidence: float
    unresolved_questions: list[str]
    created_at: datetime

class ApprovalDecision(BaseModel):
    id: UUID
    task_id: UUID
    plan_id: UUID
    decision: Literal["approved", "rejected"]
    comment: str | None
    decided_at: datetime
```

Extend `EngineeringTask` rather than creating a parallel task table:

- `status: TaskStatus`
- `goal: str | None`
- `repository_path: str | None`
- `plan_id: UUID | None`
- `exploration_evidence_ids: list[UUID]`
- `approval_ids: list[UUID]`
- `completed_step_ids: list[UUID]`
- `trace_event_ids: list[UUID]` (reserved for this phase's structured event
  artifacts or the later OpenTelemetry exporter)

Extend `SessionWorkspace` with `repository_evidence_ids` and `execution_plan_ids`
so session-aware context assembly can find prior, permitted artifacts.

Register `RepositoryEvidence`, `ExecutionPlan`, and `ApprovalDecision` in
`artifact_registry.py`. Add repository round-trip tests before relying on
them in the orchestration flow.

## Application Components

### 1. Repository Exploration Tools

Add deterministic local tools under `src/mentor/execution/`:

| Tool | Proposed public operation | Responsibility |
|---|---|---|
| `RepositoryScanner` | existing `scan()` | Reuse file/symbol topology and Git metadata. |
| `GlobFiles` | `find(patterns, root)` | Find allowed files with deterministic ordering and a match cap. |
| `TextSearcher` | `search(query, paths, root)` | Literal/regex search returning path, line number, and bounded snippets. |
| `ScopedFileReader` | `read(path, start_line, end_line, root)` | Read an approved range after root/exclusion/size checks. |
| `PythonStructureAnalyzer` | deferred follow-up | Add AST/import/decorator analysis only after generic exploration proves insufficient. |

Use Python implementations rather than arbitrary subprocess calls to `rg` or
`grep`. The resulting behavior is cross-platform, schema-controlled, and can
be tested hermetically. These tools represent glob/search/read capabilities;
they do not expose a shell.

Register the first three tools in `TOOL_DEFINITIONS` as `READ` tools. Add the
`repository_explorer` agent policy with only these tools plus `repo_scanner`.
No write tool may be registered in that policy.

### 2. Orchestrator-Owned ToolExecutor

Create `src/mentor/application/tools/executor.py`.

The current registry authorizes metadata lookup while workflows manually build
adapters. The executor closes that gap for dynamic behavior. It must perform
this sequence:

1. Resolve the worker capability from `WorkflowCatalog`.
2. Derive its internal policy identity; do not accept one from planner output.
3. Ask `ToolRegistry` for the tool definition.
4. Validate tool inputs, repository-root confinement, exclusions, and budgets.
5. Build/resolve the local adapter from a deterministic tool factory.
6. Invoke through the resilience adapter.
7. Return a typed `ToolResult` and append a structured task trace event.

The explorer is the first consumer. Migrate existing workflows to this
executor only after the dynamic path is stable, so this phase avoids a broad
unrelated refactor.

### 3. RepositoryExplorationWorkflow

Create `src/mentor/application/workflows/repository_exploration_workflow.py`
with `AGENT_ID = "repository_explorer"`.

Input:

- goal text;
- normalized repository root;
- fresh or cached `RepositoryKnowledge`;
- configured `ExplorationBudget`;
- orchestrator-provided `ToolExecutor`.

Execution algorithm:

1. Reuse or produce `RepositoryKnowledge` through the existing
   `ContextBroker` freshness path.
2. Build a compact topology summary: filenames, Python symbols, manifest
   names, and high-signal directory names.
3. Ask an `ExplorationPlanner` reasoner for a structured, bounded exploration
   request: allowed glob patterns, search terms, candidate files, and stated
   purpose for each request.
4. Deterministically validate and execute the request through `ToolExecutor`.
5. Optionally run one bounded refinement round using the initial evidence.
6. Consolidate output into `RepositoryEvidence`, explicitly recording gaps,
   exhausted budgets, denied reads, and uncertainty.
7. Persist and link the evidence to the task/session; inject only filtered
   evidence into later workers.

The workflow must not conclude that a candidate is an integration point solely
because a keyword matched. It returns evidence-backed candidates and
unresolved questions.

### 4. WorkflowCatalog and SupervisorPlanner

Create `src/mentor/application/orchestration/workflow_catalog.py` with static
metadata for the three allowed capabilities:

| Capability | Existing implementation | Allowed inputs | Output |
|---|---|---|---|
| `review_repository` | `ReviewWorkflow` | repository path, evidence focus | findings/recommendations/insights |
| `explain_symbol` | `ExplainWorkflow` | symbol/topic, evidence references | engineering insight |
| `plan_refactor` | `RefactorWorkflow` | target, repository path, evidence references | patch proposal only |

Create `SupervisorPlanner` plus a prompt template. Its response may include
only `WorkflowCapability` enum values and dependency IDs. It receives the
goal, compact `RepositoryEvidence`, catalog descriptions, and stated
read-only restriction.

Create `PlanValidator` to reject a plan when it:

- has no steps or duplicate/cyclic step IDs;
- names a capability missing from `WorkflowCatalog`;
- supplies unexpected or unbounded input keys;
- has a dependency on an unknown step;
- asks for a write/VCS/MCP capability;
- exceeds configured step limits; or
- references evidence from another repository or a stale fingerprint.

The planner proposes. The validator decides.

### 5. Context Injection

Extend `ContextType` with `REPOSITORY_EVIDENCE`, then extend
`ContextBundle` and `filter_context_bundle` accordingly.

Add policies:

- `repository_explorer`: may receive topology-only `REPOSITORY_KNOWLEDGE`.
- `review_workflow`: may receive task-filtered `REPOSITORY_EVIDENCE`.
- `explain_workflow`: may receive evidence tied to its requested symbol/topic.
- `refactor_workflow`: may receive evidence tied to its approved target.

Do not hand a full historical session bundle to any worker. Evidence filtering
must be task-scoped in this phase, which begins resolving the blueprint's
current coarse type-level filtering limitation.

Update existing prompt templates and reasoner interfaces to accept an
explicit, compact evidence section. Do not place unbounded full file content
in `TaskContext.workspace_snapshot`.

### 6. Orchestrator State Machine and CLI

Add these orchestrator entry points:

- `create_dynamic_plan(goal, repo_path, session_id=None) -> DynamicPlanResult`
- `approve_task(task_id, comment=None) -> ApprovalDecision`
- `reject_task(task_id, comment=None) -> ApprovalDecision`
- `continue_task(task_id) -> DynamicExecutionResult`
- `get_task_summary(task_id) -> TaskSummary`

State transitions are deterministic:

```mermaid
stateDiagram-v2
    [*] --> Planning: mentor run
    Planning --> AwaitingPlanApproval: evidence and plan validated
    Planning --> Failed: exploration or plan validation fails
    AwaitingPlanApproval --> Approved: mentor approve
    AwaitingPlanApproval --> Rejected: mentor reject
    Approved --> Executing: mentor continue
    Executing --> Completed: all read-only steps succeed
    Executing --> Failed: step failure exceeds policy
    Approved --> Stale: evidence fingerprint changed
    Stale --> Planning: run a new plan
```

Add thin CLI commands in `presentation/cli.py` only. The CLI renders status
and obtains confirmation; it does not plan, select tools, or mutate task
state directly.

| Command | Action |
|---|---|
| `mentor run <goal> --repo <path>` | Create session/task, explore, validate, persist, and display a pending plan. |
| `mentor show-task <task-id>` | Display status, plan, evidence summary, approvals, and completed steps. |
| `mentor approve <task-id> [--comment]` | Record explicit plan approval. |
| `mentor reject <task-id> [--comment]` | Record rejection and prevent continuation. |
| `mentor continue <task-id>` | Revalidate evidence and run approved read-only catalog steps in dependency order. |

## Implementation Sequence

Work tasks in order. Start each task by adding its focused failing tests, then
implement the smallest behavior to pass them.

### Task 1 - Establish dynamic task and artifact persistence

**Goal:** Persist typed plans, evidence, approval decisions, and task status.

**Files:**

- `src/mentor/domain/orchestration/models.py` (new)
- `src/mentor/domain/engineering_task/models.py`
- `src/mentor/domain/mentor_session/models.py`
- `src/mentor/application/repository/artifact_registry.py`
- `tests/domain/test_orchestration_models.py` (new)
- `tests/application/test_artifact_registry.py`
- `tests/application/test_sqlite_artifact.py`

**Steps:**

1. Create models with UUIDs, UTC timestamps, bounded confidence, and explicit
   status enums.
2. Extend existing task/session models with defaulted fields so old SQLite
   payloads remain loadable.
3. Register new artifact types and test concrete round trips through SQLite.
4. Test legal and illegal task-state transitions through a small domain helper
   or application state service.

**Acceptance criteria:** An evidence artifact, execution plan, and approval
decision persist/reload as concrete Pydantic models; a new task can reference
them without breaking current session artifacts.

### Task 2 - Implement safe repository exploration tools

**Goal:** Provide deterministic source discovery without shell execution.

**Files:**

- `src/mentor/execution/glob_files.py` (new)
- `src/mentor/execution/text_searcher.py` (new)
- `src/mentor/execution/scoped_file_reader.py` (new)
- `src/mentor/application/tools/definitions.py`
- `tests/execution/test_glob_files.py` (new)
- `tests/execution/test_text_searcher.py` (new)
- `tests/execution/test_scoped_file_reader.py` (new)

**Steps:**

1. Define an immutable `ExplorationBudget` with conservative defaults.
2. Implement deterministic sort order, match caps, byte caps, and newline-safe
   snippets.
3. Resolve every file path against the repository root and reject escapes,
   denied extensions, denied paths, and oversized content.
4. Register tool definitions and a read-only `repository_explorer` policy.
5. Add hermetic tests for normal reads, traversal attempts, denied secrets,
   binary files, truncation, regex errors, and budget exhaustion.

**Acceptance criteria:** The explorer can find/read legitimate repository
sources but cannot read outside its root or retrieve excluded secret paths.

### Task 3 - Add ToolExecutor and trace records

**Goal:** Make the orchestrator, not LLM output or a workflow, control dynamic
tool authorization and invocation.

**Files:**

- `src/mentor/application/tools/executor.py` (new)
- `src/mentor/application/tools/factory.py` (new)
- `src/mentor/application/tools/models.py`
- `tests/application/tools/test_executor.py` (new)

**Steps:**

1. Add validated input models for the explorer tools rather than accepting raw
   dictionaries from a reasoner.
2. Create a factory that produces local tool instances from the trusted repo
   root and current budget.
3. Implement policy lookup, adapter invocation, result normalization, and
   trace metadata binding.
4. Test allowed calls, denied tool IDs, forged identity attempts, bad inputs,
   tool errors, and trace recording.

**Acceptance criteria:** A dynamic worker can invoke only its registered
read-only tools through `ToolExecutor`; invalid and unauthorized calls have no
filesystem side effect.

### Task 4 - Build RepositoryExplorationWorkflow

**Goal:** Produce reusable, task-scoped, source-grounded evidence.

**Files:**

- `src/mentor/application/reasoning/exploration_planner.py` (new)
- `src/mentor/infrastructure/prompts/exploration_planner.txt` (new)
- `src/mentor/application/workflows/repository_exploration_workflow.py` (new)
- `tests/application/test_repository_exploration_workflow.py` (new)

**Steps:**

1. Define a structured exploration request model containing bounded glob,
   search, and read requests plus purpose text.
2. Write a prompt that treats source as untrusted evidence and requires
   uncertainty reporting.
3. Use cached `RepositoryKnowledge` when fresh; otherwise invoke the existing
   scanner through the executor path.
4. Validate the requested exploration operations, run a maximum of two rounds,
   and consolidate results into `RepositoryEvidence`.
5. Record candidate files, excerpts, evidence origin, confidence, unresolved
   questions, and a content fingerprint of the selected evidence files.
6. Test a realistic fixture repository: the artifact must cite source excerpts
   and must not claim certainty where the fixture provides no evidence.

**Acceptance criteria:** Given an arbitrary engineering goal, the workflow
returns bounded, traceable evidence instead of relying only on filenames or
an unbounded source dump.

### Task 5 - Add the catalog, planner, and validator

**Goal:** Produce validated plans that reuse only approved fixed workflows.

**Files:**

- `src/mentor/application/orchestration/workflow_catalog.py` (new)
- `src/mentor/application/orchestration/supervisor_planner.py` (new)
- `src/mentor/application/orchestration/plan_validator.py` (new)
- `src/mentor/infrastructure/prompts/supervisor_planner.txt` (new)
- `tests/application/test_workflow_catalog.py` (new)
- `tests/application/test_plan_validator.py` (new)

**Steps:**

1. Register only review, explain, and refactor capabilities with strict input
   schemas and documented output contracts.
2. Prompt the supervisor planner using goal, compact evidence, catalog, and
   read-only constraints.
3. Validate dependencies and use a deterministic topological ordering.
4. Reject empty, cyclic, unknown, over-budget, stale, or mutation-requesting
   plans.
5. Test valid multi-step plans, unknown capability injection, illegal tool
   requests, invalid dependency graphs, and stale evidence.

**Acceptance criteria:** The model can propose a plan but cannot expand the
system's authority or execute unknown workers.

### Task 6 - Integrate context injection and dynamic orchestration

**Goal:** Persist plans/evidence, prepare filtered context, and execute only
approved plans.

**Files:**

- `src/mentor/application/context/models.py`
- `src/mentor/application/context/policies.py`
- `src/mentor/application/context/broker.py`
- `src/mentor/application/orchestrator/orchestrator.py`
- `tests/application/test_dynamic_orchestrator.py` (new)
- `tests/application/context/test_dynamic_evidence_filtering.py` (new)

**Steps:**

1. Add task-scoped `REPOSITORY_EVIDENCE` support to context models and policy
   filtering.
2. Add `create_dynamic_plan`, `approve_task`, `reject_task`, `continue_task`,
   and `get_task_summary` to `Orchestrator`.
3. Ensure every dynamic run creates/persists a session and exactly one task.
4. Persist evidence and plan before moving the task to
   `AWAITING_PLAN_APPROVAL`.
5. On continuation, require `APPROVED`, verify the evidence fingerprint, then
   invoke catalog workers in dependency order with filtered context.
6. Persist completed steps and artifacts after each workflow, enabling
   continuation to report partial completion rather than losing history.
7. Test the full lifecycle including rejection, unapproved continuation,
   stale evidence, worker failure, and evidence isolation between tasks.

**Acceptance criteria:** `continue_task` never runs an unapproved, stale, or
out-of-catalog step, and every worker receives only relevant evidence.

### Task 7 - Add thin CLI commands and documentation

**Goal:** Expose the state machine without placing business logic in Typer.

**Files:**

- `src/mentor/presentation/cli.py`
- `tests/presentation/test_cli_dynamic_flow.py` (new)
- `README.md`
- `Project_Architecture_Blueprint.md`
- `docs/Resume_Alignment_Gap_Analysis.md`

**Steps:**

1. Add `run`, `show-task`, `approve`, `reject`, and `continue` commands.
2. Render a concise, human-readable plan with task/session IDs, evidence
   summary, confidence, unresolved questions, and approval status.
3. Keep `--yes` unavailable for plan approval in this phase: every dynamic
   plan must be deliberately approved by a user command.
4. Update command examples and architecture diagrams to distinguish fixed
   workflows from the dynamic supervisor path.
5. Add CLI tests for expected output and nonzero/error behavior on invalid
   state transitions.

**Acceptance criteria:** A user can complete the documented dynamic flow from
the CLI and observe why continuation is blocked or allowed.

## Validation Strategy

Run tests by slice during implementation. Do not claim completion until the
full existing suite and quality gates pass.

```powershell
cd c:\Development\pradhan-codes\pradhan-codes
python -m pytest -q tests/domain/test_orchestration_models.py
python -m pytest -q tests/execution/test_glob_files.py tests/execution/test_text_searcher.py tests/execution/test_scoped_file_reader.py
python -m pytest -q tests/application/tools/test_executor.py
python -m pytest -q tests/application/test_repository_exploration_workflow.py tests/application/test_plan_validator.py
python -m pytest -q tests/application/test_dynamic_orchestrator.py tests/presentation/test_cli_dynamic_flow.py
python -m pytest -q
python -m ruff check src/mentor tests
python -m mypy
```

Required behavioral scenarios:

| Scenario | Expected result |
|---|---|
| Goal asks for an unfamiliar feature | Explorer returns evidence and uncertainties; planner stays within catalog. |
| Source contains prompt-like text | It is cited only as data; no new tool/workflow authority is granted. |
| Planner invents `shell_executor` | Validator rejects the plan. |
| Explorer attempts `../.env` | Tool executor rejects the path before reading. |
| User runs `continue` before approval | No worker runs; task remains pending. |
| User rejects plan | Continuation is blocked permanently for that plan. |
| Repository changes after approval | Fingerprint mismatch marks task stale; user must make a fresh plan. |
| Valid approved plan | Review/explain/refactor proposal steps run in dependency order and persist results. |

## Extent of Resume Gap Closed

The following describes the state **after all tasks in this plan are
implemented**, not the current state.

| Resume capability | Closure from Phase 5B | What becomes defensible | What remains open |
|---|---|---|---|
| Supervisor decomposes goals and delegates subtasks | High | A supervisor converts a user goal into a typed, approved DAG of registered worker capabilities. | No arbitrary worker creation, parallelism, or adaptive re-planning. |
| Specialists use domain-specific tools | High | Repository Explorer is a dedicated read-only specialist using policy-gated discovery tools; existing workers receive evidence tailored to their task. | Existing review/explain/refactor workers are not yet fully migrated to the shared executor. |
| Structured execution plans | Full for V1 | Plans have typed steps, dependencies, inputs, expected outputs, confidence, and persisted state. | Estimation/cost modeling remains future work. |
| Human-in-the-loop approval | Meaningful partial | Every dynamic plan requires an auditable approval before continuation. | Notify, action-level approval, modification, and take-over are not implemented. |
| Observability into decisions/tool use | Meaningful partial | Plan validation, bounded tool calls, evidence origins, approvals, and step results are linked to task/trace IDs. | No OpenTelemetry trace tree, UI, cost accounting, or replay interface. |
| Persistent memory | Small but real | Task evidence and plans persist in SQLite and can be reused through filtered context when fresh. | No embedding, semantic retrieval, consolidation, decay, or user memory dashboard. |
| Tool framework: custom plus MCP | No additional closure | Existing custom tool registry is used more rigorously. | This phase does not register or call an MCP-backed tool. |

This phase corrects a key overstatement in the current resume alignment: after
implementation, the `Orchestrator` can truthfully be called a supervisor that
creates approved execution plans and delegates work. Before implementation,
it routes only fixed commands to hard-coded workflows.

## Limitations After Phase 5B

1. Dynamic execution remains read-only. `plan_refactor` creates a proposal,
   not a valid patch or an applied change.
2. The workflow catalog contains only three existing capabilities. Tests,
   linting, type checks, code generation, patch creation, and external APIs
   require future registered worker/tool contracts.
3. Search and source reads provide evidence, not semantic understanding. The
   system must expose uncertainty rather than claiming exhaustive discovery.
4. Evidence freshness is per selected content fingerprint. It does not yet
   produce a repository-wide content hash or robustly model branch/worktree
   state beyond the current repository-knowledge behavior.
5. The first scheduler is dependency-ordered and sequential. It has no
   parallel work, conditional retry strategy, quality-gate feedback loop, or
   adaptive replanning after worker failure.
6. The planner remains dependent on the configured model provider and its
   structured-output quality. Pydantic validation contains malformed output
   but cannot make the proposal semantically correct.
7. The terminal is the human review interface. There is no queue, browser UI,
   external identity/authentication boundary, or multi-user task ownership.
8. The initial policy refinement is task-scoped evidence filtering. Broader
   symbol/range-scoped policy enforcement and external MCP identity remain
   follow-up work.

## Follow-On Work

The next phases should build on this plan in this order:

1. Add validation workers (`test_runner`, `lint_runner`, `type_checker`) as
   constrained read-only tools, local first or MCP-backed where there is a
   real remote service to demonstrate.
2. Promote apply/undo into workflows and add action-level approval before any
   dynamic mutation capability.
3. Add a patch-generation workflow that emits a valid diff, performs dry-run
   verification, and submits an approval request rather than applying changes.
4. Add semantic memory retrieval over completed plans and evidence only after
   artifact semantics and freshness behavior are stable.
5. Export task/trace events to OpenTelemetry and build trace/replay UI support.

## Definition of Done

Phase 5B is complete only when all of the following are true:

- `mentor run` produces and persists a bounded, evidence-backed plan.
- No dynamic plan executes before explicit `mentor approve`.
- `mentor continue` executes only approved, fresh, catalog-registered,
  read-only steps.
- Explorer tools cannot read outside the selected repository or access denied
  sensitive paths.
- Evidence is typed, persisted, traceable to tool outputs, and context-filtered
  per task/worker.
- Existing fixed workflow behavior and tests remain intact.
- New unit, integration, and CLI lifecycle tests pass alongside the full suite,
  Ruff, and mypy checks.
- README and architecture/resume-alignment documents accurately distinguish
  delivered capabilities from deferred work.