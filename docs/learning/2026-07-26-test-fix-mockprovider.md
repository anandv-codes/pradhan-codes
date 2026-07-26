# Test failure: reasoner unit test — MockProvider JSON contents

Date: 2026-07-26

Summary

- A unit test for the reasoning modules failed because the mocked LLM response did not contain the expected topic/target text (e.g. `unit testing`, `module X`) inside the structured JSON fields the parsers used.

Reproduction

- Run: `uv run pytest -q tests/application/test_reasoners.py`
- Failure: assertion that the parsed `EngineeringInsight`/`PatchProposal` contains the requested topic/target string.

Root cause

- `MockProvider.generate()` returned a canned JSON response where key fields (`summary`, `plan`, `explanation`) did not include the original prompt text. Reasoner parsers expected the prompt-derived values to appear in the JSON (so tests could assert them), which led to the mismatch.

Fix applied

- Updated `MockProvider.generate()` to include the prompt string in the relevant JSON fields:
  - `summary` now contains the prompt
  - `plan` now includes a step with the prompt
  - `explanation` contains the prompt

Files changed

- `src/mentor/application/models/provider.py` (MockProvider JSON response content updated)

Why this helps

- Unit tests for reasoners assert that parsed domain models include user-provided inputs (topic/target). Making the mock echo the prompt into structured fields ensures tests validate end-to-end parsing logic instead of failing due to unrealistic canned responses.

Prevention / Best practices

- Design mock LLM responses to mirror the real LLM's structured-output behavior and include relevant prompt-derived content used by downstream parsers and assertions.
- When adding new structured-output keys, update both the `MockProvider` and tests that assert on those keys.

Follow-ups

- Consider adding a small helper for building realistic mock JSON responses so tests can opt-in to what fields should echo the prompt (reduces ad-hoc string concatenation inside the mock).
