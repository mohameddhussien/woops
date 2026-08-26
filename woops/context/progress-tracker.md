# Progress Tracker

Current phase, decisions, and open items. Update after every meaningful change.

## Current status

**Phase: 4 — Streamlit prototype (next up)**
Phases 1–3 complete. Risk Scoring v1 frozen as `risk-scoring-v1.0`.

## Completed

- [x] Phase 1 — Dependency evidence dataset
  - `data/woops_dependency_logs.json`: 3 repos × 6 packages = 18 scenarios, 588 logs,
    full provenance (description/source/sourceUrl/type/version).
- [x] Phase 2 — Deterministic risk scoring
  - `src/risk_rules.py` = single source of truth (weights, caps, thresholds, LOG_TYPE_MAP,
    version classification, explainable scoring).
  - `notebooks/01_risk_scoring.ipynb`: data checks, scoring of all 18 scenarios, distributions,
    repo comparison, sensitivity analysis.
- [x] Phase 3 — Risk grouping
  - Groups A/B/C with per-component breakdown + reasons → `outputs/risk_scores.csv`,
    charts → `outputs/risk_distribution.png`.

## Current results (18 scenarios)

- Mean score **58.22** · A: 9 · B: 2 · C: 7
- repo-1 (major) mean 96.7 · repo-2 (minor) mean 56.2 · repo-3 (patch) mean 21.8
- Sensitivity: rankings stable under ±50% weight perturbation (ρ ≥ 0.946 vs baseline).

## Decisions log

| Date | Decision | Rationale |
|---|---|---|
| — | Freeze experimental matrix (3×6=18 scenarios) | Comparable evaluation across major/minor/patch |
| — | Deterministic scoring formula, no ML | Explainability + defensibility; tune via sensitivity analysis |
| — | Dataset types fix/feature map to `other` in scoring | Conservative; avoids inflating risk on routine changes |
| — | Version intervals are half-open `(from, to]` | Baseline version's own notes excluded |
| — | No custom AST/LibCST for MVP; Ruff is the static evidence source | Existing tools cover most needs; build custom only on demonstrated gap |
| — | Static-context RAG (JSON filtering), no vector DB | PoC scope; deterministic + free |
| — | Single agent first; multi-agent deferred | Complexity control |
| — | Streamlit only as thin demo wrapper | Graded artifact is package + notebook |

## Open items

- [ ] Assign module owners (team split table in implementation-rules.md).
- [ ] Phase 4: build `02_streamlit_app.py` over phases 1–3 (screens defined in ui-context.md).
- [ ] Decide LLM provider for agent phase (cost/quality/structured-output tradeoff).
- [ ] Ruff benchmark experiment (baseline vs upgraded findings on 3–5 real upgrades) before
      building any context-collection code — establishes how much custom analysis is needed.
- [ ] Sandbox strategy choice: Docker vs worktree+venv (decide at Phase 8 start).

## What to test next

After Phase 4: launch the Streamlit app, walk all screens against `outputs/risk_scores.csv`,
verify displayed scores/groups/reasons match the CSV exactly (no duplicated scoring logic).