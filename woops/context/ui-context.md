# UI Context

Streamlit prototype (`woops/notebooks/02_streamlit_app.py`) — the live-pitch wrapper.
Simple, not over-engineered. The graded artifact remains the package + notebook; this
UI exists so judges can walk the flow.

> **Post-pivot UI notes.** The UI now also visualizes the **LangGraph agent run** as a
> live trace, since the agent is the source of truth for execution. The UI imports
> **only** from `src/risk_rules.py` and the Pydantic schemas — it never re-derives
> scores, never re-implements validation, and never re-implements tool IO.

## Design principles

- Thin layer over `src/risk_rules.py`, the Pydantic schemas, and the LangGraph trace —
  zero duplicated logic.
- Every screen shows **WHY** (reasons), not just numbers.
- One linear demo path; no settings pages, no theming work, no custom components.
- Missing data displays as `unknown`, never blank-but-implied-clear.
- **Tailwind CSS via the Play CDN** — no `npm`, no `node_modules`, no local build.

## Tailwind setup (frozen, in `02_streamlit_app.py`)

```python
import streamlit as st

st.set_page_config(page_title="WoOps", page_icon="🔧", layout="wide")

# Load Tailwind Play CDN exactly once. No build step.
st.markdown(
    '<script src="https://cdn.tailwindcss.com"></script>',
    unsafe_allow_html=True,
)
```

After this, Tailwind utility classes work inside any `st.markdown(..., unsafe_allow_html=True)`
block. Use semantic color tokens (`bg-slate-900`, `text-emerald-400`, `border-rose-500/40`)
to stay on-theme for the demo pitch.

## Screens (in flow order)

### 1. Login
```
WoOps — Dependency Upgrade Intelligence
[ Continue with GitHub ]   [ Demo mode ]
```
GitHub OAuth (Phase 8). "Demo mode" runs against a fixture repo with no network
calls — the demo must never depend on network availability during judging.

### 2. Repository selection
List user repositories (fetched via GitHub API). User selects one. The OAuth token
is held in `st.session_state` only — never logged, never persisted, never sent to
the LLM.

### 3. Dependency detection
Parse manifests (`requirements.txt`, `pyproject.toml`, `Pipfile`). Match against
`SUPPORTED_PACKAGES = [pydantic, django, flask, numpy, pandas, sqlalchemy]`.
Show: "N supported dependencies detected" + detected current versions. Results come
from a Pydantic-typed detector — no dict parsing in the UI.

### 4. Upgrade scenario
Map repository → frozen matrix scenario (repo-1 Major / repo-2 Minor / repo-3 Patch).
Show current → target per package.

### 5. Risk dashboard (core screen)
Per package:
```
Pydantic   1.10.26 → 2.13.4
Risk Score: 82   HIGH RISK (Group A)

Breaking Changes: 5 · Deprecations: 3 · security_issues: 0 · Migration Guides: 2

WHY:
- Major version jump (+30)
- 5 breaking changes (+40 capped)
- ...

[ View Evidence ]   [ Start Upgrade ]
```
Also show the two-number distinction: **Upgrade Risk** (always) and
**Application Impact** (`UNKNOWN` until sandbox analysis runs).

Evidence viewer: expandable list of logs for the selected interval with type badge,
version, source, and clickable `sourceUrl`.

### 6. Start upgrade → agent run
Trigger the LangGraph graph (`woops/src/agent/graph.py`). The UI subscribes to the
graph's `astream_events` and renders a **live trace**:

```
✓ Planner        — decomposed 3 subtasks from UpgradeContext
✓ Brancher       — chose branch: fix/pydantic-2-upgrade
  └─ mcp__github__create_branch  →  ok (branch ref: refs/heads/fix/pydantic-2-upgrade)
✓ Sandboxer      — created worktree /tmp/woops/repo-1.wt
  └─ uv add pydantic==2.13.4    →  ok (resolved 2.13.4)
  └─ uv sync                    →  ok
✓ Diagnoser      — ruff: 0 new · pytest: 4 failed · coverage: 62%
✓ Fixer          — applied 2 patches
  └─ src/api/schemas.py: pydantic v1 Config → model_config (model before/after diff)
  └─ tests/conftest.py:   validator → field_validator
✓ Re-checker     — ruff: 0 new · pytest: 0 failed · coverage: 65%
✓ Verifier       — VerificationResult(status=pass, diff_scope_ok=true)
✓ PR Author      — opening PR
  └─ mcp__github__create_pull_request →  ok
                   https://github.com/<org>/<repo>/pull/42
```

Every line is a real tool call recorded in `GitHubMCPCallRecord`; nothing is
fabricated for the UI.

### 7. PR summary
Read-only PR card:
- Branch name (`{type}/{branch-name}`, validated)
- Risk score + group + WHY (re-rendered from `PRPayload.risk_score` /
  `PRPayload.recommendation`)
- Sandbox / verification block
- Collapsible raw body (`PRPayload.body_markdown`)
- [Open PR on GitHub] button (deep link, does not auto-merge)

If `VerificationResult.status == "fail"`, show a **NEEDS WORK** report instead of a
PR: a list of new test failures with traceback excerpts, a list of new ruff findings,
and a list of scope violations. No PR is offered in this state.

### 8. Settings (collapsed, optional)
A small disclosure panel showing the loaded `Settings` (with secrets redacted):
`GITHUB_TOKEN=***`, `OPENAI_API_KEY=***`, `WOOPS_RETRY_BUDGET=3`, etc. Lets the user
verify their `.env` was loaded correctly.

## Agent run view (Phase 13, frozen)

The agent run view is the demo's centerpiece. It must:

- Stream events as they happen (`astream_events(version="v2")`).
- Collapse tool-call arguments and responses by default; expand on click.
- Redact secrets automatically before display (uses the same redaction layer as the
  trace logger).
- Show the **branch name** the Brancher chose, with the `type/` prefix highlighted
  (e.g., `fix/` in `text-rose-400`).
- Show the **VerificationResult** status pill (`pass` in emerald, `fail` in rose).
- Persist the run trace to `outputs/agent_runs/<upgrade_id>.json` so the demo can be
  re-shown from a file if the live run is too long.

## Explicitly out of UI scope

Auth beyond GitHub OAuth, multi-user accounts, dashboards of historical runs,
editable scoring weights in the UI, vector-search evidence box, dark-mode polish
beyond Tailwind tokens, custom theming, npm-based styling, build pipelines, settings
pages beyond the disclosure panel, PR auto-merge, multi-tenant dashboards.
