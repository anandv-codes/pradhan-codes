# AI Mentor Engineering Handbook

**Executive Summary:** This project is an AI-powered software engineering mentor that guides developers through codebases via interactive CLI sessions. It uses agentic LLMs to review code, explain concepts, refactor, and apply changes, all while teaching the developer. This handbook describes the **vision**, **architecture**, and **engineering standards** for the mentor. It defines the core components (session, tasks, workspace, modules, orchestrator, tools), artifact schemas, coding conventions, and operational guidelines. Key rules are enforced throughout: **LLMs only reason and emit artifacts (no state changes)**; modules communicate **only via a shared SessionWorkspace**; the central **Orchestrator** owns the execution plan; only filtered context is passed to LLMs; and **high observability** (structured logging/tracing) is required in every workflow. This guide is concise (≤10 pages) but comprehensive, with diagrams, cheat-sheets, and checklists, enabling developers (and tools like Copilot) to start implementation without ambiguity.  

## Vision & Philosophy

- **AI Engineering Mentor:** A tool that *teaches* software engineering practices while autonomously improving a codebase. Every interaction is both functional (recommendations/patches) and educational (explanations/insights).  
- **Session-Based Learning:** The mentor operates in a **MentorSession** (aggregate) that spans multiple tasks. Each session represents a continuous mentoring conversation on one repository. Knowledge (insights, findings, context) *accumulates* across tasks in the session. Learning compounds over a session, but knowledge does not automatically persist beyond it. (When a repository changes, new analysis is triggered in the context of a resumed session.)  
- **Domain-Driven & Clean Architecture:** We follow Clean Architecture principles: core domain logic is independent of frameworks or LLM specifics. Code dependencies always point inwards. The **Domain layer** contains the entities (e.g. `MentorSession`, `EngineeringTask`, `Recommendation`), the **Application layer** orchestrates workflows and business rules, and the **Infrastructure layer** contains tools and external integrations (e.g. LLMs, Git). This separation makes the system modular, testable, and framework-agnostic.  
- **Hybrid Extensibility:** The core architecture is fixed, but new workflows, reasoning modules, tools, or model providers can be plugged in. We design stable interfaces so that most extensions do not require changing existing code. This balances robustness with flexibility.  
- **Agentic, Not Chaotic:** We employ a single **Orchestrator** agent that plans and executes a structured workflow (e.g. *Review*, *Explain*, *Refactor*) for each task. Sub-modules (Reviewers, Teachers, etc.) are specialized and stateless; they never mutate shared state directly. This follows the orchestrator–workers pattern (an LLM-driven orchestrator delegates to worker modules).  
- **LLMs as Reasoners:** The LLMs are used purely for reasoning: generating findings, recommendations, patch text, or natural-language explanations. They do **not** perform any code changes or update databases directly. Instead, their outputs are parsed into typed artifacts. The application logic owns all domain state and decisions. (In other words, the LLM is *not* an active agent with side effects; it’s a tool that produces structured information.)  
- **Fast Iteration, Testing Later:** We prioritize delivering a working MVP quickly. Emphasize integration first (end-to-end flows), then add unit tests gradually. This is a product goal, though critical core logic (e.g. synthesizer, orchestrator) should still be covered by tests.  
- **Transparency & Observability:** We log every action and decision. Each step in a workflow emits structured events (prompts, responses, tool calls, etc.) with correlation IDs. This makes the system’s reasoning transparent and debuggable.  

## Guiding Principles

- **LLMs Never Mutate State:** All LLM outputs must be translated into domain artifacts (DTOs). The system then explicitly applies any changes. No LLM callback or response should write to the file system, databases, or memory outside of returning text.  
- **Filtered Context Only:** Reasoning modules receive only the context they need (e.g. relevant code snippets, prior insights). We avoid sending the entire repository or conversation to the model at once. This improves performance and prompt reliability. The Orchestrator decides which parts of the session/workspace to include in each LLM call.  
- **Independent Modules:** Reasoning modules (e.g. `ArchitectureReviewer`, `CodeReviewer`, `ConceptTeacher`) do not call each other directly. They communicate only by reading from/writing to the **SessionWorkspace** via the KnowledgeSynthesizer. This avoids tight coupling and allows parallel development/testing.  
- **Centralized Planning:** A single orchestrator per task owns the execution plan. It selects which modules to invoke, in what order, and with what parameters. (Sub-steps may be encoded as pre- and post-tool hooks or refinement functions, but the Orchestrator remains the decision point.)  
- **Education-First Outputs:** Every workflow must produce not just code changes, but also human-readable educational output. For example, a code review yields `Recommendation` artifacts plus an `EngineeringInsight` summary explaining the rationale. Follow-up explanation requests should be simple extra tasks, not ad hoc script additions.  
- **Plug-and-Play Modeling:** We will initially implement with a local Ollama LLM (for privacy and cost), but design so that any LLM provider (OpenAI GPT, Anthropic Claude, etc.) can be added later. Abstractions and configs should allow selecting models per module.  
- **Security & Privacy:** We handle code and potential PII carefully. Sensitive data should be redacted or minimized in prompts. We operate *local-first* (Ollama) by default for privacy. All stored logs/data must be secured (e.g. encrypted at rest).  

## Architectural Overview

```mermaid
flowchart LR
    CLI[CLI: `mentor` commands] --> SessionMgr[SessionManager]
    SessionMgr --> SessionWS[SessionWorkspace (shared state)]
    SessionMgr --> Workflow[Workflow Executor]
    SessionWS --references--> ArtifactsDB[Artifacts Repository]
    Workflow --> Orchestrator
    Orchestrator -->|plan| Planner[Workflow Planner]
    Planner -->|tasks| TaskCtx[EngineeringTask]
    TaskCtx -->|context| Orchestrator
    Orchestrator --> Reasoner[Reasoning Modules]
    Reasoner -->|artifacts| Synthesizer[KnowledgeSynthesizer]
    Synthesizer --> SessionWS
    Synthesizer --> Report[EngineerReport]
    Orchestrator --> Executor[Execution Modules]
    Executor -->|apply patches| Codebase[Repository]
```

1. **CLI Layer:** The user runs commands (`mentor review`, `mentor explain ...`). The CLI driver interacts with the SessionManager to create or resume a `MentorSession`.  
2. **Session Layer:** A `MentorSession` instance (with unique ID) maintains the **SessionWorkspace**, a repository of shared data (repo metadata, insights, findings, etc.). The session persists between related commands.  
3. **Workflow/Task Layer:** Each CLI command creates an `EngineeringTask` with its own `TaskContext` (immutable during execution). The TaskContext includes the workspace snapshot, user input, repository path, etc.  
4. **Orchestrator & Planner:** The orchestrator, guided by a Planner, decomposes the task into ordered steps (e.g. repository scan → architecture review → code review → teaching). The planner can use simple rules or LLM-based planning if needed.  
5. **Reasoning Modules:** Each step invokes a reasoning module (e.g. `SymbolExtractor`, `ArchitectureReviewer`, `CodingTeacher`, etc.). These modules are *stateless functions* that take TaskContext input and emit typed artifacts (findings, recommendations, insights, patch proposals).  
6. **Knowledge Synthesizer:** After each module (or group of modules), the `KnowledgeSynthesizer` ingests all new artifacts, deduplicates or merges them (e.g. combining similar findings), updates the SessionWorkspace, and may produce combined outputs (e.g. an updated session timeline or a partial report).  
7. **Execution Modules:** For tasks that change code, execution tools (e.g. `GitExecutor`, `ASTRefactorer`) take patch artifacts and apply them to the codebase. These are controlled by the orchestrator as the final step, after human review if needed.  
8. **Reporting:** Optionally, at the end of a session or workflow, an `EngineerReport` can be generated summarizing all recommendations and insights in human-readable form.  

Each component’s responsibility is detailed below.

### Layer & Component Responsibilities

- **Domain Layer (Core Entities):**  
  - `MentorSession` (aggregate root): owns identity, timestamps, referenced insights, and completed tasks. It also contains the `SessionWorkspace`.  
  - `EngineeringTask`: represents one user invocation (e.g. "review repo"). It has an ID, status (pending/complete), timestamps, input data, and links to its output artifacts (findings, recommendations, insights).  
  - Entities/Value Objects: `Finding`, `Recommendation`, `EngineeringInsight`, `PatchProposal`, `VerificationResult`, etc. (See Artifact Contracts below.) These encapsulate all domain data.  
  - *Dependency Rule:* Domain code does not know about LLMs, CLI, or databases. Domain types should be simple POCOs/POJOs or data classes.  

- **Application Layer (Use Cases & Orchestration):**  
  - **Orchestrator:** The central controller of each task. It decides which reasoning modules to run and in what order, passes context to them, collects their outputs, and triggers the synthesizer and execution steps.  
  - **SessionManager:** Handles creation/resumption of sessions. Loads or initializes the SessionWorkspace. Ensures tasks belong to the correct session.  
  - **Workflow Planner:** (Optional) Could be a static script or an LLM plan generator. It defines steps of a workflow based on command type (e.g. `ReviewWorkflow`, `ExplainWorkflow`, `RefactorWorkflow`).  
  - **KnowledgeSynthesizer:** Aggregates module outputs. Rules here might merge duplicate findings or link related items. It writes new insights/recommendations into the SessionWorkspace and optionally generates narrative summarizations.  
  - **Repositories/Unit-of-Work:** Interfaces for persisting `MentorSession`, `EngineeringTask`, and artifacts to storage. (Could be file-based, DB, or in-memory for MVP.)  
  - *Example Flow:* For `mentor review .`, the workflow is:
    1. **Repository Scan:** Gather file list, build symbol index.
    2. **Architecture Review:** LLM or rules identify high-level code smells or design issues.
    3. **Code Review:** LLM inspects functions/modules for bugs, style, etc.
    4. **Teaching:** LLM generates an `EngineeringInsight` explaining key principles (e.g. dependency injection) identified in findings.
    5. **Recommendation Synthesizer:** Collate findings into actionable recommendations with severity.
    6. **(Optional) Patch Generation:** Create diffs or suggestions.
    7. **(Optional) Verification:** Run tests or static analyzers to confirm changes.
    Each step’s outputs feed the synthesizer and update the workspace.

- **Infrastructure Layer (LLMs, Tools, Providers):**  
  - **Reasoning Modules (LLM Callers):** Each is a self-contained agent, e.g. `ArchitectureReviewer`, `ConceptTutor`, `LintChecker`. They are stateless functions: given input (text/code), they return artifacts. Implementation-wise, they format prompts, call the LLM, and parse the JSON response. For instance, a `BugScanner` module might run `ollama.generate()` with a system prompt plus code snippet, expecting a JSON list of findings. They use the **Local Ollama** LLM by default (via a provider interface). Each module follows prompt-engineering rules (structured output, one task per call).  
  - **Execution Modules (Tools):** These perform concrete actions, e.g. `GitTool` (for diff/apply), `CodeExecutor` (runs tests), `SearchTool` (grep in repo), or `LocalASTParser`. They do not use LLMs; they implement actual code and then emit `PatchProposal` or `VerificationResult` artifacts. We treat them as “tool calls”. They should be idempotent and throw well-defined exceptions on failure.  
  - **Model Providers:** A thin abstraction (interface) for LLM access. We start with Ollama (local), but could add OpenAI, Claude, or custom models. The provider handles authentication, endpoint, and invocation (e.g. `ollama.chat()` or `ollama.generate()`). Use dependency injection so modules request an `ILLMProvider`.  
    - **Local (Ollama):** Runs models locally (e.g. Llama4, Gemma4). Pros: data privacy, no per-token cost, offline use. Cons: needs GPU/hardware, larger model downloads, latency on CPU.  
    - **Cloud:** (future) e.g. OpenAI or Anthropic. Pros: strongest performance on complex reasoning (multi-modal, very long context). Cons: cost per use, data goes to cloud.  
    - **Hugging Face / On-Prem:** Other on-prem LLM services (GGUF, etc.) can be added similarly.  
    <!-- Example comparison table (for illustration): -->
    | Provider      | Privacy         | Latency     | Cost Model        | Suitable Use                           |
    |---------------|-----------------|-------------|-------------------|----------------------------------------|
    | **Local (Ollama)**  | No network; high privacy | Low (LAN)  | Zero usage cost (once set up) | Code analysis, sensitive data        |
    | **Cloud (OpenAI)** | Data offsite; less private   | Higher    | Usage-based      | Complex reasoning, very long context  |
    | **Hybrid**    | Controlled share  | Adaptive    | Mixed            | Cost optimization (cheap tasks local, heavy tasks cloud) |

### Artifact Contracts (Typed Schemas)

All reasoning and execution outputs must adhere to well-defined schemas. Examples:

- **Finding**  
  | Field         | Type     | Description                                        |
  |---------------|----------|----------------------------------------------------|
  | `id`          | UUID     | Unique identifier                                 |
  | `filePath`    | string   | Source file path                                   |
  | `range`       | (line,col) pair | Location in file (or function name)            |
  | `description` | string   | Textual evidence or snippet                        |
  | `severity`    | enum     | e.g. `Hint`/`Warning`/`Error`                     |
  | `confidence`  | float    | [0.0–1.0] likelihood                              |
  | `createdAt`   | datetime | Timestamp (optional)                              |

- **Recommendation** (actionable suggestion)  
  | Field            | Type     | Description                                       |
  |------------------|----------|---------------------------------------------------|
  | `id`             | UUID     | Unique identifier                                |
  | `title`          | string   | Short summary                                    |
  | `description`    | string   | Detailed suggestion text                          |
  | `severity`       | enum     | Severity level (e.g. `High`, `Medium`, `Low`)    |
  | `confidence`     | float    | Model’s confidence                                |
  | `findingIds`     | [UUID]   | References to related Finding IDs                |
  | `status`         | enum     | `Open`/`Accepted`/`Closed`                       |
  | `createdAt`      | datetime | Timestamp                                        |

- **EngineeringInsight** (educational content)  
  | Field         | Type     | Description                                      |
  |---------------|----------|--------------------------------------------------|
  | `id`          | UUID     | Unique identifier                                |
  | `topic`       | string   | e.g. "Dependency Injection", "SOLID Principle"   |
  | `principles`  | [string] | Key bullet points or headings                    |
  | `explanation` | string   | Narrative or examples (rich text/markdown)       |
  | `examples`    | [string] | Code samples or analogies                        |
  | `tradeoffs`   | string   | Optional discussion of pros/cons                 |
  | `relatedIds`  | [UUID]   | Link to related recommendations/findings         |
  | `createdAt`   | datetime | Timestamp                                        |

- **PatchProposal**  
  | Field         | Type     | Description                                    |
  |---------------|----------|------------------------------------------------|
  | `id`          | UUID     | Unique identifier                              |
  | `changes`     | string   | Diff (unified or file patch format)            |
  | `description` | string   | Explanation of change                          |
  | `confidence`  | float    | Model’s confidence in correctness              |
  | `relatedId`   | UUID     | Associated Recommendation or Finding ID        |
  | `status`      | enum     | `Proposed`/`Applied`/`Rejected`                |
  | `createdAt`   | datetime | Timestamp                                      |

- **VerificationResult** (from tests or analysis)  
  | Field          | Type     | Description                                |
  |----------------|----------|--------------------------------------------|
  | `id`           | UUID     | Unique identifier                          |
  | `passed`       | bool     | Overall pass/fail                          |
  | `errors`       | [string] | List of error messages if failed           |
  | `duration`     | number   | Seconds taken                              |
  | `completedAt`  | datetime | Timestamp                                  |

These schemas should be enforced in code (e.g. with data classes or JSON schema validators) so that reasoning modules produce valid output every time.

### Folder Layout & Naming Conventions

Project structure example (language/runtime agnostic):

```
mentor/               # Root
├── domain/           # Entities and domain logic (MentorSession, Artifacts, Repositories)
├── application/      # Orchestrator, session manager, workflow planners, services
├── reasoning/        # Reasoning module implementations (Reviewers, Tutors, etc.)
├── execution/        # Execution tools (Git, AST tools, test runners)
├── infrastructure/   # LLM model providers, prompt templates, config
├── presentation/     # CLI handlers, I/O, report formatting
└── shared/           # Utilities, DTOs, common constants
```

**Naming rules:**
- **Packages/Directories:** lowercase or `kebab-case`.
- **Classes/Types:** `PascalCase`.  
  - e.g. `ReviewWorkflow`, `ArchitectureReviewer`, `ExplainConceptTask`, `OllamaModelProvider`.  
- **Variables/Methods:** `camelCase` or language idiomatic.  
- **Reasoning Modules:** suffix with `Reviewer`, `Teacher`, `Analyzer`, or `Provider`.  
- **Tasks/Workflows:** suffix with `Task` or `Workflow` (e.g. `RefactorTask`, `CleanUpWorkflow`).  
- **Execution Tools:** suffix with `Executor`, `Tool`, or `Adapter` (e.g. `GitExecutor`, `ASTParserTool`).  
- **Provider classes:** suffix with `Provider` (e.g. `OllamaProvider`, `OpenAIProvider`).  

Cheatsheet (**Naming**):

| Concept                   | Example Class Name          |
|---------------------------|-----------------------------|
| Mentor session            | `MentorSession`             |
| Engineering task/workflow | `ExplainConceptTask`        |
| Reasoning module          | `CodeReviewer`, `SymbolExtractor` |
| Execution tool            | `GitExecutor`, `CompileTool`|
| Model provider            | `OllamaProvider`, `CloudModelProvider` |
| Synthesizer or broker     | `KnowledgeSynthesizer`      |

### Dependency Injection & Factories

- All components should be instantiated and wired via dependency injection. For example, use a DI container or builder pattern to provide: 
  - The `SessionManager` with a persistence adapter.
  - Each reasoning module with the chosen LLM provider.
  - The orchestrator with references to modules and synthesizer.
- Do **not** use global singletons for state. Inject stateful objects (SessionWorkspace) into the orchestrator or task runner at runtime.
- Abstract external services behind interfaces (e.g. `IModelProvider`, `IGitService`). This enables mocking for tests.
- If the language requires manual wiring, provide a centralized `AppInitializer` or `Container` class. 

### Prompt Engineering Rules

- **System vs User Messages:** Use **system messages for instructions** (role and personality), and user messages for the user’s question or code context. Keep instructions natural and user-centric.  
- **Structured Output (JSON Schema):** Whenever expecting structured data, prefer the API’s JSON mode or schema output. Provide a JSON schema with descriptive field names (the schema guidance is field-specific, not a replacement for the system prompt). Example: 
  ```json
  {
    "type": "object",
    "properties": {
      "recommendations": { "type": "array", "items": { /* ... */ } },
      "insight":        { "type": "string" }
    },
    "required": ["recommendations"]
  }
  ```
  Then instruct: *“Please respond with valid JSON matching the above schema.”*  
- **Use Natural Language:** Do not over-formalize prompts. E.g., prefer *“Explain why this code needs refactoring.”* over *“Fill JSON field reason…”*.  
- **Prompt Templates:** Store all long prompts in `infrastructure/prompts/` (version-controlled text files) rather than inline strings. This allows tweaking without code changes.  
- **No Prose Parsing:** Wherever possible, ask LLMs to output JSON or YAML, never rely on raw text. Use prompts like “Respond **only** with valid JSON: {...}.”  
- **Context Management:** Limit conversation history by design. Only carry over relevant final answers, not intermediate “thoughts”. (With models like Gemma4, omit `<|think|>` tokens in user history.)  
- **Avoid Leakage:** Do not expose secret tokens or credentials in prompts. Validate/escape all user inputs before inclusion.  
- **Token Budgeting:** Be aware of token limits. For multi-turn tasks, truncate or summarize older context. Use shorter models (7B-13B) for lighter tasks, bigger models for heavy reasoning.

### Model Provider Abstraction

- Define an interface (e.g. `IModelProvider`) with methods like `chat(messages, params)` or `generate(prompt, params)`.  
- Implement `OllamaProvider` (local) that calls the Ollama API. Keep it thin: handle model selection, pass through prompt and parameters.  
- Plan for `CloudProvider` in future (uses OpenAI or others). The orchestration and modules should not know which provider is used.  
- **Ollama (Local) Usage:** Ollama’s HTTP API (or Python SDK) provides an OpenAI-compatible endpoint on `localhost:11434`. Use that for simplicity.  
- **Model Selection:** Configuration should allow specifying model by task. For instance, code analysis tasks might use a coding-optimized model (`dolphin3` or `codellama`), whereas conceptual explanations might use a smaller general model.  

### Observability & Logging

- **Structured Logging:** Emit JSON logs for all significant events: task start/end, module calls, prompts, LLM responses, tool invocations, errors. Include standardized fields (timestamp, taskID, moduleName, eventType, details). For example, a log entry might be:  
  ```json
  {"timestamp":"...","sessionId":"...","taskId":"...","module":"ArchitectureReviewer","event":"prompt","prompt":"<text>","traceId":"..."}
  ```  
- **Tracing:** Correlate logs with `trace_id` and `span_id` (e.g. using OpenTelemetry) so one can reconstruct the full workflow tree. Log at least the following for each LLM call: model name, prompt content, token usage (in/out), response time, and response (or a reference to it).  
- **Log Contents:** Do not log raw secrets or sensitive code. If needed, hash or redact PII (but include a mention that something was redacted).  
- **Observability Hooks:** Every reasoning module and tool should log before/after invocation. The KnowledgeSynthesizer should log when merging artifacts. Define events like: `WorkflowStarted`, `ModuleInvoked`, `ModuleCompleted`, `KnowledgeUpdated`, `WorkflowFinished`. A typical trace might include prompts and answers with IDs linking them.  
- **Failures:** Log exceptions with stack trace and context. If an LLM output fails schema validation, log the raw output and error.  

*“Structured logs (JSON rather than free text) are non-negotiable for AI systems… A structured log entry for an LLM call includes trace_id, span_id, model name, token counts, latency, finish reason, and a hashed user ID.”*

### Prompt Templates and Examples (Cheat-Sheet)

- **Review Workflow Prompt (template):**  
  > *System:* “You are a senior software engineer. You will review provided code and generate JSON output of issues.”  
  > *User:* “Review the following code and return `findings` (code problems) and `recommendations`.”  
- **Explain Workflow Prompt:**  
  > *System:* “You are a computer science professor. Explain the concept requested by the user in detail.”  
  > *User:* “Explain the concept of Dependency Injection.”  
- **JSON Response Example:**  
  ```json
  {
    "findings": [{"id":"...","description":"Null check missing","severity":"Error"}],
    "recommendations": [{"id":"...","title":"Add null check","description":"...","findingIds":["..."]}],
    "insight": {"id":"...","topic":"Null Safety","explanation":"..."}
  }
  ```

Ensure each prompt leads to **valid JSON** matching the schema, and test templates separately.

### Security & Privacy

- **Minimal Data Exposure:** Only include the code/data needed for the task. For example, do not send entire git history or large binaries to the model. Scrub out passwords, tokens, or PII before including text.  
- **Local-first Processing:** By default use the local Ollama model so data never leaves the machine. This mitigates third-party data risk.  
- **Encryption & Access Control:** Any stored session or log data should be encrypted at rest. Use RBAC so only authorized users can resume sessions or view reports (even if CLI-only, note this if integrating into larger system).  
- **Compliance:** If handling regulated data (PII, HIPAA, etc.), implement anonymization or explicit consent flows. Refer to guidelines: *“Data Encryption… minimise sensitive data, classify assets, and control AI data access”*.  
- **Audit Trails:** Maintain logs of who triggered which task and when, especially for applied changes. This helps in accountability.

### Anti-Patterns

- **Embedding LLM Logic in Domain:** *Don’t* let LLM code directly create domain objects or call services. Always parse the LLM’s text into a DTO and validate it before using.  
- **Shared Mutable State:** *Avoid* global variables or singletons for context. All session state changes must go through the SessionWorkspace.  
- **Cross-Module Calls:** *Never* have one reasoning module call another directly. Use the KnowledgeSynthesizer to share results instead.  
- **Hardcoding in Prompts:** *Don’t* concatenate secrets or file paths into prompts without sanitization.  
- **Helper Dishes:** *Avoid* catch-all “helper” modules with mixed responsibilities. Each module should have one focus (single responsibility).  
- **Bypassing Orchestrator:** *Avoid* modules directly invoking executors or session changes. Orchestrator/synthesizer should mediate.  
- **Stringly-Typed Data:** *Never* use generic `Map<string,object>` for artifacts. Always use typed classes or schemas.  

### Testing Strategy

- **Unit Tests:** Cover core domain logic and utility functions first (e.g. artifact merging, diff generation, session management). Write unit tests for each reasoning module by mocking the LLM provider.  
- **Integration Tests:** Build end-to-end tests for each workflow. Example: simulate `mentor review` on a toy repo and verify correct recommendations/patches are produced.  
- **Scenario Tests:** At the end of development, write scripted scenarios of multi-task sessions: e.g. `mentor review`, then `mentor explain ...`, checking the session workspace evolves correctly.  
- **Mock Providers:** Use fake LLM providers (return canned JSON) to test orchestrator/synthesizer behavior.  
- **Fast Iteration:** Start with simple cases (single file, obvious issues) and add tests for complex scenarios later. Focus on enabling CI early, but don’t aim for 100% coverage from day one.

### Code Conventions

- **Language/Framework:** Left unspecified. However, choose a language with good DI/test support (e.g. Python, C#, Java, TS). Use type hints or interfaces liberally.  
- **Formatting & Style:** Follow standard style guides (PEP8, Google Style, etc.) for the chosen language. Enforce linting and formatting (e.g. Prettier, black, dotnet-format).  
- **Logging/Exceptions:** Log all exceptions. Don’t catch broad exceptions silently. Use custom exception types for expected errors (e.g. `PromptParseException`).  
- **Branching & Versioning:** Use feature branches, pull requests, and semantic versioning. Every PR should reference a workflow or task from the backlog.  

### Checklists & Roadmap

**ADR (Architectural Decision Record) Checklist:** Before making or reviewing any architectural choice, document:  
- **Decision:** What was decided.  
- **Alternatives:** What else was considered.  
- **Consequences:** Pros/cons and rationale.  
- (Example ADR topics: *Session as aggregate root*, *Stateless modules*, *Persisting session vs ephemeral context*.)  

**Pull Request Checklist:** Ensure each PR:  
- Follows coding conventions and naming rules.  
- Includes/updates tests for new behavior.  
- Adds necessary logging/tracing for new steps.  
- Does not introduce new secrets or hard-coded values.  
- Updates documentation/comments for new interfaces or components.  
- Has passed code review (e.g. at least one other engineer).  

**Definition of Done:** A feature is “done” when:  
- All acceptance criteria for the user story are met.  
- Code is merged into `main` with no critical bugs.  
- Automated tests covering the new code are passing.  
- No linting or type errors.  
- Session or domain state is consistent (e.g., all tasks link to the correct session).  
- Any data migrations or config changes are documented.  

**4-Week Implementation Roadmap:**  
| Week | Goals and Deliverables                                                       | Tests/Validation                                |
|------|------------------------------------------------------------------------------|-------------------------------------------------|
| **1**  | - Establish basic CLI & session scaffolding (`MentorSession`, `EngineeringTask`).<br>- Implement repository scanner (symbol index) and basic `ReviewWorkflow` outline.<br>- Create simple ReasoningModules (e.g. `TodoFinder`) that detect obvious issues.<br>- Hook up Ollama provider and test simple prompt. | - Unit test: session/task creation.<br>- Integration: `mentor review` on demo repo outputs dummy findings. |
| **2**  | - Flesh out `ArchitectureReviewer`, `CodeReviewer`, and a `ConceptTeacher` module.<br>- Build `KnowledgeSynthesizer` to merge findings and produce a recommendation list.<br>- Implement `ExplainWorkflow` for user concept queries.<br>- Start inline prompts and schemas for structured output. | - Unit test: Synthesizer merges duplicates.<br>- Integration: multi-step `mentor review` with sample code, expect multiple recommendations. |
| **3**  | - Add `RefactorWorkflow` and `PatchProposal` generation (e.g. code transformation suggestions).<br>- Implement `ExecutionModules` (`GitExecutor`, `ApplyPatch` tools) to apply approved patches.<br>- Add verification step (run lint/tests on modified code, output `VerificationResult`).<br>- Extend `SessionWorkspace` to track applied changes. | - Integration: after a review, auto-generate a patch and apply it to a test repo. Verify file changes.<br>- Scenario test: `mentor review` followed by `mentor apply`, confirm code updates. |
| **4**  | - Implement observability: add structured logging and tracing (introduce `trace_id` spans).<br>- Refine prompt templates, add more example tasks (e.g. `mentor refactor`).<br>- Integrate additional models/providers if needed (e.g. Cloud or alternate local models).<br>- Polish error handling, finalize folders/naming, and write final documentation. | - Integration: end-to-end `mentor` scenarios run in CI with logs showing structured traces.<br>- Review PRs for consistency with handbook.<br>- Final QA: simulate real user sessions and manual verify outputs. |

## References

This handbook draws on established best practices for AI agents and software architecture. Notably, we use Clean Architecture principles and agentic system patterns (e.g. orchestrator–workers). We follow prompt engineering guidelines for structured output and leverage local LLMs for privacy/cost benefits. Observability and logging guidance are based on modern AI trace best practices. Security advice (data minimization, encryption, RBAC) is informed by AI data protection literature. These references underpin the rules and designs in this guide.