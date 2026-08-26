# Progress Tracker

Current phase, decisions, and open items. Update after every meaningful change.

> **Post-pivot (2026-08-26).** Architecture has been reversed: SANDBOX, AGENT, VERIFY,
> and PR are now **agent-driven via LangGraph** rather than deterministic code with a
> small fix-loop. The deterministic layer is reduced to validation, retrieval, scoring,
> and verification parsing. The phase plan has been re-numbered. This tracker is the
> canonical record of what was decided and what to do next.

## Current status

**Phase: 4 — Config & secrets surface (next up).** Phases 1–3 complete and frozen.
Phases 4–15 are re-scoped to the new architecture.

## Completed

- [x] Phase 1 — Dependency evidence dataset
  - `data/woops_dependency_logs.json`: 3 repos × 6 packages = 18 scenarios, 588 logs,
    full provenance (description/source/sourceUrl/type/version).
- [x] Phase 2 — Deterministic risk scoring
  - `src/risk_rules.py` = single source of truth (weights, caps, thresholds,
    `LOG_TYPE_MAP`, version classification, explainable scoring).
  - `notebooks/01_risk_scoring.ipynb`: data checks, scoring of all 18 scenarios,
    distributions, repo comparison, sensitivity analysis.
- [x] Phase 3 — Risk grouping
  - Groups A/B/C with per-component breakdown + reasons → `outputs/risk_scores.csv`,
    charts → `outputs/risk_distribution.png`.
- [x] Architecture pivot (2026-08-26)
  - Reversed the v0 architecture: SANDBOX, AGENT, VERIFY, PR are now agent-driven
    via LangGraph with real GitHub MCP tools. Deterministic layer shrinks to
    validation, retrieval, scoring, and verification parsing.
  - All context files updated for consistency (overview, architecture, contracts,
    standards, AI rules, implementation, UI, every affected feature spec).
  - New files: `feature-spec/multi-agent-graph.md`, `feature-spec/config-and-secrets.md`,
    `context/packages-and-setup.md`.

## Current results (18 scenarios, unchanged)

- Mean score **58.22** · A: 9 · B: 2 · C: 7
- repo-1 (major) mean 96.7 · repo-2 (minor) mean 56.2 · repo-3 (patch) mean 21.8
- Sensitivity: rankings stable under ±50% weight perturbation (ρ ≥ 0.946 vs baseline).

## Decisions log

| Date       | Decision | Rationale |
|------------|----------|-----------|
| —          | Freeze experimental matrix (3×6=18 scenarios) | Comparable evaluation across major/minor/patch |
| —          | Deterministic scoring formula, no ML | Explainability + defensibility; tune via sensitivity analysis |
| —          | Dataset types fix/feature map to `other` in scoring | Conservative; avoids inflating risk on routine changes |
| —          | Version intervals are half-open `(from, to]` | Baseline version's own notes excluded |
| —          | No custom AST/LibCST for MVP; Ruff is the static evidence source | Existing tools cover most needs; build custom only on demonstrated gap |
| —          | Static-context RAG (JSON filtering), no vector DB | PoC scope; deterministic + free |
| —          | Streamlit only as thin demo wrapper | Graded artifact is package + notebook |
| 2026-08-26 | **Architecture pivot: agent is the source of truth for execution** | Original v0 model (deterministic sandbox + small fix-loop agent) was too rigid; v0 could not adapt to non-matrix upgrades. The agent now drives sandbox, code editing, retry, branch, and PR via real tools. |
| 2026-08-26 | **Multi-agent via LangGraph spectral graph** | Single-agent loop is opaque; spectral graph gives typed state, observable nodes, and pure edge functions for routing. |
| 2026-08-26 | **Use the official GitHub MCP server (not hand-rolled REST)** | Anti-hallucination: the agent uses the same tool surface human coding agents use. Fallback: `langchain_community.tools.github.GitHubAPIWrapper`. |
| 2026-08-26 | **Pydantic v2 schemas live in `src/schemas/` and own validation only** | Standard separation used by LangChain / LangGraph / Pydantic AI / FastAPI. |
| 2026-08-26 | **All configuration / secrets via `pydantic_settings.BaseSettings` loaded from `.env`** | Typed config; secrets default to empty string; clear validation errors. |
| 2026-08-26 | **All secret fields default to empty string** | User fills in `.env`; the consumer raises a clear `MissingSecretError` with the key name if needed. |
| 2026-08-26 | **Package manager is `uv` only** | Faster, reproducible, lockfile-based; matches LangGraph / Pydantic / modern Python stack. |
| 2026-08-26 | **Streamlit uses Tailwind CSS via Play CDN** | No npm / no build / no `node_modules`. |
| 2026-08-26 | **Branch naming: `{type}/{branch-name}` (convention)** | `git-flow` default; the agent decides `type`; `BranchName` Pydantic type validates before any GitHub MCP call. |
| 2026-08-26 | **Tests focus on business logic and IO contracts, not from-scratch logic** | High-value / fast tests at the schemas + business-logic layers; LLM and tool outputs are not re-tested. |
| 2026-08-26 | **Prefer ready-made tools and frameworks** | Pydantic, LangGraph, Ruff, pytest, uv, GitHub MCP, Tailwind CDN — no hand-rolled equivalents. |

## Open items

- [ ] Assign module owners (team split table in `implementation-rules.md`).
- [ ] Phase 4: build `src/config.py` (`pydantic_settings.BaseSettings`) + `.env.example`.
- [ ] Phase 5: build `src/schemas/{dataset,upgrade_context,tool_io,verification,pr,config}.py`.
- [ ] Phase 6: build typed tool wrappers in `src/tools/*` returning Pydantic models.
- [ ] Phase 7: build `notebooks/02_streamlit_app.py` (Tailwind CDN) over phases 1–3.
- [ ] Phase 8: wire GitHub OAuth for the Streamlit UI (session token, not persisted).
- [ ] Phase 9: dependency detection (manifest parsing → Pydantic `PackageMatch`).
- [ ] Phase 10: risk dashboard (no scoring logic, import-only).
- [ ] Phase 11: `context_builder.py` — assemble typed `UpgradeContext`.
- [ ] Phase 12: `src/agent/` — LangGraph spectral graph (nodes, edges, state, prompts).
- [ ] Phase 13: end-to-end run on `repo-1` against a fixture repository.
- [ ] Phase 14: PR creation via GitHub MCP; `BranchName` validation enforced.
- [ ] Phase 15: live demo, judges see the PR with full evidence + live agent trace.
- [ ] Confirm LLM provider for agent phase (cost/quality/structured-output tradeoff);
      default recommendation: **OpenAI `gpt-4o-mini` for the planner, `gpt-4o` for
      the fixer** (cheap reasoning for routing, strong model for code edits).
- [ ] Confirm whether the official GitHub MCP server is reachable from the demo
      environment; if not, fall back to `langchain_community.tools.github.*`.
- [ ] Confirm whether `langsmith` tracing is on for the live demo (optional but
      powerful for the "trace visible" requirement).
- [ ] Ruff benchmark experiment (baseline vs upgraded findings on 3–5 real upgrades)
      before building any context-collection code — establishes how much custom analysis
      is needed (still recommended before Phase 11).
- [ ] Sandbox strategy: `git worktree` + `uv` (default) vs Docker (only if worktrees
      prove insufficient on a frozen-matrix scenario).

## What to test next

After Phase 4: load `Settings` from a sample `.env`, verify required-key validation
errors name the missing key. Confirm `gitignore` excludes `.env` and includes
`.env.example`.

After Phase 5: `DependencyDataset.model_validate_json(...)` on the frozen JSON
succeeds; a deliberately malformed entry produces a Pydantic error path that points
at the bad field. `BranchName("fix/pydantic-2-upgrade")` validates;
`BranchName("random-name")` raises.

After Phase 6: each tool wrapper returns a Pydantic model on a real CLI run; a failing
CLI run returns a `ToolRunResult(exit_code != 0, ...)` with stderr captured.

After Phase 7: launch Streamlit, walk all screens against `outputs/risk_scores.csv`,
verify displayed scores / groups / reasons match the CSV exactly (no duplicated
scoring logic). Tailwind utility classes render in `st.markdown` blocks.

After Phase 12: draw the spectral graph (the ASCII one in
`feature-spec/multi-agent-graph.md` and the LangGraph `StateGraph` `mermaid` dump)
match. Run the graph on a fixture input with a stubbed LLM; assert all nodes execute
in the documented order and `WoOpsState` flows correctly.

After Phase 13: full end-to-end run on `repo-1` / pydantic against a fixture; the
PR appears on GitHub with the correct branch name, the body has every required
section, the `VerificationResult` matches the test runner's exit code.

## Risk register

| Risk | Mitigation |
|---|---|
| GitHub MCP server unreachable in demo env | Fall back to `langchain_community.tools.github.GitHubAPIWrapper`; either way, no hand-rolled client |
| LLM hallucination of branch names, file edits, or PR content | `BranchName` regex, `edit_file` `before` assertion, `PRPayload` body validator, typed tool outputs |
| LLM latency blows the demo budget | `WOOPS_RETRY_BUDGET` cap; cache deterministic tool results; `langsmith` trace for post-hoc review |
| Pydantic v2 model_validator does too much | Strict separation: validators enforce *structure*; logic lives in `risk_rules.py` / `verification.py` |
| Streamlit Tailwind CDN rate-limited offline | `st.cache` the `<script>` tag at app start; document offline mode |
| `uv` not installed on demo machine | `packages-and-setup.md` lists `pip install uv` as the only pip use ever allowed (or use the `uv` standalone binary) |
