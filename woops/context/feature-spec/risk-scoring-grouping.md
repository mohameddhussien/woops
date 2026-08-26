# Feature Spec — Risk Scoring & Grouping

Phases 2–3. ✅ Implemented and frozen as `risk-scoring-v1.0`. **Unchanged by the
2026-08-26 architecture pivot** — the scoring formula is still the single source
of truth in `src/risk_rules.py`; the agent (LangGraph) and the UI (Streamlit +
Tailwind) both import from it without modification. This spec is cross-referenced
from the new specs (`multi-agent-graph.md`, `static-context-rag.md`,
`pr-creation.md`, `risk-dashboard.md`) but its content is frozen.

## Purpose

Assign every upgrade scenario an explainable, deterministic 0–100 risk score from dependency-side
evidence counts, group scenarios into priority groups A/B/C, and emit human-readable reasons.

## User story

As a developer, I want a transparent ranking of my pending upgrades with a clear justification
for each score, so I can prioritize work without trusting a black box.

## Inputs

- `data/woops_dependency_logs.json` — evidence logs filtered to `(fromVersion, toVersion]`.
- Dataset types `fix`/`feature` map conservatively to `other` (`LOG_TYPE_MAP`).

## Outputs

- `RiskScore` per scenario (see data-contracts.md §2): component breakdown, clamped total,
  group, reasons list, ruleset stamp.
- Artifacts: `outputs/risk_scores.csv`, `outputs/risk_distribution.png`,
  validation in `notebooks/01_risk_scoring.ipynb`.

## Behavior (frozen v1 formula)

| Component | Rule |
|---|---|
| Major jump | +30 · Minor +15 · Patch +5 |
| Breaking change | +10 each, cap 40 |
| security_issue | +8 each, cap 24 |
| Deprecation | +6 each, cap 18 |
| Migration guide | +3 each, cap 9 |
| Other change | +1 each, cap 10 |
| Total | sum clamped to 0–100 |

Groups: **A** ≥ 60 High · **B** 30–59 Medium · **C** < 30 Low.

Current results: mean 58.22 · A:9 B:2 C:7 · repo means 96.7 / 56.2 / 21.8.
Sensitivity: rankings stable under ±50% weight perturbation (ρ ≥ 0.946).

## Boundaries

- 100% deterministic. NOT ML — stated explicitly in all demos/docs.
- All logic lives only in `src/risk_rules.py`; consumers import it.
- Weights are POC heuristics, not statistically validated truth; tuning happens via documented
  sensitivity analysis, never ad-hoc edits.

## Acceptance criteria (met)

1. All 18 scenarios scored; output CSV matches notebook execution.
2. Every score decomposes exactly into its listed components.
3. Group thresholds applied consistently; reasons generated for every contributing component.

## Known accepted limitations

Score saturation at 100 for heavy-evidence scenarios (7/18); `other` dominates low-signal
scenarios; thin group B due to evidence clustering at extremes.

## Future tuning (v2 candidates)

Usage-weighted breaking changes (does the app actually call the affected API?), security CVSS
weighting, dependency-centrality factor — each requires new deterministic evidence inputs first.
