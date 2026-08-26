# Feature Spec — Static-Context RAG

Phase 10. Deterministic evidence retrieval for agent prompts.

## Purpose

Retrieve only the dependency evidence relevant to a specific upgrade (package + version interval),
prioritize it, and build a compact prompt context — without any vector database.

## User story

As the system, when preparing the agent's prompt for "pydantic 1.10.26 → 2.13.4", I must send
only the relevant, prioritized evidence logs — never the entire dataset.

## Inputs

- `data/woops_dependency_logs.json` (frozen).
- Target scenario: package name, fromVersion, toVersion.
- Optional: repository context excerpt (affected files, test failures) to interleave.

## Outputs

- Filtered, prioritized evidence list (LogEntry shapes with provenance intact).
- Compact context block formatted for the agent prompt (bounded token size).

## Behavior

1. Identify package → filter logs by package.
2. Filter by version interval `(fromVersion, toVersion]` (half-open; baseline notes excluded,
   target version included).
3. Prioritize: breaking_change > security issue > deprecation > guide > other
   (fix/feature already mapped to other at scoring time; keep raw types here if useful).
4. Truncate/budget: cap total context size; drop lowest-priority items first; never fabricate
   replacements for dropped items.
5. Format each item with description + version + type + sourceUrl.

## Boundaries

- Fully deterministic retrieval — this is explicitly NOT production RAG.
- No embeddings, no vector DB in the PoC. A future swap to semantic retrieval must preserve
  provenance fields and the interval filter as a pre-filter.
- The dataset is read-only; retrieval never mutates it.

## Acceptance criteria

1. Retrieval for pydantic 1.10.26→2.13.4 returns exactly the dataset logs within that interval —
   verified against direct JSON filtering in a test.
2. No log outside `(from, to]` ever appears in output.
3. Context block stays under the configured token budget; overflow drops lowest priority first.
4. Every emitted item retains sourceUrl (or explicit empty-string marker).

## Out of scope

Semantic search, cross-package evidence merging, user-facing search UI.