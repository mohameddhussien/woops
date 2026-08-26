# WoOps — Agent Build Context

WoOps is a **hackathon proof of concept** (Cairo 2026 DevOps Hackathon, Track 2 —
*Accelerate Development with AI & DevOps*).
The graded artifact is a **Python package + notebooks + one live demo**, not a web product.

## Deliverable shape

- Core PoC: clean, owned Python modules in `woops/src/` driven end-to-end by numbered notebooks in `woops/notebooks/`.
- Frozen evidence dataset in `woops/data/` and regenerable artifacts in `woops/outputs/`.
- Thin Streamlit wrapper (`02_streamlit_app.py`) only for the live pitch.
- No web app, no database, no queue, no auth beyond GitHub OAuth for the demo.

## Read before implementing or making any architectural decision

1. `woops/context/project-overview.md` — product definition, users, scope, frozen matrix
2. `woops/context/architecture-context.md` — pipeline stages, module structure, boundaries, invariants
3. `woops/context/data-contracts.md` — canonical data shapes
4. `woops/context/code-standards.md` — Python + notebook conventions
5. `woops/context/ai-workflow-rules.md` — build workflow, scoping, ownership, source rules
6. `woops/context/implementation-rules.md` — hackathon eval mapping, phase plan, team split
7. `woops/context/progress-tracker.md` — current phase, decisions, open items
8. `woops/context/competition-constraints.md` — non-negotiables (evaluation criteria, dates)
9. `woops/context/ui-context.md` — Streamlit screens for the live demo
10. `woops/context/feature-spec/**` — feature specs for each feature, in alphabetical order

Update `context/progress-tracker.md` after each meaningful change. If a change alters architecture,
scope, or standards, update the relevant context file first.

## Non-negotiables (these drive the score)

- The experimental matrix is **frozen**: 3 repositories × 6 packages = 18 scenarios over
  pydantic, django, flask, numpy, pandas, sqlalchemy. Never change packages or versions.
- Every piece of dependency evidence carries provenance (`source`, `sourceUrl`, `type`, `version`);
  unverifiable information is omitted, never invented.
- The risk score is deterministic, explainable, and lives only in `src/risk_rules.py`;
  the LLM never decides scores, groups, feasibility, or verification.
- Verification pass/fail comes from real test runs (pytest exit codes), never from the agent.
- The sandbox is deterministic infrastructure; the original repository is never modified during analysis.
- Do not call the deterministic scoring formula "ML" — present it as an explainable ruleset.
- Static analysis = Ruff (baseline vs upgraded diff); no custom AST/LibCST layer without a demonstrated gap.
- Missing authoritative data returns `unknown`, never a guess.
- Every team member can explain their own module live (ownership check).