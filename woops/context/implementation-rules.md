# Implementation Rules

Hackathon evaluation mapping, phase plan, and team split for the WoOps PoC.

> **Post-pivot phase plan.** Phases 8–13 (sandbox, context, agent, verify, PR) have been
> redesigned so that the **AI agent is the source of truth for execution** in every
> execution-related phase. The deterministic layer is reduced to validation, retrieval,
> and parsing. The old "single agent as small fix-it loop" framing is replaced by a
> **LangGraph spectral graph** (see `feature-spec/multi-agent-graph.md`).

## Evaluation criteria → WoOps answer

| Criterion (hackathon) | How WoOps addresses it |
|---|---|
| Innovation & creativity | Multi-agent LangGraph performing the upgrade end-to-end through real GitHub MCP tools, not "LLM guesses" — and a typed, hallucination-resistant IO boundary |
| Practical impact & relevance | Direct DORA relevance: dependency updates are a change-failure-rate / lead-time pain point; PR evidence shortens review time |
| Technical implementation | Working pipeline: dataset → scoring → grouping → typed Upgrade Context → LangGraph agent (sandbox + fix + verify + PR) on a `{type}/{branch-name}` branch |
| Usability & UX | Streamlit + Tailwind CDN flow with explainable WHY at every step and a live trace of the agent's actions |
| Presentation & demonstration | One live demo path: repo select → risk dashboard → start upgrade → agent runs → verified PR |

Track: **Accelerate Development with AI & DevOps** (development-side of the pipeline).

## Phase plan (do not skip; do not reorder without a tracker decision)

| # | Phase | Deliverable | Status |
|---|---|---|---|
| 1 | Dataset analysis | `data/woops_dependency_logs.json` (18 scenarios, 588 logs) | ✅ done |
| 2 | Deterministic risk scoring | `src/risk_rules.py` + `notebooks/01_risk_scoring.ipynb` | ✅ done (v1 frozen) |
| 3 | Risk grouping | Groups A/B/C + reasons in `outputs/risk_scores.csv` | ✅ done |
| 4 | Config & secrets surface | `src/config.py` (`pydantic_settings.BaseSettings`) + `.env.example` | ⬜ next |
| 5 | Pydantic schemas | `src/schemas/{dataset,upgrade_context,tool_io,verification,pr,config}.py` | ⬜ |
| 6 | Typed tool wrappers | `src/tools/{ruff,pytest,coverage,git_ops,uv_run,github_mcp}.py` returning Pydantic models | ⬜ |
| 7 | Streamlit prototype | `notebooks/02_streamlit_app.py` (Tailwind CDN) over phases 1–3 | ⬜ |
| 8 | GitHub OAuth (UI) | Login + repo picker (Streamlit session token only) | ⬜ |
| 9 | Repository dependency detection | Manifest parsing → supported-package match (Pydantic-typed) | ⬜ |
| 10 | Risk dashboard | Score, group, WHY, evidence viewer (no scoring logic) | ⬜ |
| 11 | Upgrade Context builder | Deterministic assembly of `UpgradeContext` from dataset + repo evidence | ⬜ |
| 12 | LangGraph spectral graph | `src/agent/` — nodes, edges, prompts, state, retry policy | ⬜ |
| 13 | Multi-agent run | Full graph: Planner → Brancher → Sandboxer → Diagnoser → Fixer → Re-checker → Verifier → PR Author | ⬜ |
| 14 | PR creation | Agent-driven via GitHub MCP; `BranchName` validation; structured body | ⬜ |
| 15 | End-to-end demo | One repo from the frozen matrix, one full upgrade, judges see the PR | ⬜ |

Deferred (out of PoC scope): multi-tenant / SaaS, non-Python ecosystems, vector-DB RAG,
auto-merge, semantic search, custom static analysis.

## Rules per phase

- Each phase produces something runnable/demoable before the next begins.
- Phases 4–7 build on the frozen scoring output (`outputs/risk_scores.csv` / `risk_rules.py`).
- **Phase 12 (LangGraph graph) must be designed before Phase 13 (multi-agent run) is
  wired.** The graph is the contract; the run is the proof.
- Phases 13–14 (execution) must never touch the user's real repository default branch;
  all agent edits happen on a `{type}/{branch-name}` branch in a git worktree.
- The agent gets ONLY the typed `UpgradeContext` package + typed tool surface. No
  arbitrary shell, no secrets, no fabricated branches/files/PRs.
- Verification (in `src/verification.py`) is deterministic parsing only — it never
  decides pass/fail based on the LLM's self-assessment.

## Agent-driven execution contract (frozen)

The agent (LangGraph) is responsible for, in order:

1. **Planning** the upgrade subtasks from the `UpgradeContext`.
2. **Choosing** a `{type}/{branch-name}` based on the planned diff scope.
3. **Creating** the branch via `mcp__github__create_branch` (or the fallback GitHub API
   wrapper).
4. **Provisioning** the sandbox: `git worktree add`, `uv sync`, `uv add <pkg>@<to>`.
5. **Diagnosing** with `ruff` + `pytest` + `coverage.py` (typed tool wrappers).
6. **Fixing** via `edit_file` / `apply_patch` tools.
7. **Re-checking** by re-running the diagnoser.
8. **Parsing** the result into `VerificationResult` (deterministic; the agent never
   overrides `status`).
9. **Routing** through the `Decision router` edge: pass → PR Author, fail + budget left
   → Fixer, fail + budget exhausted → NEEDS WORK report.
10. **Authoring** the PR via `mcp__github__create_pull_request` with a `PRPayload`
    validated by Pydantic.

## Team split (fill in as assigned)

| Area | Modules | Owner |
|---|---|---|
| Data & scoring | dataset, `risk_rules.py`, notebooks | _TBD_ |
| Config & schemas | `src/config.py`, `src/schemas/*` | _TBD_ |
| Tool wrappers | `src/tools/*` (ruff, pytest, uv, git, GitHub MCP) | _TBD_ |
| Ingestion & UI | OAuth (Streamlit), dependency detection, dashboard | _TBD_ |
| Context & verification | `context_builder.py`, `verification.py` | _TBD_ |
| Agent (LangGraph) | `src/agent/*` — graph, nodes, edges, prompts | _TBD_ |
| PR & demo | `pr_orchestrator.py`, end-to-end demo notebook | _TBD_ |

Every owner must be able to explain their module live (Phase 2 ownership check) **and**
trace any LangGraph decision to its prompt + tool call in the run trace.

## Demo requirements

- The demo runs end-to-end on one repository from the frozen matrix.
- Judges see: risk score + WHY → LangGraph agent runs (live trace visible) → branch
  created → sandbox provisioned → diagnosis → fix → verification → PR with evidence.
- Never present the deterministic score as ML; present it as an explainable, tunable
  ruleset (sensitivity analysis ρ ≥ 0.946 under ±50% weight perturbation is the
  supporting evidence).
- Show the **agent trace** during the demo: which node ran, which tool it called, which
  evidence it consumed, which fix it applied. This is the proof that the work is real,
  not hallucinated.
- The PR's branch name must follow `{type}/{branch-name}` — show this explicitly.

## Branch creation defaults (frozen)

- The agent **decides** the `type` (one of `fix`, `feat`, `chore`, `refactor`, `docs`,
  `test`, `ci`) from the planned diff scope.
- Default slug patterns: `<package>-<to-major>-upgrade`, `<package>-<to-version>`,
  `bump-<package>-to-<to-version>`. The agent may deviate when context demands it
  (e.g., `fix/pydantic-v1-removed-callers`).
- The `BranchName` regex enforces lowercase, alphanumerics, `.`, `_`, `-`. Validation
  runs before the GitHub MCP call.

## Configuration and secrets requirements

- `src/config.py` defines `Settings(BaseSettings)` (see `data-contracts.md` §7 and
  `feature-spec/config-and-secrets.md`).
- Required `.env` keys for the demo: `GITHUB_TOKEN`, `OPENAI_API_KEY` (or
  `ANTHROPIC_API_KEY`), optionally `LANGSMITH_API_KEY` for observability.
- `WOOPS_RETRY_BUDGET` (default 3), `WOOPS_DEFAULT_BRANCH` (default `main`),
  `WOOPS_MAX_TOOL_OUTPUT_BYTES` (default 50000), `WOOPS_LOG_LEVEL` (default `INFO`).
- `.env` is gitignored; `.env.example` is committed with empty values.

## Known accepted limitations (v1, documented)

- Scores saturate at 100 for heavy-evidence scenarios (7/18).
- `other` dominates low-signal scenarios (fixes/features carry weight 1).
- Group B is thin (2 scenarios) because evidence mass clusters at extremes.
- LLM API latency dominates the agent phase; PoC budget allows up to N full runs per
  scenario before re-using a cached run.
- The official GitHub MCP server is preferred; if it is unavailable in the demo
  environment, fall back to `langchain_community.tools.github.GitHubAPIWrapper`. Either
  way, no hand-rolled REST client.

## See also

- `context/architecture-context.md` — full architecture (AI agent as source of truth).
- `context/data-contracts.md` — Pydantic models for every IO boundary.
- `context/code-standards.md` — Pydantic / LangGraph / uv / Tailwind standards.
- `context/feature-spec/multi-agent-graph.md` — the spectral graph spec.
- `context/feature-spec/config-and-secrets.md` — `pydantic_settings` surface.
- `context/packages-and-setup.md` — exact `uv` install commands and env vars.
