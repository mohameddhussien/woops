# Feature Spec — Dependency Detection

Phase 6. Detect Python dependencies and versions in a selected repository.

## Purpose

Parse the repository's dependency manifests, extract current pinned versions, and match them
against the frozen supported packages to identify upgrade scenarios.

## User story

As a developer, I connect my repository and immediately see which of my dependencies WoOps
supports and what upgrade scenarios are available.

## Inputs

- Selected GitHub repository (via github-integration feature).
- Manifest files: `requirements.txt`, `pyproject.toml`, `Pipfile` (lock files
  `poetry.lock`/`uv.lock` read-only if present for exact pins).

## Outputs

- Detected dependencies with current versions.
- Matched scenarios: `{package, fromVersion, toVersion, strategy(major|minor|patch)}` mapped to
  the frozen matrix.
- Count summary: "N supported dependencies detected".

## Behavior

1. Locate manifest files at repo root (and common subdirectories).
2. Parse pins (`==`, `~=`, `>=` — treat ranges conservatively; if unpinned → `unknown`).
3. Match package names against `SUPPORTED_PACKAGES`
   = [pydantic, django, flask, numpy, pandas, sqlalchemy].
4. Map matched (package, current version) onto the frozen matrix scenario whose `fromVersion`
   matches; if the repo's version doesn't match any frozen baseline, mark scenario as
   `not-in-matrix` and exclude from scoring.

## Boundaries

- Fully deterministic. No AI. No network beyond manifest fetch.
- Never guess a version: unpinned or ambiguous → explicit `unknown`.

## Acceptance criteria

1. A requirements.txt containing pydantic + numpy yields exactly those two matches with correct
   current versions.
2. Unpinned dependency reports `unknown`, not a guessed version.
3. Packages outside SUPPORTED_PACKAGES are listed but not scored.

## Out of scope

Non-Python ecosystems (npm/Maven/Go/Cargo), automatic version resolution against registries,
transitive-dependency graph construction (future enhancement).