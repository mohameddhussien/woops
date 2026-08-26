# Feature Spec — Dependency Detection (Pydantic-typed, agent-readable)

Phase 9. Detect Python dependencies and versions in a selected repository and
return a typed `RepositoryDependencies` model. The agent (LangGraph) consumes the
typed model directly; the Streamlit UI displays it.

> **Post-pivot.** The detector is a **Pydantic-typed** function (no dict parsing
> downstream). The agent can call it via the `mcp__github__*` tools to read
> `requirements.txt` and `pyproject.toml` from the user's repo; the result lands
> in `WoOpsState.repository_dependencies` and feeds the deterministic retrieval
> layer (`evidence_retrieval.py`).

## Purpose

Parse the repository's dependency manifests, extract current pinned versions, and
match them against the frozen supported packages to identify upgrade scenarios —
all into a typed Pydantic model so neither the agent nor the UI ever re-parses a
dict.

## User story

As a developer, I connect my repository and immediately see which of my
dependencies WoOps supports and what upgrade scenarios are available — and as the
agent, I receive a typed `RepositoryDependencies` model I can iterate over without
guessing at field names.

## Inputs

- Selected GitHub repository (via the OAuth UI flow in `github-integration.md`).
- Manifest files: `requirements.txt`, `pyproject.toml`, `Pipfile`. Lock files
  (`poetry.lock`, `uv.lock`) are read-only if present, for exact pins.
- A `GitHubMCPClient` (from the MCP server) for the agent path, or a local
  `pathlib.Path` for the demo-mode / fixture path.

## Outputs

A typed `RepositoryDependencies` Pydantic model (`schemas/dataset.py`):

```
RepositoryDependencies(
    repository: str,                       # "owner/repo" or local path
    default_branch: str,                   # "main" / "master" / etc.
    manifests_found: list[ManifestRef],    # which files existed
    packages: list[PackageMatch],          # matched against SUPPORTED_PACKAGES
    other_dependencies: list[str],         # outside the supported set
    unknowns: list[UnknownDependency],     # unpinned, ambiguous, etc.
)
```

### `PackageMatch`

```
package: PackageLiteral            # one of the six supported
current_version: str | None        # parsed pin, or None if unpinned
to_version: str                    # frozen matrix target
strategy: VersionJump              # major / minor / patch
source_manifest: ManifestRef       # which file declared the pin
evidence_count: int                # # of LogEntry items in (from, to]
```

### `UnknownDependency`

```
name: str
reason: Literal["unpinned","ambiguous_range","not_in_matrix","unparseable_manifest"]
manifest: ManifestRef
```

## Behavior (frozen)

1. **Locate manifests** at repo root (and common subdirectories: `src/`,
   `app/`, `service/`). If a manifest declares the dependency multiple times,
   the **first** occurrence wins; the others are reported in `unknowns` with
   `reason="ambiguous_range"`.
2. **Parse pins** conservatively: `==` and `~=` are exact / compatible-release
   pins. `>=` without an upper bound is treated as "at least" — the
   `current_version` is set to the lower bound; the `UnknownDependency` block
   records the range as `unknown` if no upper bound is found. Unpinned
   dependencies report `unknown` rather than guess.
3. **Match against `SUPPORTED_PACKAGES`** = `[pydantic, django, flask, numpy,
   pandas, sqlalchemy]`. Match is case-insensitive on the package name.
4. **Map to frozen matrix** by `(package, current_version)`. If the repository's
   version is not a baseline in the matrix, the `PackageMatch.to_version` is set
   to `"unknown"` and the `UnknownDependency` block records the reason.
5. **Validate** the assembled model with Pydantic. Any validation error is a
   parser bug, not a soft failure.

## Interface (frozen)

```python
from woops.src.dependency_detection import detect_dependencies
from woops.src.schemas.dataset import RepositoryDependencies

deps: RepositoryDependencies = detect_dependencies(
    repo="owner/repo",                  # or local path for demo mode
    github_mcp_client=client,           # optional; falls back to local read
    settings=settings,
)
```

The function is deterministic on the same inputs (modulo network errors).

## Boundaries (frozen)

- **Fully deterministic.** No AI, no LLM, no heuristic guessing.
- **Never guess a version:** unpinned or ambiguous → explicit `unknown` in
  `PackageMatch.current_version` and an `UnknownDependency` entry.
- **No business logic in `schemas/dataset.py`** — `RepositoryDependencies` and
  `PackageMatch` are pure Pydantic models.
- **No hand-rolled HTTP client.** The detector reads files via the GitHub MCP
  client (or local FS); no `httpx` / `requests`.

## Anti-hallucination guarantees

- The agent cannot fabricate a `PackageMatch.current_version` — it comes from the
  parsed manifest, validated by Pydantic.
- The agent cannot add a package outside `SUPPORTED_PACKAGES` without it landing
  in `other_dependencies` (typed, visible in the UI).
- The agent cannot pick a `to_version` outside the frozen matrix — the
  `PackageMatch.to_version` field is a `Literal` of the matrix targets.

## Acceptance criteria

1. A `requirements.txt` containing `pydantic==1.10.26` and `numpy==1.26.4` yields
   exactly those two `PackageMatch`es with correct `current_version` and the
   correct `to_version` from the frozen matrix.
2. An unpinned `flask` in `pyproject.toml` reports `current_version=None` in
   `PackageMatch` and an `UnknownDependency` with `reason="unpinned"`.
3. A package outside `SUPPORTED_PACKAGES` (e.g., `requests`) appears in
   `other_dependencies` and **not** in `packages`.
4. A `pyproject.toml` with `pydantic>=2.0` (no upper bound) reports
   `current_version="2.0"` (the lower bound) and an `UnknownDependency` with
   `reason="ambiguous_range"`.
5. The detector never returns a dict; the return type is a Pydantic model.
6. Running the detector twice on the same repository produces identical
   `RepositoryDependencies` (excluding `id` and `timestamp_iso`).

## Out of scope

- Non-Python ecosystems (npm / Maven / Go / Cargo).
- Automatic version resolution against registries.
- Transitive-dependency graph construction (future enhancement; the frozen matrix
  is a flat list).
- LLM-assisted manifest parsing (the dataset is small; parsing is deterministic).
- Hand-rolled `tomli` / `requirements` parsers (use stdlib + `tomllib` in
  Python 3.11+).

## See also

- `data-contracts.md` §1 — the dataset schema (which `PackageMatch` parallels).
- `architecture-context.md` — `SUPPORTED_PACKAGES` and the matrix.
- `static-context-rag.md` — how the matched scenarios feed `UpgradeContext`.
- `github-integration.md` — how the agent reads manifests via the GitHub MCP
  client.
- `code-standards.md` — separation of validation from logic, "prefer ready-made".
