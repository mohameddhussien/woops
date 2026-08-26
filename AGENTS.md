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

**Architecture pivot (2026-08-26).** The original v0 architecture (deterministic
sandbox + small fix-loop agent) has been **reversed**. The **AI agent is the source
of truth for execution**: it creates the branch, provisions the sandbox, runs ruff /
pytest / coverage, applies patches, and authors the PR — all via real tools
(GitHub MCP server, `uv`, `git`). The deterministic layer shrinks to validation,
retrieval, scoring, and verification parsing. The agent is a **LangGraph spectral
graph** (see `feature-spec/multi-agent-graph.md`).

Read these files in order:

1. `woops/context/project-overview.md` — product definition, users, scope, frozen matrix, branch naming
2. `woops/context/architecture-context.md` — pipeline stages, module structure, boundaries, invariants (post-pivot)
3. `woops/context/data-contracts.md` — canonical data shapes (Pydantic models in `src/schemas/`)
4. `woops/context/code-standards.md` — Python + LangGraph + Pydantic + uv + Tailwind conventions
5. `woops/context/ai-workflow-rules.md` — build workflow, scoping, ownership, source rules
6. `woops/context/implementation-rules.md` — hackathon eval mapping, phase plan (post-pivot), team split
7. `woops/context/progress-tracker.md` — current phase, decisions, open items
8. `woops/context/competition-constraints.md` — non-negotiables (evaluation criteria, dates)
9. `woops/context/ui-context.md` — Streamlit screens (Tailwind via CDN) + live agent trace
10. `woops/context/packages-and-setup.md` — `uv` install plan, env-var inventory, dependencies
11. `woops/context/feature-spec/**` — feature specs for each feature, in alphabetical order
    (including `multi-agent-graph.md` and `config-and-secrets.md` added in the pivot)

Update `woops/context/progress-tracker.md` after each meaningful change. If a change
alters architecture, scope, or standards, update the relevant context file first.

## Non-negotiables (these drive the score)

- The experimental matrix is **frozen**: 3 repositories × 6 packages = 18 scenarios
  over pydantic, django, flask, numpy, pandas, sqlalchemy. Never change packages or
  versions.
- Every piece of dependency evidence carries provenance (`source`, `sourceUrl`,
  `type`, `version`); unverifiable information is omitted, never invented.
- The risk score is deterministic, explainable, and lives only in
  `src/risk_rules.py`; the LLM never decides scores, groups, feasibility, or
  verification.
- Verification pass/fail comes from real test runs (pytest exit codes), never from
  the agent.
- The original repository default branch is never modified during analysis; all
  agent edits happen on a new `{type}/{branch-name}` branch in a worktree.
- The **AI agent is the source of truth for execution** (sandbox, code editing,
  branch creation, PR creation, retry policy). Deterministic code is the IO boundary.
- The agent uses **real, off-the-shelf tools** (GitHub MCP server, Ruff, pytest,
  `uv`, `git`) — no hand-rolled GitHub REST client, no custom AST/LibCST layer
  without a demonstrated gap.
- Pydantic models in `src/schemas/` own **validation only** — no business logic in
  schemas. Tool wrappers in `src/tools/` own **IO only** — no business logic in
  tools. Business logic lives in `risk_rules.py`, `context_builder.py`,
  `verification.py`, and the LangGraph `nodes/`.
- All configuration and secrets flow through `pydantic_settings.BaseSettings`
  loaded from `.env` (see `feature-spec/config-and-secrets.md`). All secret fields
  default to empty string. `.env` is gitignored; `.env.example` is committed.
- Branch naming: every branch the agent creates follows `{type}/{branch-name}` —
  enforced by the `BranchName` Pydantic type before any GitHub MCP call.
- Missing authoritative data returns `unknown`, never a guess.
- Every team member can explain their own module live (ownership check).

## Stack (post-pivot, frozen)

- **Python** `>=3.12,<3.14`
- **`uv`** for env + install (no pip / poetry / pipenv)
- **Pydantic v2** + **`pydantic-settings`** for validation and `.env`
- **LangGraph** for the agent spectral graph
- **LangChain** (`init_chat_model`, prompt templates, message types)
- **`langchain-mcp-adapters`** for binding the GitHub MCP server's tools to the graph
- **Official GitHub MCP server** (preferred) or **`langchain_community.tools.github.GitHubAPIWrapper`** (fallback)
- **Ruff** for lint + format
- **pytest** + **coverage** for tests (focused on business logic and IO contracts)
- **Streamlit** for the UI, with **Tailwind CSS via the Play CDN** (no npm, no build)
- See `woops/context/packages-and-setup.md` for the full inventory.
