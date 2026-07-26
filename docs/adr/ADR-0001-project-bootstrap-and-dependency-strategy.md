# ADR-0001: Project Bootstrap Layout & Dependency Installation Strategy

> Status: Accepted
> Date: 2026-07-26
> Deciders: Project maintainer
> Related: [technical-decisions.md](../engineering/techincal-decisions.md), [Phase 3 — Component Design](../architecture/Phase_3_Component_Design_and_Interfaces.md), [Phase 0 Implementation Plan](../planning/Phase_0_Implementation_Plan.md)

---

## Context

[technical-decisions.md](../engineering/techincal-decisions.md) already fixes the language (Python 3.13), package manager (`uv`), CLI framework (Typer), and high-level package tree (`domain/`, `application/`, `reasoning/`, `execution/`, `infrastructure/`, `presentation/`). It does **not** decide:

1. Whether the `mentor/` package tree lives at the repo root or under a `src/` layout.
2. Which concrete Python library is used to talk to Ollama.
3. How Tree-sitter language grammars are obtained (Tree-sitter core is a parsing library; grammars for each language are separate packages/binaries).
4. Whether dependency versions are pinned by hand or left to the package manager's resolver/lockfile.

These decisions must be made before Task 1 (project bootstrap) can be executed unambiguously.

---

## Decision

1. **Use a `src/` layout.** The installable package lives at `src/mentor/`, not `mentor/` at the repo root.
2. **Use the official `ollama` PyPI package** as the `IModelProvider` implementation's transport for the local Ollama runtime.
3. **Use `tree-sitter` + `tree-sitter-language-pack`** — the core parser library plus a single bundled package that provides prebuilt grammars for all languages needed (Python, JS/TS, C#, etc.), instead of installing separate `tree-sitter-<language>` packages one at a time.
4. **Do not hand-pin dependency versions.** Every dependency is added via `uv add <package>` with no version specifier. `uv` resolves the latest compatible version and records the exact resolved versions in `uv.lock`, which is committed to the repository. Version bumps happen later, deliberately, via `uv lock --upgrade`.

---

## Alternatives Considered

| #   | Alternative                                                                                      | Rejected because                                                                                                                                                                                                                                   |
| --- | ------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1a  | Flat layout (`mentor/` at repo root, alongside `tests/`)                                         | Risks accidentally importing the package from the working directory instead of the installed environment, hiding packaging bugs; `src/` layout is the current Python packaging best practice and is what `uv init --package` scaffolds by default. |
| 2a  | Hand-rolled HTTP client against Ollama's REST API                                                | Reinvents request/response handling and streaming that the official client already provides; contradicts KISS.                                                                                                                                     |
| 3a  | Installing individual `tree-sitter-python`, `tree-sitter-javascript`, etc. packages per language | More packages to track/update individually for no MVP benefit; `tree-sitter-language-pack` bundles the common grammars needed for repository analysis.                                                                                             |
| 4a  | Manually pinning exact versions in `pyproject.toml` at bootstrap time                            | Contradicts the explicit instruction to ignore versions during initial setup; hand-pinning without evaluation adds maintenance overhead with no MVP benefit. `uv.lock` already gives full reproducibility.                                         |

---

## Consequences

- Import path in code is always `from mentor.<layer>...` regardless of current working directory; running the CLI requires `uv run mentor` or an installed console-script entry point (not `python src/mentor/...`).
- Adding a new language to repository analysis later means confirming it is covered by `tree-sitter-language-pack`; if not, an additional `tree-sitter-<language>` package must be added and this ADR's decision #3 revisited.
- `uv.lock` must be committed to version control and kept in sync (`uv sync`) by every contributor; CI (when introduced) must run `uv sync --locked` to fail on drift.
- Because versions aren't pinned in `pyproject.toml`, the first `uv add` run establishes the initial baseline in `uv.lock` — this file becomes the source of truth for "what version is actually installed," not this ADR or the implementation plan.

---

## Status

Accepted for Phase 0 (MVP). Revisit if:

- The project needs to support multiple installable packages (monorepo) — may require workspace features (`uv workspace`).
- A required language grammar isn't available in `tree-sitter-language-pack`.
