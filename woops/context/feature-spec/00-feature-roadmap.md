# Feature Roadmap

Index of feature specs (alphabetical). Each spec defines purpose, inputs/outputs,
behavior, boundaries, and acceptance criteria for one feature. Read the relevant spec
before implementing that feature.

> **Post-pivot roadmap.** The architecture is reversed: the **AI agent (LangGraph) is
> the source of truth for execution**. The deterministic layer is reduced to
> validation (`schemas/`), retrieval (`evidence_retrieval.py`), scoring
> (`risk_rules.py`), context assembly (`context_builder.py`), and verification parsing
> (`verification.py`). New specs `multi-agent-graph.md` and `config-and-secrets.md`
> have been added; the sandbox / verification / pr specs are rewritten as
> agent-orchestrated; the agent spec is renamed from a single agent to a multi-agent
> spectral graph.

| Spec | Feature | Phase | Status |
|---|---|---|---|
| [risk-scoring-grouping.md](risk-scoring-grouping.md) | Deterministic risk scoring & grouping | 2–3 | ✅ done (v1 frozen) |
| [config-and-secrets.md](config-and-secrets.md) | `pydantic_settings.BaseSettings` + `.env` | 4 | ⬜ next |
| *(schemas live in `src/schemas/`; spec is `data-contracts.md`)* | Pydantic v2 schemas for every IO boundary | 5 | ⬜ planned |
| *(tool wrappers live in `src/tools/`; spec is `data-contracts.md` §4 + the affected feature spec)* | Typed tool wrappers (ruff, pytest, uv, git, GitHub MCP) | 6 | ⬜ planned |
| *(Streamlit UI spec is `ui-context.md`; Tailwind CDN is the styling layer)* | Streamlit prototype (Tailwind CDN) | 7 | ⬜ planned |
| [github-integration.md](github-integration.md) | GitHub OAuth (UI) + GitHub MCP (agent) | 8 | ⬜ planned |
| [dependency-detection.md](dependency-detection.md) | Manifest parsing & supported-package matching (Pydantic-typed) | 9 | ⬜ planned |
| [risk-dashboard.md](risk-dashboard.md) | Risk dashboard + evidence viewer UI (import-only) | 4, 10 | ⬜ next |
| [static-context-rag.md](static-context-rag.md) | Deterministic evidence retrieval → typed `UpgradeContext` | 11 | ⬜ planned |
| [multi-agent-graph.md](multi-agent-graph.md) | **LangGraph spectral graph for the agent** (state, nodes, edges, prompts) | 12 | ⬜ planned |
| [agent-upgrade-fixer.md](agent-upgrade-fixer.md) | Agent-driven upgrade fix loop on a `{type}/{branch-name}` branch | 13 | ⬜ planned |
| [sandbox-execution.md](sandbox-execution.md) | Agent-orchestrated sandbox via `git worktree` + `uv` | 13 | ⬜ planned |
| [context-collection.md](context-collection.md) | Typed tool wrappers for ruff / pytest / coverage / git / uv | 9–13 | ⬜ planned |
| [verification-loop.md](verification-loop.md) | Deterministic `VerificationResult` parser + agent retry edge | 13 | ⬜ planned |
| [pr-creation.md](pr-creation.md) | Agent-driven PR via GitHub MCP; `BranchName` + `PRPayload` validation | 14 | ⬜ planned |

Deferred (out of PoC scope): multi-tenant / SaaS, non-Python ecosystems, vector-DB
RAG, auto-merge, semantic search, custom static analysis.

## Cross-cutting rules for every feature

- Frozen matrix untouched; dataset read-only.
- Deterministic components produce evidence; AI only reasons over it — and even then
  only through typed tools, never free-form.
- Every output carries provenance or an explicit `unknown`.
- **Each feature lands with a runnable demo path and a progress-tracker update.**
- `schemas/` is validation only; `tools/` is IO only; `agent/nodes/` is orchestration
  only. Crossing these is a code-review red flag.
- Secrets never appear in tool inputs, prompts, or traces.
- All agent-created branches follow `{type}/{branch-name}` (see `project-overview.md`).
- The agent uses real, off-the-shelf tools (GitHub MCP, ruff, pytest, uv, git) — no
  hand-rolled equivalents.
