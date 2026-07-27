# Phase 1 lifecycle and reasoning-flow learnings

## Scope

Covers conceptual lessons from closing out the Phase 1 tasks: session/task lifecycle,
deterministic repository scanning, and wiring the orchestrator to the reasoning layer
(review, explain, refactor).

## Tie child objects to their parent explicitly

`EngineeringTask` has a `session_id` field, but `SessionManager.create_task()` was only
appending the task id to the session's `task_ids` list without ever setting
`task.session_id`. A parent-child relationship recorded on only one side is a partial
contract — assert both directions (`session.task_ids` contains the task, and
`task.session_id` points back to the session) so resumed state is unambiguous.

## Normalize paths at the source, not at every call site

`RepositoryScanner` used `str(Path(f))`, which is platform-dependent: it emits
backslashes on Windows and forward slashes elsewhere. Domain data (file lists, symbol
keys) that gets persisted, diffed, or compared across environments should be
normalized once, at the point of creation (`Path.as_posix()`), rather than asking every
consumer/test to tolerate both separators.

## An "empty" git repo is not the same as "no metadata"

A freshly `git init`-ed repo with zero commits still has a valid symbolic `HEAD` ref, so
`repo.active_branch.name` resolves to a real branch name (e.g. `master`/`main`) even
though `repo.head.is_valid()` is `False`. Only commit-dependent data (the commit hash)
is genuinely unavailable pre-commit. Don't assume "no commits" implies "no branch" —
verify against the actual library behavior instead of guessing.

## Reasoners that already parse output should not be re-parsed downstream

`ArchitectureReviewer`, `CodeReviewer`, and `ConceptTeacher` each parse the raw model
provider JSON into typed domain models internally (via
`mentor/application/reasoning/parsers.py`). `KnowledgeSynthesizer.synthesize()` was
written as if it received *raw* JSON and re-ran those same parser functions on
already-typed output. Because the typed shape doesn't match what the parser expects,
this failed silently — no exception, just wrong/empty results — which is the most
dangerous kind of bug because tests that only check "does a report get produced"
don't catch it. When a value passes through multiple layers, pin down and document
the exact shape (raw dict vs. typed model) at each boundary, and assert on it with a
regression test that checks concrete counts/content, not just presence of a substring.

## A type-check gate can silently discard a whole branch of output

`Orchestrator.run_review()` gated whether `teach_out` reached the synthesizer with
`isinstance(teach_out, dict)`. Since `ConceptTeacher.run()` actually returns an
`EngineeringInsight` (not a `dict`), that check was always `False`, and the teaching
insight was dropped every time without error. Defensive `isinstance` checks are good
practice at boundaries, but the check must match the *actual* declared return type of
the thing being checked, not an assumption about it.

## A prompt that doesn't ask for a field can't expect that field back

`ConceptTeacher`'s prompt asked the provider for `explanation`, `examples`, and
`when_to_use`, but never asked it to echo back a `topic` field. When the provider
returned valid JSON, the caller-supplied `topic` kwarg was discarded, and parsing fell
back to a generic default. Whenever a value must survive a round trip through an LLM
(or any external system) that isn't obligated to preserve it, merge it back in
explicitly after parsing (`parsed.setdefault("topic", topic)`) rather than relying on
the response to include it.

## Don't discard the context you already computed

`Orchestrator.run_refactor()` ran `RepositoryScanner.scan()` but never used the
result — the `RefactoringPlanner` reasoned only over the caller-supplied context, not
the actual repository. Wire the scan output into the `TaskContext` that gets passed
downstream, but guard for a scan returning `None` (e.g. a stubbed/mocked scanner in
tests) so this stays optional context enrichment, not a hard dependency.

## Consolidate repeated persistence/session logic into small helpers

`run_review` and `run_refactor` each had near-identical inline blocks for
"load a session by id or create one, then save an artifact and link it to the
workspace, swallowing individual failures." Extracting `_load_or_create_session()`
and `_persist_artifact()` removed the duplication and meant a new workflow method
(`run_explain`) could reuse a single, already-tested implementation instead of
re-deriving the same logic (and its edge cases) a third time.

## A silent fallback in persistence can hide a missing registration

`SQLiteSessionRepository.get_artifact()` tries to reconstruct the original typed
model via `artifact_registry.instantiate_from_payload()`, and falls back to a
generic wrapper model (`GenericArtifact`) if the type name isn't in the registry —
with no error or warning either way. `EngineeringInsight` was never added to
`artifact_registry.py`'s registration list, so every explain-flow insight was
silently deserialized as a `GenericArtifact` instead of an `EngineeringInsight`,
even though `save_artifact()` succeeded. This class of bug only surfaces when a
test asserts the *concrete type* of what comes back (`isinstance(x, RealModel)`),
not just that persistence "didn't raise." When a repository/store has a silent
fallback path for unknown types, treat every new persisted domain model as
needing an explicit registration step, and add a type-identity assertion to the
first test that exercises it.

## Test workflow

- Write a regression test that pins the *exact* expected counts/content
  (`"Findings: 2"`, `"Recommendations: 2"`) rather than just asserting a key is
  present in the output — substring-presence assertions do not catch a reasoner's
  output being silently dropped or replaced with a fallback.
- When fixing a bug that a previous test's assertion was actually pinned to (e.g. the
  `ConceptTeacher` topic fallback), update that assertion as part of the same change
  and explain why in a comment, so the test continues to document real behavior.
