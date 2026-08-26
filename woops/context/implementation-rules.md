# Implementation Rules

Hackathon evaluation mapping, phase plan, and team split for the WoOps PoC.

## Evaluation criteria → WoOps answer

| Criterion (hackathon) | How WoOps addresses it |
|---|---|
| Innovation & creativity | Context-first agentic upgrades: deterministic evidence + constrained agent, not "LLM guesses" |
| Practical impact & relevance | Direct DORA relevance: dependency updates are a change-failure-rate / lead-time pain point; PR evidence shortens review time |
| Technical implementation | Working pipeline: dataset → scoring → grouping → sandbox → agent → verification → PR |
| Usability & UX | Simple Streamlit flow with explainable WHY at every step |
| Presentation & demonstration | One live demo path: repo select → risk dashboard → start upgrade → verified PR |

Track: **Accelerate Development with AI & DevOps** (development-side of the pipeline).

## Phase plan (do not skip; do not reorder without a tracker decision)

| # | Phase | Deliverable | Status |
|---|---|---|---|
| 1 | Dataset analysis | `data/woops_dependency_logs.json` (18 scenarios, 588 logs) | ✅ done |
| 2 | Deterministic risk scoring | `src/risk_rules.py` + `notebooks/01_risk_scoring.ipynb` | ✅ done (v1 frozen) |
| 3 | Risk grouping | Groups A/B/C + reasons in `outputs/risk_scores.csv` | ✅ done |
| 4 | Streamlit prototype | `02_streamlit_app.py` — simple UI over phases 1–3 | ⬜ next |
| 5 | GitHub OAuth | Login + repo listing | ⬜ |
| 6 | Repository dependency detection | Manifest parsing → supported-package match | ⬜ |
| 7 | Risk dashboard | Score, group, WHY, evidence viewer | ⬜ |
| 8 | Sandbox | Isolated env: clone/worktree/venv + install targets | ⬜ |
| 9 | Context collection | Ruff diff, pytest, coverage, runtime errors, git history | ⬜ |
| 10 | Static-context RAG | Deterministic log retrieval → compact prompt context | ⬜ |
| 11 | Single upgrade agent | Inspect→Plan→Modify loop with fixed tools | ⬜ |
| 12 | Verification loop | Deterministic pass/fail; fail → agent retry | ⬜ |
| 13 | PR creation | Branch + commits + evidence-rich PR body | ⬜ |
| 14 | Multi-agent architecture | Future only — not in PoC | ⛔ deferred |

## Rules per phase

- Each phase produces something runnable/demoable before the next begins.
- Phases 4–7 build on the frozen scoring output (`outputs/risk_scores.csv` / `risk_rules.py`).
- Phases 8–9 must never touch the user's real repository working tree.
- Phase 11 agent gets ONLY the Upgrade Context package + fixed tool set
  (read/search/patch/run_tests/inspect_error/git_diff). No arbitrary shell, no secrets.
- Phase 12 verification is deterministic code only.

## Team split (fill in as assigned)

| Area | Modules | Owner |
|---|---|---|
| Data & scoring | dataset, `risk_rules.py`, notebooks | _TBD_ |
| Ingestion & UI | GitHub client, dependency detection, Streamlit | _TBD_ |
| Execution | sandbox, analysis runners, verification | _TBD_ |
| Intelligence | evidence retrieval, context builder, upgrade agent | _TBD_ |

Every owner must be able to explain their module live (Phase 2 ownership check).

## Demo requirements

- The demo runs end-to-end on one repository from the frozen matrix.
- Judges see: risk score + WHY → sandbox run → agent fix → tests pass → PR with evidence.
- Never present the deterministic score as ML; present it as an explainable, tunable ruleset
  (sensitivity analysis ρ ≥ 0.946 under ±50% weight perturbation is the supporting evidence).

## Known accepted limitations (v1, documented)

- Scores saturate at 100 for heavy-evidence scenarios (7/18).
- `other` dominates low-signal scenarios (fixes/features carry weight 1).
- Group B is thin (2 scenarios) because evidence mass clusters at extremes.