# Resume Alignment Gap Analysis

Generated on: 2026-08-07
Compares: [Project_Architecture_Blueprint.md](../Project_Architecture_Blueprint.md) (as-built state) vs. [resume.md](../../resume.md) (target "Project 15: Agent Orchestration System" narrative)

## 0) Framing

`resume.md` is not a spec for a different project — it's the **interview narrative** the current CLI mentor needs to be able to justify. The goal isn't to rebuild on LangGraph/Redis/ChromaDB literally; it's to make the *existing* Orchestrator → Workflow → Reasoner → Tool architecture demonstrably satisfy the same five capability claims: (1) multi-agent decomposition, (2) tool use, (3) persistent memory, (4) human-in-the-loop escalation, (5) full observability.

Every section below maps concretely to the blueprint's file/module names so this is directly actionable, not aspirational.

---

## 1) Matching Decisions (already resume-aligned — keep and narrate these)

| Resume claim | Current implementation | Verdict |
|---|---|---|
| "Supervisor Agent...creates execution plans, delegates to specialists" | `Orchestrator` builds `TaskContext`, prepares filtered context bundle, dispatches to `ReviewWorkflow`/`ExplainWorkflow`/`RefactorWorkflow` | Structurally equivalent — just not framed as "agents" in docs |
| "Specialist Agents each own a domain...have access to domain-specific tools" | `ArchitectureReviewer`, `CodeReviewer`, `ConceptTeacher`, `RefactoringPlanner` are single-responsibility reasoners with typed I/O | Direct match |
| "Reviewer Agent validates outputs from specialists" | `KnowledgeSynthesizer` aggregates/dedupes reasoner outputs before returning to orchestrator | Partial match — synthesizes but doesn't reject-and-retry (see §2) |
| "Tool registry...name, description, schemas, which agents can use them" | `ToolRegistry` + `AgentToolPolicy` (default-deny lookup by `tool_id, agent_id`) | Direct match, arguably more rigorous than resume's baseline (explicit policy gate, not just a lookup table) |
| "Each tool invocation logged with inputs, outputs, latency, success/failure" | `LocalToolAdapter` emits success/duration/attempt metadata; retry + circuit-breaker policy metadata on `ToolDefinition` | Direct match, and already more production-grade than a typical portfolio project |
| "Tool Framework: Custom + MCP" | `MCPToolAdapter` already implemented (per repo memory) subclassing `ToolAdapter`, using official `mcp` SDK v2 | Direct match — this is sunk work, just needs finishing/wiring (see §3) |
| Human approval before mutating actions | CLI `mentor apply` shows diff/why/trade-offs and requires confirmation before patching; failure triggers git rollback | Seed of HITL — binary today, needs granularity (see §2) |
| "Full observability into every agent decision" (partial) | `structlog` with `task_id`/`trace_id` bound across orchestrator/workflow layers | Seed of observability — logging exists, no trace tree/UI yet |
| Structured output enforcing valid plans | Reasoners parse raw provider JSON into typed Pydantic domain models via dedicated parsers | Direct match — arguably stronger than resume's ask since it's enforced end-to-end with Pydantic v2 |

**Takeaway:** the architectural *shape* resume.md wants already exists. This is the single biggest resume-value insight: minimal rewrite risk, mostly framing + targeted additions.

---

## 2) Contrasting Differences (real, resume-relevant gaps)

These are the differences that would actually surface in an interview if probed:

1. **No dynamic/conditional execution graph.** Workflows run a fixed sequential pipeline (scan → reason → synthesize). Resume claims conditional edges: retry-with-different-approach on specialist failure, reviewer-reject-routes-back-to-specialist-with-feedback, confidence-based escalation. Today `KnowledgeSynthesizer` can't reject and re-invoke a reasoner.
2. **No long-term semantic memory.** SQLite (`SQLiteSessionRepository`) is relational/structural persistence (sessions, tasks, artifacts) — it stores *what happened*, not *what was learned*. Resume's ChromaDB layer is about retrieval-augmented planning (querying "similar past tasks," "approaches that worked"). Nothing in the current system feeds past artifacts back into a new task's prompt.
3. **HITL is a single binary gate.** `mentor apply` only supports approve/abort. Resume specifies four graduated levels (Notify / Approve action / Approve plan / Take over) driven by explicit triggers (low confidence, repeated failure, sensitive operation, low review score). No confidence scoring exists anywhere in the domain model today.
4. **No trace tree / replay / cost tracking.** `structlog` gives linear log lines, not a queryable trace tree with per-node latency/cost, nor a replay-from-checkpoint capability.
5. **CLI-only, no service or UI surface.** Nothing exposes the Orchestrator over HTTP; there's no review dashboard or trace explorer to visually demo in the 5-minute narrated video the resume plan calls for.

**Not listed as "real gaps"** — deliberately deferred to §5 (low-risk, ignore):  distributed queueing, multi-provider simultaneous routing, exact tool inventory, literal LangGraph adoption, literal Redis/React choice.

---

## 3) Possible Extensions (concrete, buildable on current architecture)

Ordered roughly by leverage on existing code, not by resume line-item order:

- **Finish MCP tool wiring** — `MCPToolAdapter` already exists per repo memory but isn't exported from `tools/__init__.py` (deliberately, to avoid breaking imports when `mcp` isn't installed). Add one real MCP-backed tool (e.g., web search) behind the existing policy gate. This alone lets the resume bullet "Tool Framework: Custom + MCP" be said truthfully, with almost no new architecture.
- **Semantic memory layer** — add a `LongTermMemoryStore` in infrastructure (ChromaDB or even a simpler local vector store) that embeds completed `RepositoryKnowledge`/`Recommendation`/`EngineeringInsight` artifacts after a session closes, and a retrieval step in `Orchestrator._prepare_context_bundle` that queries it before planning. This is the highest-narrative-value single addition because "memory" appears twice as a differentiator in resume.md.
- **Confidence scoring + escalation levels** — add a `confidence: float` field to `PatchProposal`/`WorkflowResult`, and a small `EscalationPolicy` that maps confidence/severity to Notify/Approve action/Approve plan/Take over, replacing the current binary confirm in the apply path.
- **Reviewer reject-and-retry loop** — let `KnowledgeSynthesizer` (or a new lightweight `ReviewGate`) return a rejection with feedback that re-invokes the originating reasoner once before falling through to human escalation. This directly satisfies the "reviewer rejects output, routes back to specialist with feedback" bullet.
- **Lightweight tracing** — wrap orchestrator/workflow/reasoner calls with OpenTelemetry spans (or even a structured JSON trace exporter reusing existing `trace_id`), plus a minimal Streamlit viewer that renders the trace tree. Doesn't require a new service; can read from a JSONL trace log.
- **Thin API + Streamlit review UI** — a small FastAPI wrapper around `Orchestrator.run_review/run_refactor` plus a Streamlit page showing pending approvals — enough to record the demo video and produce an architecture diagram screenshot for the resume story.
- **Docker packaging** — a docker-compose with just the API + Streamlit UI (skip Redis/Celery/ChromaDB unless memory layer lands) is enough to claim "containerized system" credibly.

---

## 4) Priority Decision Changes To Be Made

Decisions that should change *now*, before more feature work, because they affect how much of the above extension work pays off:

1. ✅ **Done — apply/undo promoted to first-class agent workflows.** `ApplyWorkflow`/`UndoWorkflow` now exist and are invoked via `Orchestrator.run_apply`/`run_undo`, at parity with Review/Explain/Refactor. Every HITL/escalation extension in §3 (confidence scoring, graduated approval levels) now has a workflow object to attach that metadata to.
2. ✅ **Done — findings persistence semantics fixed.** `SessionWorkspace.findings` is now a dedicated collection; the orchestrator no longer writes findings into `session.workspace.insights`. A future semantic memory layer (§3) will embed from the correct path.
3. ✅ **Already in place — reasoners grounded with real `RepositoryKnowledge`.** `ReviewWorkflow` injects `context.workspace_snapshot["repository_knowledge"]` before invoking reasoners, and both `ArchitectureReviewer`/`CodeReviewer` consume it via `context.model_dump()`. Verified, no change needed.
4. ✅ **Done — "agent" vocabulary adopted in docs.** README.md and [Project_Architecture_Blueprint.md](../Project_Architecture_Blueprint.md) now frame the Orchestrator as the supervisor agent, workflows as specialist agents, and KnowledgeSynthesizer as the reviewer agent — doc-only, zero code risk, code class names (`ReviewWorkflow`, etc.) intentionally left unchanged since renaming them has real cost (import/test churn) for no interview-narrative benefit.

---

## 5) Low-Risk Differences — Deliberately Ignored (and why)

| Resume item | Why it's safe to skip |
|---|---|
| **LangGraph as the literal orchestration engine** | The interview-relevant claim is the *state machine shape* (intake → plan → execute → review → synthesis → delivery with conditional edges), which the Orchestrator/Workflow pattern already expresses. Migrating a working, tested Clean Architecture pipeline onto LangGraph is a pure technology swap with no behavioral upside and real regression risk to the existing test suite. |
| **Redis (working memory) + Celery (async task queue)** | This is a single-user CLI tool, not a multi-tenant hosted service. In-process async (`asyncio`, already used throughout workflows) demonstrates the same "shared working memory during execution" concept via `TaskContext`/`WorkspaceSnapshot`. Distributed infra only becomes justified if/when the system is exposed as a multi-user API — premature now. |
| **React specifically (vs. Streamlit)** | The resume's own tech table lists "React **or** Streamlit" — it's explicitly optional. Streamlit is dramatically lower effort for equivalent "Review UI" resume credit. Building a React SPA would burn the majority of remaining project time on frontend plumbing instead of the agent/memory/HITL substance that's actually being evaluated. |
| **Simultaneous OpenAI + Anthropic routing** | `IModelProvider` + provider factory already supports pluggable providers; the gap is just "only one active at a time." Wiring a second concrete provider is a low-effort, low-signal task — it doesn't change the architecture story and can be done in an afternoon whenever needed, so it doesn't compete for priority against memory/HITL/observability. |
| **Exact tool inventory (web search, DB query, generic API calls, sandboxed code exec — all five)** | What actually differentiates this project is tool *governance* (per-agent policy gate, retry/circuit-breaker metadata, logged invocations) — already stronger than a typical portfolio baseline. Adding one new tool via the already-built `MCPToolAdapter` is enough to prove extensibility; padding out to all five tool types resume lists adds surface area without adding architectural signal. |
| **Per-tool rate limiting** | Mentioned once in resume as a registry field. Low interview signal compared to the retry/circuit-breaker policy work already implemented. Add only if a specific tool integration (e.g., a real web search API) makes it a genuine necessity, not to check a box. |

---

## 6) Most Value-Effective Changes To Match resume.md

If only a handful of changes are made, these are the ones that most directly and cheaply move the needle on the resume narrative, ranked:

1. **Semantic memory layer (retrieval-augmented planning)** — appears twice as a named differentiator in resume.md ("Memory," "learns over time"); nothing in the current system does this at all, so it's the single highest-delta addition.
2. **Confidence-driven escalation levels on the apply path** — turns an already-existing (but binary) human approval gate into the exact four-tier HITL system resume describes, using code that already exists (`mentor apply` confirmation flow) as the seam.
3. **Finish the MCP tool wiring** — nearly free, since `MCPToolAdapter` is already built; unlocks the literal "Custom + MCP" tool framework claim.
4. **Lightweight tracing + a lightweight trace/replay view** — turns existing `structlog`/`trace_id` correlation into something demoable in a 5-minute video, which is explicitly the deliverable resume.md's Phase 6 calls for.
5. **Vocabulary/framing pass on README + architecture docs** — free, immediate, and necessary regardless of which of the above get built, since it's how the existing Orchestrator/Workflow work gets *read* as a multi-agent system rather than "just a CLI tool."

---

## 7) Possible Phases of Upcoming Development

Numbered to continue the project's existing Phase 4 (Tool Layer) sequencing rather than restart at Phase 1.

```mermaid
flowchart LR
    P4[Phase 4: Tool Layer — DONE] --> P5[Phase 5: Workflow Fidelity Fixes — DONE]
    P5 --> P6[Phase 6: Semantic Memory]
    P6 --> P7[Phase 7: Graduated HITL + Escalation]
    P7 --> P8[Phase 8: Observability + Trace/Replay]
    P8 --> P9[Phase 9: MCP Tool Completion]
    P9 --> P10[Phase 10: Thin API + Review UI + Docker]
    P10 --> P11[Phase 11: Demo + Narrative Polish]
```

- **Phase 5 — Workflow Fidelity Fixes** ✅ done (prerequisite, small): fix findings persistence path, remove `ReviewWorkflow`'s duplicate unreachable return block, ground reasoners with real `RepositoryKnowledge`, promote apply/undo into first-class workflow classes. (Matches blueprint's own Priority-1/2 backlog.)
- **Phase 6 — Semantic Memory**: embed completed session artifacts; add retrieval step into `Orchestrator._prepare_context_bundle`; add a memory dashboard/delete endpoint for parity with resume's memory-management bullet.
- **Phase 7 — Graduated HITL + Escalation**: add `confidence` to relevant domain artifacts; add `EscalationPolicy` mapping triggers → Notify/Approve action/Approve plan/Take over; add reviewer reject-and-retry-once loop in `KnowledgeSynthesizer`.
- **Phase 8 — Observability + Trace/Replay**: OTel spans (or JSONL trace log) across orchestrator/workflow/reasoner/tool boundaries; minimal trace viewer; basic cost/token aggregation per task.
- **Phase 9 — MCP Tool Completion**: export/wire `MCPToolAdapter` for one real external tool (web search recommended, matches resume's tool list) behind the existing policy gate.
- **Phase 10 — Thin API + Review UI + Docker**: FastAPI wrapper over Orchestrator; Streamlit approval/trace UI; docker-compose for API + UI (add ChromaDB service only if Phase 6 needs a real vector DB rather than a local store).
- **Phase 11 — Demo + Narrative Polish**: record the 5-minute walkthrough, write the architecture-diagram-first narrative, update README/resume bullet wording to match what's actually built.

---

## 8) Summary

The existing Clean Architecture (Orchestrator → Workflow → Reasoner → Tool, with policy-gated tool access and typed domain artifacts) is already structurally aligned with resume.md's multi-agent narrative — this is not a rebuild, it's a **targeted enrichment** of memory, escalation granularity, observability, and tool breadth on top of a sound foundation. The fastest resume payoff comes from finishing already-started work (MCP adapter), adding one genuinely new capability (semantic memory), and reframing what already exists (agent vocabulary, HITL levels on the existing approval gate) rather than adopting resume.md's literal tech stack (LangGraph/Redis/Celery/React) wholesale.
