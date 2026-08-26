# WoOps — Dependency Upgrade Intelligence

Before an AI agent modifies a repository during a dependency upgrade, WoOps collects
dependency-side and repository-side evidence, computes an **explainable deterministic
risk score**, groups upgrades by priority, and (in later phases) hands a verified
context to an upgrade agent.

## Status — Phase 1–3 complete: Risk Scoring v1 (frozen)

- `src/risk_rules.py` — **single source of truth** for weights, caps, thresholds,
  type mapping, version classification, and explainable scoring. The notebook and the
  future Streamlit app both import from here; never duplicate scoring logic.
- `notebooks/01_risk_scoring.ipynb` — validation notebook: data checks, scoring of all
  18 scenarios, distributions, repo comparison, sensitivity analysis.
- `outputs/risk_scores.csv` — 18 scored scenarios with per-component breakdown + reasons.
- `outputs/risk_distribution.png` — distribution / per-repo / ranked charts.

Ruleset: `risk-scoring-v1.0` (deterministic POC weights — explainable prioritization,
NOT statistically validated). Sensitivity analysis in the notebook documents behavior:
rankings are stable under ±50% weight perturbations (ρ ≥ 0.946 vs baseline).

## Setup

```bash
cd woops
python -m venv .venv
.venv/Scripts/pip install pandas matplotlib nbformat nbclient ipykernel packaging   # Windows
# Linux/macOS: .venv/bin/pip install ...
```

Run the notebook:

```bash
.venv/Scripts/python -c "import nbformat; from nbclient import NotebookClient; \
nb = nbformat.read('notebooks/01_risk_scoring.ipynb', as_version=4); \
NotebookClient(nb, timeout=120, resources={'metadata': {'path': 'notebooks'}}).execute(); \
nbformat.write(nb, 'notebooks/01_risk_scoring.ipynb')"
```

## Scoring model (Risk Scoring v1)

| Component | Rule |
|---|---|
| Major jump | +30 |
| Minor jump | +15 |
| Patch jump | +5 |
| Breaking change | +10 each, capped at 40 |
| security_issue | +8 each, capped at 24 |
| Deprecation | +6 each, capped at 18 |
| Migration guide | +3 each, capped at 9 |
| Other change | +1 each, capped at 10 |
| Final score | sum clamped to 0–100 |

Groups: **A** ≥ 60 (High), **B** 30–59 (Medium), **C** < 30 (Low).

Dataset types `fix` and `feature` are conservatively mapped to `other`
(`LOG_TYPE_MAP` in `risk_rules.py`). Version intervals are treated as `(from, to]`.

## Current results (18 scenarios)

Mean score 58.22 · A: 9 · B: 2 · C: 7
repo-1 (major) mean 96.7 · repo-2 (minor) mean 56.2 · repo-3 (patch) mean 21.8

Known limitations (documented, accepted for v1): scores saturate at 100 for heavy-evidence
scenarios (7/18); `other` dominates low-signal scenarios (fixes/features carry weight 1);
group B is thin (2 scenarios) because evidence mass clusters at extremes.

## Roadmap

Phases 4+ : Streamlit prototype → GitHub OAuth → dependency detection → risk dashboard →
sandbox → context collection → static-context RAG → single upgrade agent → verification
loop → PR creation → (future) multi-agent.

## Data

`data/woops_dependency_logs.json` — 3 repositories × 6 packages = 18 frozen upgrade
scenarios over pydantic, django, flask, numpy, pandas, sqlalchemy; 588 evidence logs with
type, description, source, sourceUrl. Do not alter the frozen matrix.
