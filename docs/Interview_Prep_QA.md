# Mock Interview – Answer Key & Study Guide

**Role level:** SDE-2 / SDE-3 / AI Engineer
**Project under test:** `pradhan-codes` (AI Software Engineering Mentor CLI)
**Purpose:** Reference answers for the mock interview questions asked in chat. Use this to check your answers after attempting them yourself — don't read ahead before answering.

---

## Section A — Project Walkthrough (Warm-up)

### A1. Give me a 2-minute overview of this project. What problem does it solve and who is it for?

A CLI-based "AI software engineering mentor" that reviews, explains, and refactors real codebases while teaching *why* — not just applying changes. Built around a `MentorSession` → `EngineeringTask` domain model with Clean Architecture layering (`Presentation → Application → Domain ← Infrastructure`). Target users are junior/mid engineers who want guided, explainable improvements rather than an opaque autocomplete-style agent. Every command produces typed artifacts (`Finding`, `Recommendation`, `EngineeringInsight`, `PatchProposal`) that are persisted and can be explained or applied later, with human approval always required before any repo mutation.

### A2. Walk me through what happens end-to-end when I run `mentor review --repo .`.

1. CLI (`presentation/cli.py`) builds a `TaskContext` with `workspace_snapshot={"path": repo_path}` and calls `Orchestrator.run_review`.
2. Orchestrator optionally loads/creates a `MentorSession`, asks `ContextBroker` whether cached `RepositoryKnowledge` can be reused (via `freshness.is_stale`), and injects it into the task context if fresh.
3. `ReviewWorkflow.execute()` runs: repo scan (via `LocalToolAdapter` wrapping `RepositoryScanner`, unless cache hit) → `ArchitectureReviewer.run()` → `CodeReviewer.run()` → `ConceptTeacher.run()` → `KnowledgeSynthesizer.synthesize()`.
4. Each reasoner calls `PromptLoader` to build a prompt, calls `IModelProvider.generate()`, parses JSON into typed domain models via `reasoning/parsers.py`.
5. Synthesizer de-duplicates findings/recommendations, returns a `WorkflowResult`.
6. Orchestrator creates and persists an `EngineeringTask`, persists each artifact via `SessionRepository.save_artifact` + `link_artifact_to_session`, persists `RepositoryKnowledge` if it's new, saves task + session.
7. CLI prints the human-readable report string.

### A3. If you had to explain the "why" behind this architecture to a new hire in one sentence, what would you say?

LLMs are treated purely as stateless reasoners that emit typed artifacts; all state mutation, persistence, and control flow is owned by deterministic application code (Orchestrator/Workflows), which keeps the system testable, auditable, and safe to let touch a real repository.

---

## Section B — High-Level Design (System Design)

### B1. How would you scale this from a single-user local CLI to a multi-tenant SaaS service reviewing thousands of repos concurrently?

Key changes:
- Replace SQLite with a real OLTP store (Postgres) for sessions/tasks/artifacts, partitioned/sharded by tenant or session id.
- Move `Orchestrator.run_*` behind a task queue (e.g., Celery/Temporal/SQS+workers) so CLI/API calls enqueue work instead of running synchronously — workflows are already `async def`, which maps naturally onto worker pools.
- Repository scanning becomes a pull-based job against a Git hosting API (clone into ephemeral storage or use shallow/sparse checkouts) rather than local filesystem access.
- Multi-tenancy isolation: per-tenant tool policies (already have `AgentToolPolicy`/`ToolRegistry` — extend `agent_id` to be tenant+agent scoped), per-tenant rate limits on model provider calls.
- Add a model-provider gateway with pooling/caching to avoid redundant LLM calls across similar repos (cache by content hash of scanned symbols, not just per-session).
- Circuit breakers/retry policies already exist per-tool; add per-tenant quotas on top so one noisy tenant can't exhaust global capacity.

### B2. The `RepositoryKnowledge` freshness check only looks at git HEAD SHA. What's the risk, and how would you fix it at scale?

Risk: uncommitted/staged changes are invisible — a user edits a file without committing, the cached scan is still considered "fresh," and the reviewer/refactorer reasons over stale symbol data. This is a correctness bug that gets worse once external agents (MCP) act on the (wrong) cached data.

Fix: move from `top_commit` sha comparison (`application/context/freshness.py::is_stale`) to a content-hash based fingerprint — hash tracked *and* untracked file contents (e.g., a Merkle-tree-style rolling hash, or simpler: hash of sorted `(path, mtime_or_content_hash)` pairs). At scale, compute this incrementally using filesystem watch events or git's own index rather than re-hashing the whole tree per task.

### B3. Design the persistence layer if this had to support 10M sessions/day. What would you change about the current SQLite schema (`sessions`, `artifacts`, `artifact_sessions`, `tasks`)?

- Sessions/tasks/artifacts as-is are reasonable relational shapes; keep the `artifact_sessions` many-to-many join table pattern.
- Move JSON blob payloads (`payload TEXT`) to a JSONB column in Postgres for indexable queries (e.g., "find all `PatchProposal` with `status=Proposed` older than 7 days") instead of full-table scans + deserialize-in-app.
- Add explicit `created_at`/`updated_at` indexes for time-range queries and retention/TTL cleanup.
- Partition `artifacts` by type or by time for write-heavy scale; the existing `idx_artifacts_type` index is a good start but won't scale alone at 10M/day.
- Consider CQRS: writes go through the existing artifact-registry-typed path, reads (e.g., dashboards, list-artifacts CLI) go through a denormalized read replica or search index (OpenSearch) for the `list-artifacts --type` filter use case.

### B4. Where are the single points of failure in the current architecture, and how would you remove them?

- `SQLiteSessionRepository` — single file, single connection (`check_same_thread=False` but no pooling/locking strategy) → replace with a proper connection-pooled DB for concurrent writers.
- Model provider — no fallback/multi-provider routing; if Ollama is down, entire workflow throws. `create_provider` factory model already isolates this cleanly — add a fallback provider chain or health-check-gated provider selection.
- Orchestrator builds one default `ToolRegistry` per instantiation with no external distribution — fine for CLI, but in a service, this registry setup should be centralized/shared config, not re-built per request.
- Circuit breakers today are process-local (in-memory `CircuitBreaker` state per adapter instance) — in a multi-instance deployment, one instance's circuit doesn't protect others. Would need a shared circuit-breaker state store (e.g., Redis) for true fleet-wide protection.

### B5. How would you support reviewing a 500k-file monorepo without blowing up token budgets or scan time?

- `RepositoryScanner.scan()` currently walks the whole tree and extracts symbols eagerly — doesn't scale. Would need: incremental scanning (only diff since last known-good commit), sparse/targeted scans (scope by directory/package for the task at hand), and a symbol index persisted separately from the full artifact so repeated scans are incremental updates, not full rebuilds.
- For prompting: today reasoners get `context.model_dump()` (the whole `TaskContext`) — not retrieval-scoped. At monorepo scale this must become a retrieval step: rank/select only the relevant files/symbols for the requested target (similar to how `RefactorWorkflow` takes a `target` param) before ever building a prompt.
- Tree-sitter is already used opportunistically (`_extract_symbols_with_treesitter`) with regex fallback — for monorepos you'd want this to be mandatory/parallelized (process pool) rather than best-effort per file.

### B6. What's your rollback/disaster-recovery story if `mentor apply` corrupts a customer's repository?

Today: `DiffApplier` creates a branch, applies via `git apply` with multiple fallback strategies, commits, then runs `Verifier`. On verification failure, CLI checks `vr.commit_id` and calls `GitExecutor.revert_last_commit(hard=True)` (`git reset --hard HEAD~1`).

Problems: `reset --hard` is destructive to *any* uncommitted local work, not just the patch's commit, and there's no distinction between "this repo had dirty state before we touched it" vs not. A safer design: always apply on a dedicated throwaway branch (already partially done via `applied_patches`/branch creation), verify there, and only fast-forward/merge into the target branch after success — rollback becomes "delete the branch," never touching the user's working tree/HEAD directly. At minimum, `git stash` any pre-existing dirty state before applying, and restore it explicitly on failure instead of a blind hard reset.

---

## Section C — Low-Level Design (Code-Level)

### C1. Why is `WorkflowResult` a plain `@dataclass` while domain artifacts (`Finding`, `Recommendation`, etc.) are Pydantic `BaseModel`s? Is that inconsistent?

Not really inconsistent — it's a deliberate boundary: `WorkflowResult` is an *internal* application-layer DTO returned from `Workflow.execute()`, never serialized/persisted or crossing a process boundary, so a lightweight dataclass with `__post_init__` defaults is fine and avoids Pydantic validation overhead for something that's always constructed in-process. Domain artifacts are Pydantic because they *are* persisted (`model_dump_json()` into SQLite) and need validation/round-tripping guarantees. The rule of thumb: Pydantic where you need serialization/validation contracts, dataclass where you need a cheap internal carrier.

### C2. Explain the `ToolAdapter` / `LocalToolAdapter` / `MCPToolAdapter` hierarchy. Why does `_execute_resilient` live on the abstract base rather than being duplicated?

`ToolAdapter` (ABC) owns the resilience machinery — `RetryEngine`, `TimeoutEnforcer`, `CircuitBreaker` — constructed once from the `ToolDefinition`'s policy config, plus a shared `_execute_resilient(coro_factory, method_name)` helper implementing the CB-check → timeout → retry-with-backoff → classify-and-record loop. Both `LocalToolAdapter.invoke()` (wraps a sync/async Python method via `run_in_executor` if sync) and `MCPToolAdapter.invoke()` (wraps a remote `mcp.Client.call_tool()`) just build a zero-arg coroutine factory and delegate to `_execute_resilient`. This is the Template Method pattern — the resilience algorithm is fixed and shared, only "what is the underlying call" varies per adapter. Duplicating it per adapter would risk the two adapters silently drifting in retry/circuit-breaker semantics.

### C3. Walk me through what happens, step by step, when a tool call fails with a `ToolPermissionError` after 2 retry attempts already logged as failures elsewhere by the circuit breaker.

`FailureClassifier.classify()` checks the error's own `RECOVERABLE` class attribute first (`ToolPermissionError.RECOVERABLE = False`) → classified `PERMANENT`. In `ToolAdapter._execute_resilient`, permanent classification short-circuits: `circuit_breaker.record_failure(e)` is called once, and the loop returns a failed `ToolResult` immediately **without** consuming remaining retry attempts — permanent errors are fail-fast by design, only recoverable ones (timeout/connection) go through the exponential-backoff `await asyncio.sleep(delay_ms/1000)` loop. Note from the code: `record_failure` increments `consecutive_failures`; if that crosses `failure_threshold`, `CircuitBreaker` transitions `CLOSED → OPEN` regardless of whether this particular error was permanent or recoverable — a string of permission errors can still open the circuit for everyone, which is arguably worth flagging as a subtlety (permanent errors shouldn't necessarily count toward availability-based circuit opening the same way transient ones do).

### C4. Two Pydantic `RetryPolicy`/`CircuitBreakerConfig` classes exist — one in `tools/models.py` (frozen Pydantic) and one in `tools/resilience.py` (frozen dataclass). Why not just one? What would you do differently?

`tools/models.py::RetryPolicy` is the *public, serializable, validated* config shape used in `ToolDefinition` (registry-facing, has Pydantic `Field(ge=..., le=...)` constraints, a `jitter: bool` flag). `tools/resilience.py::RetryPolicy` is the *internal execution* shape actually consumed by `RetryEngine` (has `jitter_factor: float`, a `validate()` method, is a plain dataclass for perf/simplicity in a hot retry loop). `adapters/base.py::_to_resilience_retry_policy` explicitly converts one to the other. This is intentional anti-corruption-layer style separation between "config as data" and "config as execution engine input" — but I'd flag it as a maintenance smell: two near-identical classes with a manual mapping function is exactly the kind of thing that drifts (e.g., someone adds a field to one and forgets the other). I'd either collapse them into one Pydantic model used everywhere (accept the tiny overhead), or generate the dataclass via `TypeAdapter`/a single source of truth instead of hand-written field-by-field conversion.

### C5. `ToolRegistry.register_tool()` silently ignores a duplicate registration with a different definition (just logs a warning). Is that the right failure mode? What about `AgentToolPolicy` referencing a tool that isn't registered?

Silently ignoring is questionable for a registry that gates access control — if two different `ToolDefinition`s for the same `id` disagree (e.g., different `requires_approval` or `retry_policy`), silently keeping the *first* one registered could mask a real config bug (e.g., a security-relevant `requires_approval=True` tool getting shadowed by a laxer redefinition). I'd make this a hard `ValueError` in non-test paths, or at minimum a WARN-level distinct log field that's alertable. Similarly, `set_agent_policy()` only *logs* a warning when a policy references an unregistered tool_id (`tool.registry.policy_invalid_tool`) rather than raising — meaning `list_available_tools()` will just silently skip it (filtered by `if tool_id in self._tools`), which could hide the fact that an agent was supposed to have access to a tool that never got registered. For a security-sensitive access-control component, fail loud > fail quiet.

### C6. Why does `KnowledgeSynthesizer` de-duplicate by `description`/`title` string equality instead of something smarter (e.g., embedding similarity)?

It's a deliberate MVP simplification — reasoners (`ArchitectureReviewer`, `CodeReviewer`) each independently produce findings from the *same* `MockProvider`/LLM call pattern, so today's duplication is usually exact-text duplication (e.g., both reasoners' canned/parsed output containing "keep it simple"), which string-key dedup handles correctly and cheaply, confirmed by `test_orchestrator_review_workflow_produces_typed_artifacts`. The known limitation: near-duplicate findings with different wording (e.g., "Missing null check on `x`" vs "`x` could be None here") won't be merged. At scale, I'd add a second pass using embedding cosine-similarity clustering above some threshold, but that adds cost/latency/nondeterminism that isn't justified for the MVP's current LLM-mocked test matrix.

### C7. `EngineeringTask` and `SessionWorkspace` both hold `UUID` lists referencing artifacts rather than embedding artifacts directly. Why that design, and what invariant does `_persist_repository_knowledge_if_new` protect?

By-reference (UUID list) modeling keeps the aggregate (`MentorSession`) and its child (`EngineeringTask`) small and independently serializable — artifacts are stored once in the `artifacts` table and linked via ids rather than duplicated inline in every task/session JSON blob, avoiding write amplification and stale-copy divergence if an artifact were ever mutated (it isn't here, but the modeling still holds up as a good practice). `_persist_repository_knowledge_if_new` protects the invariant "reused, unchanged `RepositoryKnowledge` must not be re-appended as if it were newly produced" — it compares the incoming artifact's id against `session.workspace.repository_knowledge_ids[-1]`; if they match, it's the exact object `ContextBroker` handed back from cache, not a fresh scan, so skipping persistence prevents the workspace's knowledge-id list from growing with duplicate entries every time a session reuses a cached scan across tasks (verified by `test_refactor_reuses_review_cached_repository_knowledge_without_rescanning`).

---

## Section D — Agentic AI / LLM Systems Design

### D1. This system explicitly avoids agent frameworks like LangGraph/CrewAI/AutoGen. Do you agree with that call? When would you introduce one?

Agree for this stage. The project already hand-rolls the primitives those frameworks sell — a planner/orchestrator (`Orchestrator`), typed inter-step contracts (`WorkflowResult`, domain artifacts instead of free-text agent messages), and a tool-access-control layer (`ToolRegistry`/`AgentToolPolicy`) that most frameworks don't give you out of the box with this level of typing. Adopting LangGraph etc. now would mean re-deriving the same abstractions inside someone else's DSL, for no measurable benefit yet. I'd introduce a framework only when a *concrete* capability gap appears that's expensive to hand-roll — e.g., need for persistent checkpointed multi-day agent runs with automatic replay/resume, or need for dynamic graph-based branching where the *LLM itself* decides the next node (this system's control flow is still fully deterministic/code-driven, not LLM-driven, which is a meaningful and defensible choice for safety).

### D2. Explain the difference between a "Finding" and a "Recommendation" in this domain model, and why it matters for an agentic system.

`Finding` = an observed fact with no implied action (e.g., "function X has cyclomatic complexity 15"). `Recommendation` = an actionable suggestion, optionally referencing one or more `finding_ids`. This separation matters for agentic systems because it keeps "what did we observe" auditable and separate from "what should we do about it" — critical when a human has to approve an action (`requires_approval=True` tools) or when you want to allow a *different* recommendation engine to run over the same findings later without re-observing. It also prevents the classic agent failure mode of an LLM asserting an action as if it were a fact, or fabricating urgency without a traceable observation behind it.

### D3. How does this project prevent an LLM from ever mutating repository state directly? Walk through the enforcement points.

Multiple layers, not just a policy statement:
1. **Reasoner contract**: every reasoning module (`ArchitectureReviewer`, `CodeReviewer`, `RefactoringPlanner`, `ConceptTeacher`) only calls `IModelProvider.generate(prompt) -> str` and parses the string into typed Pydantic models (`reasoning/parsers.py`) — there is no code path from a reasoner to the filesystem or git.
2. **Tool access control**: `AGENT_POLICIES` in `tools/definitions.py` grants `review_workflow`/`refactor_workflow`/`explain_workflow` only `repo_scanner` (read-only, `ToolCategory.READ`). Write/VCS tools (`diff_applier`, `git_executor`, `real_patch_applier`) are only in `apply_agent`'s policy, and `ToolDefinition.requires_approval=True` for all of them.
3. **CLI human gate**: `apply` command in `cli.py` prints the diff/files-affected and calls `typer.confirm()` before ever invoking `DiffApplier`/`RealPatchApplier`, unless `--yes` is explicitly passed.
4. **PatchProposal as data, not action**: a `RefactoringPlanner` output is a `PatchProposal` (diff text + description) stored as an artifact — it is inert until a human explicitly runs `mentor apply --artifact <id>`.

### D4. Your `MCPToolAdapter` opens a fresh `mcp.Client` connection per invoke/retry attempt instead of pooling. Justify that design decision, and tell me when you'd revisit it.

Justification (from the code's own design notes): a retry after a failed attempt should never inherit a half-broken connection state from the attempt that just failed — correctness over micro-optimization, and it's YAGNI to add pooling without evidence that reconnect overhead is a real bottleneck. I'd revisit it once profiling shows connection setup dominating latency for high-frequency MCP tool calls (e.g., a hot loop calling a remote lint tool per file in a large repo) — at that point I'd add a connection pool *per tool_id* with health-checked leasing, but keep "retry gets a fresh lease" as an invariant even with pooling (return the bad connection to the pool as unhealthy rather than reusing it for the retry).

### D5. How would you evaluate whether this mentor's `review` recommendations are actually *good*, beyond "the code runs and returns JSON"?

There's currently no evaluation harness — that's a real gap. I'd build: (1) a golden-set of repos with known injected issues (seeded bugs/smells) and measure precision/recall of findings against that ground truth; (2) human-in-the-loop rating (accept/reject/edit rate on recommendations, tracked as a `RecommendationStatus` transition, which the domain model already supports); (3) LLM-as-judge scoring for explanation quality on the `EngineeringInsight` outputs (rubric: correctness, clarity, principle-grounding), used as a fast proxy alongside periodic human spot-checks; (4) regression tracking — re-run the same golden repos on every prompt/model change and diff the artifact outputs to catch silent quality regressions, similar to how `test_orchestrator_review_workflow_produces_typed_artifacts` locks in *count* invariants today but nothing about semantic quality.

### D6. The `ConceptTeacher` prompt doesn't ask the model to echo back the "topic" field, and the code does `parsed.setdefault("topic", topic)` before parsing. What class of LLM-integration bug does this defend against, and what's a more robust general pattern?

This defends against **schema drift between what you prompt for and what you require to construct your domain model** — the prompt template only asks for `explanation`/`examples`/`when_to_use`, but `parse_concept_teacher_output` expects a `topic` key; without the `setdefault`, a well-formed LLM response would still silently produce a wrong/generic `EngineeringInsight.topic`. The more robust general pattern is contract-first prompting: derive the expected-keys list from the same Pydantic model /parser you'll validate against (e.g., generate the "respond with only JSON containing keys: ..." instruction from the model's field names programmatically), so the prompt and the parser can never drift independently — today they're two hand-maintained strings (the `.txt` template and the parser function) that happen to be reconciled by a patch like this one, which is a fragile pattern at scale.

### D7. Describe the resilience story (retry/circuit-breaker/timeout) for a tool call to a *remote* model provider (e.g., Ollama down/slow) versus a local tool call (e.g., `repo_scanner`). Are they treated the same way today, and should they be?

Today, tool calls (repo_scanner, git_executor, diff_applier, verifier) go through `ToolAdapter`'s CB/retry/timeout stack via the registry's per-tool `RetryPolicy`/`CircuitBreakerConfig` (e.g., `repo_scanner` gets 3 attempts w/ exponential backoff, write tools get 1 attempt/no retry). **Model provider calls do not** — `IModelProvider.generate()` is called directly from reasoners with no adapter, no retry, no circuit breaker, no timeout enforcement. That's an architectural gap: an Ollama timeout or transient 5xx today just raises straight up through `ArchitectureReviewer.run()` and fails the whole workflow. I'd wrap `IModelProvider` behind the same `ToolAdapter` abstraction (or a sibling one) so model calls get the identical resilience treatment as tool calls — there's no principled reason model-provider I/O should be exempt from the exact reliability pattern already built for everything else.

---

## Section E — General System Design / CS Fundamentals (Repo-agnostic, common interview questions)

### E1. Design a URL shortener. What are the key components and trade-offs?

Core components: (1) ID generation — base62 counter (with sharding to avoid single point of contention) vs random + collision check vs Snowflake-style IDs; (2) write path — API → app server → DB (key-value store like DynamoDB/Cassandra, since access pattern is pure key lookup); (3) read path — cache-in-front (Redis) since reads vastly outnumber writes, with a CDN/edge cache for hot redirects; (4) redirect via 301 (cacheable, less server load) vs 302 (lets you track/change destination, no client-side caching) — trade-off between analytics needs and cache efficiency. At scale: partition by short-code hash, handle custom aliases as a separate uniqueness-checked path, add rate limiting on creation to prevent abuse, and expiry/GC for ephemeral links.

### E2. Explain CAP theorem and how it applies to choosing a database for a session-store like this project's `SessionRepository`.

CAP: under a network partition, you must choose Consistency or Availability (Partition tolerance is not optional in a distributed system). For a session store, strong consistency on session state usually matters more than availability during a rare partition (you don't want two nodes disagreeing about whether a task was already created) — favoring CP systems (e.g., a single-primary Postgres, or a consensus-backed store) over AP ones (e.g., a naive multi-master eventually-consistent store) unless you can tolerate stale reads of session artifacts, which for this "human reviews before approving" workflow is generally acceptable for *read* paths (list-artifacts) but not for the *write* path that decides "has this task already been persisted."

### E3. What's the difference between idempotency and exactly-once delivery? Where in this system would idempotency matter most?

Idempotency = performing the same operation multiple times has the same effect as performing it once (a property of the operation/handler). Exactly-once delivery = a *messaging/transport* guarantee that a message is processed exactly once — genuinely hard/expensive to achieve end-to-end in distributed systems; most real systems instead do at-least-once delivery + idempotent handlers to approximate it. In this project, `SQLiteSessionRepository.save_artifact`/`save_session` already use `INSERT OR REPLACE`, which is idempotent by primary key — re-running a persist call with the same artifact id is safe. `mentor apply` is the highest-value place to guarantee idempotency at scale (e.g., a retried "apply patch X" request must not double-commit or double-apply a diff) — currently protected loosely by `git apply --check` failing on an already-applied patch, but a formal idempotency key per apply-request would be more robust in a distributed/queued version.

### E4. Design a rate limiter. Name at least two algorithms and their trade-offs.

Token bucket: fixed capacity bucket refills at rate r; allows bursts up to bucket size, simple and widely used (this maps conceptually to nothing yet in this repo, but is exactly the kind of thing I'd add per-tenant on top of the existing per-tool `CircuitBreakerConfig`/`RetryPolicy`). Sliding window log/counter: tracks request timestamps (or counts per sub-window) to avoid the fixed-window boundary burst problem (e.g., 2x traffic exactly at a minute boundary). Trade-offs: token bucket is memory-cheap and burst-friendly but less precise about rate over arbitrary windows; sliding window is more precise but costs more memory/compute per key. At scale, a distributed rate limiter needs a shared store (Redis with atomic INCR+EXPIRE, or a Lua script) since per-instance in-memory limiting (like this project's in-memory `CircuitBreaker`) doesn't coordinate across a fleet.

### E5. What's the difference between a circuit breaker and a retry policy? Can you have one without the other, and why combine them?

Retry policy answers "should I try this failed call again, and how long should I wait?" — it's a *per-call* decision. Circuit breaker answers "given recent history of failures for this dependency, should I even attempt a call at all right now?" — it's an *aggregate, stateful* decision across many calls, protecting the *caller* from wasting resources on a dependency that's known to be down, and protecting the *callee* from being hammered while recovering (this maps directly to this project's `CircuitBreaker` 3-state machine: CLOSED → OPEN after `failure_threshold` consecutive failures → HALF_OPEN after `timeout_seconds` → CLOSED after `success_threshold` successes). You can have retries without a circuit breaker (just wasteful under sustained outages) or a circuit breaker without retries (fails fast on first error, no backoff at all) — combining them, as this project does in `ToolAdapter._execute_resilient`, is standard because they solve complementary problems: retry handles *transient* blips, circuit breaker handles *sustained* outages.

### E6. Explain the difference between horizontal and vertical scaling, and give an example of a component in a typical backend that scales better one way than the other.

Vertical scaling = bigger machine (more CPU/RAM/disk) for the same instance; simple, but has a hard ceiling and single point of failure. Horizontal scaling = more instances behind a load balancer/shard key; better for stateless compute (e.g., API/worker nodes running this project's async `Orchestrator.run_review` calls scale horizontally trivially since each request is independent). Stateful components like a single-writer relational database scale vertically more easily than horizontally (sharding a relational DB is a significant engineering effort — foreign keys, joins, and transactions across shards get hard), which is why systems typically scale the stateless tier horizontally while scaling the stateful tier vertically first, then introducing read replicas/sharding only once vertical limits are hit.

---

## Section F — Trade-offs & Judgment (Behavioral-Technical)

### F1. What's the single biggest technical risk in this codebase today, and how would you de-risk it in the next sprint?

The `reset --hard HEAD~1` rollback path in `undo`/`apply` failure handling (`cli.py`) is the highest-risk item — it can destroy uncommitted user work unrelated to the patch. De-risking in one sprint: stash-before-apply, apply-and-verify strictly on a disposable branch, and only ever touch the user's original branch/HEAD on explicit success — turning "rollback" into "never merged in the first place" rather than "undo a hard reset."

### F2. If you had only one week before this had to support real, messy, non-Python repos, what would you prioritize and what would you explicitly punt on?

Prioritize: making `RepositoryScanner` degrade gracefully for non-Python languages (file listing + git metadata always works; symbol extraction already has a tree-sitter path with regex fallback for Python — I'd at minimum make the "no symbols extracted" case explicit and non-fatal for other languages, and message that clearly in the report rather than silently reporting near-zero symbols as if that's meaningful). Punt on: full multi-language AST-level review depth (JS/Java/Go tree-sitter grammars, dependency graph builders) — ship "we understand your repo's shape and can still comment on architecture/structure generically," not deep per-language code review, and be honest about that limitation in the CLI output/report rather than pretending equal depth across languages.

### F3. Convince me *not* to add a distributed tracing system (OpenTelemetry) right now. Then convince me why I'm wrong.

**Against, for now:** it's a single-user local CLI process — there's no multi-service call graph to trace yet (one process, one DB file, one model provider call); structlog's `trace_id`/`task_id` binding already gives you correlated logs across a workflow within a run, which covers debugging *this* deployment shape. Adding OTel now is speculative infrastructure for a distributed topology that doesn't exist yet.

**Why I'm wrong:** the moment this becomes a service (Section B1) with queued workers, multiple model-provider backends, and MCP calls to *external* processes, you have a genuine multi-hop call graph, and retrofitting tracing after the fact (across worker boundaries, across the MCP protocol boundary) is much more expensive than instrumenting the `Orchestrator → Workflow → ToolAdapter/reasoner` boundaries with span context *now*, while the boundaries are still few and well-defined — logging alone won't tell you "which hop actually caused this task to take 8 seconds" once there are network calls involved.

### F4. Tell me about a trade-off you made in this project that you'd defend in an interview, and one decision you'd now reconsider.

**Defend:** hand-rolling `Orchestrator`/`Workflow`/`ToolRegistry` instead of adopting an agent framework — it kept every state transition explicit, typed, and testable (see the 24+ tool-registry tests and per-workflow tests), and avoided coupling the system's safety model (human-approval gates, agent-scoped tool policies) to a third-party framework's assumptions about how agents behave.

**Reconsider:** the dual `RetryPolicy`/`CircuitBreakerConfig` class pairs (Pydantic in `tools/models.py` vs dataclass in `tools/resilience.py`) with a manual conversion function (`_to_resilience_retry_policy`) — it was a reasonable "config vs execution engine" separation in the moment, but in hindsight it's a duplicated-source-of-truth risk I'd collapse into one model now, before more fields get added to only one side.

---

## Quick-Reference: Where to Look in the Code

| Topic | File |
|---|---|
| Orchestration + persistence | `src/mentor/application/orchestrator/orchestrator.py` |
| Workflow execution | `src/mentor/application/workflows/{review,explain,refactor}_workflow.py` |
| Tool registry + access control | `src/mentor/application/tools/{registry,definitions,models}.py` |
| Resilience (retry/CB/timeout) | `src/mentor/application/tools/resilience.py`, `adapters/base.py` |
| MCP integration | `src/mentor/application/tools/adapters/mcp_adapter.py` |
| Context reuse/freshness | `src/mentor/application/context/{broker,freshness,policies}.py` |
| Domain artifacts | `src/mentor/domain/{recommendation,insight,repository}/models.py` |
| Apply/undo/rollback | `src/mentor/presentation/cli.py`, `src/mentor/execution/{diff_applier,git_executor,verifier}.py` |
| Persistence schema | `src/mentor/infrastructure/sqlite_store.py` |
