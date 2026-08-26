# Feature Spec — Risk Dashboard (import-only, Tailwind-styled)

Phases 4 & 10. The core UI screen: scores, groups, WHY, and evidence viewing.
Strictly presentation — **imports** from `risk_rules.py` and the Pydantic schemas,
never re-derives anything.

> **Post-pivot.** The dashboard is now a thin presentation layer over
> `risk_rules.py` (frozen v1) and the typed Pydantic models. **Zero arithmetic in
> the UI**; every number on the screen comes from a `ScoreResult` field. The
> styling uses **Tailwind utility classes** loaded via the Play CDN (see
> `ui-context.md` and `code-standards.md`).

## Purpose

Present each upgrade scenario's deterministic risk score, group, per-component
breakdown, human-readable reasons, and the underlying evidence — so the user can
decide which upgrades to start. The dashboard is the entry point to the agent run
(clicking "Start Upgrade" launches the LangGraph spectral graph; the trace is
then visualized in the agent run view).

## User story

As a developer, I see at a glance which of my dependency upgrades are high risk
and exactly why, and I can inspect the raw evidence behind every number — and
when I click "Start Upgrade" I see the agent's actions live.

## Inputs

- Scored scenarios from `src/risk_rules.py` (imported, never re-computed).
- Evidence logs filtered from `data/woops_dependency_logs.json` for the selected
  interval (via `evidence_retrieval.py`).
- Application Impact status (`UNKNOWN` until sandbox analysis provides data).
- A `RepositoryDependencies` model from `dependency_detection.py` (when available).

## Outputs (per scenario card)

- Package, `fromVersion` → `toVersion`, strategy badge (Major / Minor / Patch).
- Risk Score + Group (A ≥60 High / B 30–59 Medium / C <30 Low).
- Evidence counts: breaking changes, deprecations, security_issues, migration
  guides.
- WHY list — one line per contributing component with its points.
- Application Impact status.
- Actions: `[ View Evidence ]` `[ Start Upgrade ]`.

## Behavior (frozen)

1. **Render all matched scenarios** sorted by score descending. The sort happens
   in Python (`sorted(results, key=lambda r: -r.total_score)`); the UI receives
   the already-sorted list.
2. **Every displayed number traces to `risk_rules.py` output** — zero UI-side
   arithmetic. The card uses `r.total_score`, `r.group`, `r.reasons`, etc.,
   field names that match the frozen dataclass.
3. **Evidence viewer** filters logs to `(fromVersion, toVersion]` via
   `evidence_retrieval.py::filter_evidence()`. Each log shows type badge, version,
   source, clickable `sourceUrl` (or "no URL available" if `sourceUrl == ""`).
4. **Missing evidence category** renders as `0` only when the interval genuinely
   contains none; unavailable data renders as `unknown`.
5. **Start Upgrade button** launches the LangGraph spectral graph and navigates
   the UI to the agent run view. The graph receives the typed `UpgradeContext`
   derived from the selected scenario + repository evidence.
6. **Tailwind classes** are inlined in `st.markdown(..., unsafe_allow_html=True)`
   blocks (see `ui-context.md` for the CDN setup). Color tokens:
   - Group A: `text-rose-400`, `border-rose-500/40`
   - Group B: `text-amber-400`, `border-amber-500/40`
   - Group C: `text-emerald-400`, `border-emerald-500/40`
   - Score 100 (saturated): a small `bg-rose-500/20` pill.

## Example card (Tailwind, frozen markup pattern)

```html
<div class="rounded-xl border border-slate-800 bg-slate-900/60 p-5 shadow-lg">
  <div class="flex items-center justify-between">
    <div>
      <h3 class="text-lg font-semibold text-slate-100">pydantic</h3>
      <p class="text-sm text-slate-400">1.10.26 → 2.13.4 · <span class="text-rose-400">Major</span></p>
    </div>
    <div class="text-right">
      <p class="text-3xl font-bold text-rose-400">82</p>
      <p class="text-xs uppercase tracking-wider text-rose-400/80">Group A · High</p>
    </div>
  </div>
  <ul class="mt-4 space-y-1 text-sm text-slate-300">
    <li>Major version upgrade <span class="text-slate-500">(+30)</span></li>
    <li>5 breaking change(s) <span class="text-slate-500">(+40 capped)</span></li>
    <li>2 migration guide(s) <span class="text-slate-500">(+6)</span></li>
    <li>3 deprecation(s) <span class="text-slate-500">(+18)</span></li>
  </ul>
  <div class="mt-4 flex gap-2">
    <button class="rounded-md border border-slate-700 px-3 py-1.5 text-sm text-slate-200 hover:bg-slate-800">View Evidence</button>
    <button class="rounded-md bg-rose-500/90 px-3 py-1.5 text-sm font-medium text-white hover:bg-rose-500">Start Upgrade</button>
  </div>
</div>
```

## Boundaries (frozen)

- **Presentation only.** No scoring logic, no LLM calls in this feature, no
  Python arithmetic on numbers that come from `risk_rules.py`.
- **No new dependencies** beyond `streamlit` and the Tailwind CDN `<script>` tag.
- **No business logic in `ui-context.md` or in `02_streamlit_app.py`** — only
  display code.

## Acceptance criteria

1. All 18 frozen scenarios render with values identical to
   `outputs/risk_scores.csv`.
2. Each WHY line maps 1:1 to a component score in the CSV breakdown.
3. Every evidence item shows a working `sourceUrl` or an explicit "no URL
   available".
4. The Tailwind utility classes render correctly in Streamlit (verified by
   visual inspection during the Phase 7 walkthrough).
5. Clicking "Start Upgrade" navigates to the agent run view and the LangGraph
   `astream_events` feed populates the live trace.
6. Re-running the dashboard against `outputs/risk_scores.csv` produces
   byte-identical cards (no timestamps in the rendered HTML).

## Out of scope

- Editing weights in the UI.
- Historical trend charts.
- Comparison views across repositories.
- Vector-search evidence box.
- LLM-powered "explain this score" hover (the `reasons` list already explains).
- Tailwind config files (Play CDN only; no `tailwind.config.js`).

## See also

- `ui-context.md` — full UI flow, Tailwind setup, screen order.
- `data-contracts.md` §2 — `ScoreResult` and `RiskScoreRow` schemas.
- `risk_rules.py` — the single source of truth for scores.
- `code-standards.md` — Tailwind via CDN, "prefer ready-made", Pydantic
  separation.
