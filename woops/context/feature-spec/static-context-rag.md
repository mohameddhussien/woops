# Feature Spec — Static-Context RAG (deterministic retrieval → typed `UpgradeContext`)

Phase 11. The deterministic evidence-retrieval layer that produces a typed
`UpgradeContext` for the agent. Not a vector DB. Not an LLM call. A pure
Pydantic-validated function over the frozen dataset.

> **Post-pivot.** This layer feeds the **LangGraph Planner node** with the typed
> `UpgradeContext` it will decompose into subtasks. The retrieval itself remains
> 100% deterministic and free of LLM involvement — the agent's job is to *act* on
> the context, not to *retrieve* it. The boundary is sharp: deterministic retrieval
> ends, agent reasoning begins, and the two are connected by a single typed object.

## Purpose

Given a target scenario (package + `fromVersion` + `toVersion`) and a typed
repository evidence bundle, retrieve only the dependency evidence relevant to the
upgrade, prioritize it, and produce a compact typed `UpgradeContext` — without any
vector database and without any LLM call.

## User story

As the system, when preparing the agent's input for "pydantic 1.10.26 → 2.13.4", I
must send only the relevant, prioritized, **typed** evidence — never the entire
dataset and never a free-form dict the LLM could misread.

## Inputs

- `data/woops_dependency_logs.json` (frozen). Loaded once via
  `DependencyDataset.model_validate_json(path.read_text())` into a typed
  `DependencyDataset`.
- Target scenario: `package` (one of the six supported), `fromVersion`, `toVersion`.
- Optional: a `RepositoryEvidence` bundle (ruff findings, failing tests, coverage)
  collected by the Diagnoser node during a previous iteration of the same upgrade
  (used when re-entering the agent loop with a `FailureEvidence`).

## Outputs

- A typed `UpgradeContext` (`schemas/upgrade_context.py::UpgradeContext`) — the
  agent's entire input. It is **the only** object the agent's Planner node sees.
- The Pydantic model is the source of truth for field names; the agent's prompt
  references fields by name (`context.dependency_evidence[*].sourceUrl`).

## Behavior (frozen)

1. **Validate the scenario.** `package` must be in the frozen matrix; `fromVersion`
   and `toVersion` must parse with `packaging.version.Version`. `toVersion` must
   be `>= fromVersion` (no downgrades).

2. **Filter the dataset** by package. Keep only logs whose
   `package == scenario.package` and whose `version` is in `(fromVersion, toVersion]`
   (half-open; baseline notes excluded, target version included).

3. **Type-map** dataset `LogEntry` items into the `UpgradeContext.dependency_evidence`
   list. The mapping is structural (Pydantic `model_validate`); no fields are
   dropped or invented. `sourceUrl = ""` is preserved as the explicit "no URL"
   marker.

4. **Prioritize** by type: `breaking_change > security issue > deprecation > guide >
   other`. `fix` / `feature` are kept as their original `LogType` (the dataset
   preserves them); they are mapped to `other` only at *scoring* time in
   `risk_rules.py`, not at retrieval time.

5. **Truncate** to a token budget (default 8000 tokens, configurable). Drop
   lowest-priority items first. Never fabricate replacements for dropped items;
   the count is reported in the trace as `dropped_count`.

6. **Assemble the typed `UpgradeContext`** by merging:
   - `dependency_evidence` from steps 2–4
   - `risk: RiskSummary` from `risk_rules.py` (deterministic)
   - `application_evidence`, `static_evidence`, `runtime_evidence`,
     `historical_evidence` from the input `RepositoryEvidence` (when present)
   - `relevant_files` and `relevant_tests` from the input bundle
   - `constraints` from `Settings` and the frozen matrix

7. **Validate** the assembled object with Pydantic. Any validation error is a bug
   in the builder, not a soft failure — raise it.

## Retrieval interface (frozen)

```python
from woops.src.evidence_retrieval import build_upgrade_context
from woops.src.schemas.upgrade_context import UpgradeContext

ctx: UpgradeContext = build_upgrade_context(
    dataset=DependencyDataset.model_validate_json(...),
    scenario=UpgradeSpec(package="pydantic", from_version="1.10.26", to_version="2.13.4"),
    repo_evidence=RepositoryEvidence(...),    # optional
    token_budget=8000,
    dropped_count=0,
)
```

The function is pure: same input → same `UpgradeContext`. No network, no LLM, no
filesystem writes.

## Boundaries (frozen)

- **Fully deterministic retrieval** — this is explicitly NOT production RAG.
- **No embeddings, no vector DB in the PoC.** A future swap to semantic retrieval
  must preserve provenance fields and the interval filter as a pre-filter.
- **The dataset is read-only**; retrieval never mutates it.
- **No LLM call.** Retrieval returns a typed `UpgradeContext`; reasoning about
  the context is the agent's job, not the retriever's.
- **No business logic in `schemas/upgrade_context.py`** — `UpgradeContext` is a
  Pydantic model; `evidence_retrieval.py` is the (deterministic) builder.

## Acceptance criteria

1. Retrieval for pydantic 1.10.26→2.13.4 returns exactly the dataset logs within
   that interval — verified against direct JSON filtering in a test.
2. No log outside `(from, to]` ever appears in `dependency_evidence`.
3. The assembled `UpgradeContext` passes Pydantic validation on a fixture.
4. The `UpgradeContext` stays under the configured token budget; overflow drops
   lowest priority first, and `dropped_count` is reported.
5. Every emitted `LogEntry` retains `sourceUrl` (or the explicit empty-string
   marker).
6. Calling `build_upgrade_context` twice with the same input produces
   byte-identical `UpgradeContext` instances (excluding the `id` field if any).
7. `build_upgrade_context` never calls the LLM, opens a socket, or writes to
   disk — verified by a test that monkey-patches `urllib.request`, `httpx`, and
   `open` and asserts no call was made.

## Out of scope

- Semantic search.
- Cross-package evidence merging.
- User-facing search UI.
- Vector DB.
- LLM-assisted re-ranking (the dataset is small enough; re-ranking would just
  hide the prioritization rule).

## See also

- `data-contracts.md` §3 — `UpgradeContext` and sub-model schemas.
- `risk_rules.py` — the deterministic `RiskSummary` embedded in the context.
- `multi-agent-graph.md` — how the Planner node consumes `UpgradeContext`.
- `context-collection.md` — the `RepositoryEvidence` bundle.
- `code-standards.md` — separation of validation from logic.
