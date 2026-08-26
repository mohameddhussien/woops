# UI Context

Streamlit prototype (`02_streamlit_app.py`) — the live-pitch wrapper. Simple, not over-engineered.
The graded artifact remains the package + notebook; this UI exists so judges can walk the flow.

## Design principles

- Thin layer over `src/risk_rules.py` and dataset outputs — zero duplicated logic.
- Every screen shows **WHY** (reasons), not just numbers.
- One linear demo path; no settings pages, no theming work, no custom components.
- Missing data displays as `unknown`, never blank-but-implied-clear.

## Screens (in flow order)

### 1. Login
```
WoOps — Dependency Upgrade Intelligence
[ Continue with GitHub ]
```
GitHub OAuth (Phase 5). Before OAuth exists, a "demo mode" button skips straight to repo selection.

### 2. Repository selection
List user repositories (fetched via GitHub API). User selects one.

### 3. Dependency detection
Parse manifests (`requirements.txt`, `pyproject.toml`, `Pipfile`). Match against
`SUPPORTED_PACKAGES = [pydantic, django, flask, numpy, pandas, sqlalchemy]`.
Show: "N supported dependencies detected" + detected current versions.

### 4. Upgrade scenario
Map repository → frozen matrix scenario (repo-1 Major / repo-2 Minor / repo-3 Patch).
Show current → target per package.

### 5. Risk dashboard (core screen)
Per package:
```
Pydantic   1.10.26 → 2.13.4
Risk Score: 82   HIGH RISK (Group A)

Breaking Changes: 5 · Deprecations: 3 · Security Issues: 0 · Migration Guides: 2

WHY:
- Major version jump (+30)
- 5 breaking changes (+40 capped)
- ...

[ View Evidence ]   [ Start Upgrade ]
```
Also show the two-number distinction: **Upgrade Risk** (always) and
**Application Impact** (`UNKNOWN` until sandbox analysis runs).

Evidence viewer: expandable list of logs for the selected interval with type badge,
version, source, and clickable sourceUrl.

### 6. Start upgrade → sandbox progress
Status log of sandbox steps: clone/worktree → venv → install targets → baseline ruff/pytest →
upgraded ruff/pytest. Show raw counts: new Ruff findings, tests before/after.

### 7. Agent run view
Compact trace: Inspect → Plan → Modify → checks → repeat. Show patches applied as diffs.
Never show secrets or full-file dumps — relevant excerpts only.

### 8. Verification & PR summary
Deterministic verdict (pass/fail from test runner), diff scope check, and PR preview:
group, changes, analysis, sandbox results, AI fixes, recommendation
(`READY FOR REVIEW` | `NEEDS WORK`) + [Create Pull Request].

## Explicitly out of UI scope

Auth beyond GitHub OAuth, multi-user accounts, dashboards of historical runs, editable scoring
weights in the UI, vector-search evidence box, dark-mode polish.