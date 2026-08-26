# Code Standards

Scope: notebook-first Python PoC for WoOps (Dependency Upgrade Intelligence).

## General

- Keep modules small and responsibility-focused.
- Prefer explicit domain names over generic utility names
  (`risk_rules`, `evidence_retrieval`, `sandbox` — not `utils`, `helpers`).
- Fix root causes instead of layering workarounds.
- Separate calculation logic from I/O and presentation.
- Do not mix evidence retrieval, risk scoring, LLM prompting, and sandbox execution in one module.
- Public functions and classes have docstrings.
- Every assumption and externally sourced value has a named version/classification.

## Determinism & provenance

- Scoring logic lives **only** in `src/risk_rules.py`. Notebooks, the Streamlit app, and tests
  import from it — never copy-paste weights or thresholds.
- Every constant that encodes a decision (weight, cap, threshold) is a named module-level constant,
  not an inline magic number.
- Every dependency-evidence item keeps `{description, source, sourceUrl, type, version}`.
  Never fabricate URLs, versions, or changelog entries; omit unverifiable information instead.
- Missing data is represented explicitly (`unknown`, empty list) — never silently defaulted.

## Notebooks

- One notebook per phase/stage (`01_risk_scoring.ipynb`, ...), numbered.
- Notebooks orchestrate and visualize; they do not contain business logic that modules need.
- Any notebook cell whose output matters must be re-runnable top-to-bottom without manual state.
- Heavy logic goes into `woops/src/`; notebooks call it and display results.

## Data handling

- The frozen dataset (`data/woops_dependency_logs.json`) is read-only. Never mutate, re-sort into
  loss, or "fix" versions in place.
- All version-interval filtering uses half-open `(from, to]` semantics consistently.
- Outputs written to `outputs/` are regenerable artifacts; never hand-edit them.

## Tooling

- Python 3.11+ standard library first; pandas/matplotlib for analysis; Pydantic for contracts when
  module boundaries solidify.
- Ruff for lint/format of `woops/src/`.
- No new dependencies without a stated reason in the progress tracker.