# Architecture Context

Notebook-first module structure, boundaries, and invariants for the WoOps PoC.

> **Architecture pivot (frozen).** In the v0 architecture, SANDBOX, VERIFY, and PR were
> deterministic code and the agent was a small fix-it loop. **That model is reversed.**
> The **AI agent is the source of truth for execution** — sandbox creation, code editing,
> verification retry, and PR authoring are all **agent-driven via LangGraph** using real
> tools (GitHub MCP, ruff, pytest, git). The deterministic layer shrinks to
> *evidence retrieval*, *risk scoring*, *typed tool wrappers* (Pydantic IO), and
> *verification result parsing* (read exit codes, do not judge). See
> `feature-spec/multi-agent-graph.md` for the spectral graph.

---

## End-to-end pipeline (frozen)

```
GitHub Repository
      |
1. DISCOVER   dependencies + versions + changelogs          (deterministic + LLM extraction)
2. ANALYZE    changes + usage + relationships + coverage     (deterministic tools)
3. PRIORITIZE group packages, rank upgrade groups            (deterministic — risk_rules.py)
4. PLAN       build the Upgrade Context package               (deterministic retrieval + assemble)
      |
      v
5. AGENT  ←── source of truth for execution from here on
   ┌──────────────────────────────────────────────────────────────┐
   │  LangGraph spectral graph (see feature-spec/multi-agent-graph.md)
   │  Planner ──▶ Brancher ──▶ Sandboxer ──▶ Diagnoser ──▶ Fixer │
   │            ▲                                       │       │
   │            │                                       ▼       │
   │            └────────────── Verifier ◀── Re-checker ─────────┘
   │                              │
   │                              ▼
   │                        PR Author (GitHub MCP)
   └──────────────────────────────────────────────────────────────┘
6. VERIFY     ruff + pytest + diff comparison                (deterministic parser)
7. PR         commit + evidence + explanation                (agent via GitHub MCP)
```

Deterministic code is the **IO boundary**: it parses, filters, validates, and runs shell
tools. The **LangGraph agent decides what to do next** and orchestrates those tools.

## Conceptual architecture (frozen)

```
Dependency Upgrade Candidate
        ↓
Dependency Intelligence
  ├── Package Metadata
  ├── Dependency Graph
  ├── Release Notes
  ├── Migration Guides
  ├── GitHub Changes
  └── Security Advisories
        ↓
Upgrade Groups → Risk / Priority → explainable WHY       (deterministic — risk_rules.py)
        ↓
Context Collection                                          (deterministic tools)
  Ruff · pytest · coverage.py · runtime errors · git history ·
  source/tests · dependency metadata · migration evidence
        ↓
Upgrade Context (compact evidence package)                  (Pydantic model)
        ↓
LangGraph Spectral Graph — multi-agent orchestration
  Planner → Brancher → Sandboxer → Diagnoser → Fixer → Verifier → PR Author
        ↑                                                                │
        └────────────── feedback on failure (bounded retry) ◀────────────┘
        ↓
Verified Pull Request on a `{type}/{branch-name}` branch
```

## Module structure (`woops/src/`)

One responsibility per module. The notebook orchestrates; modules compute.

| Module | Responsibility | Status |
|---|---|---|
| `risk_rules.py` | Single source of truth: weights, caps, thresholds, type mapping, version classification, explainable scoring | ✅ exists |
| `evidence_retrieval.py` | Filter dataset logs by package + `(from, to]` version interval; prioritize breaking/security/deprecation/guide | planned |
| `context_builder.py` | Assemble the Upgrade Context package (dependency + application + verification evidence) | planned |
| `schemas/` | **Pydantic v2 models for every IO boundary** — separate from business logic | planned |
| `tools/` | **Typed tool wrappers** (Pydantic input/output) wrapping real CLI / library calls (ruff, pytest, git, coverage, GitHub MCP) — IO only, no decisions | planned |
| `config.py` | **`pydantic_settings.BaseSettings` for all config + secrets**, loaded from `.env` | planned |
| `agent/` | **LangGraph spectral graph** — nodes, edges, state, retry policy, human-in-the-loop hooks | planned |
| `verification.py` | Deterministic pass/fail: parse tool outputs into `VerificationResult`; the agent decides what to do with it | planned |
| `pr_orchestrator.py` | Thin helper exposing the GitHub MCP tools the agent will call (no business logic) | planned |
| `risk_rules.py` (re-stated) | Never duplicated. UI / agent / notebook all import from it | ✅ frozen |

**Hard split — enforced by directory layout:**

```
woops/src/
├── risk_rules.py            # scoring (deterministic, frozen v1)
├── evidence_retrieval.py    # dataset IO
├── context_builder.py       # assembles Upgrade Context
├── verification.py          # parses tool outputs only
├── schemas/                 # Pydantic models (validation only, no logic)
│   ├── dataset.py
│   ├── upgrade_context.py
│   ├── verification.py
│   ├── pr.py
│   └── tool_io.py
├── tools/                   # thin wrappers around real CLI / GitHub MCP
│   ├── ruff.py
│   ├── pytest.py
│   ├── coverage.py
│   ├── git_ops.py
│   └── github_mcp.py
├── config.py                # pydantic_settings
└── agent/                   # LangGraph
    ├── state.py
    ├── nodes/
    ├── edges.py
    ├── graph.py
    └── prompts/
```

### Why this split

- **Pydantic models own validation**, business logic owns decisions. A `LogEntry` model
  rejects malformed provenance at the IO boundary; `risk_rules.py` operates on
  already-validated types. This is the standard separation used by LangChain / LangGraph /
  Pydantic AI / FastAPI.
- **Tool wrappers own IO**. `tools/ruff.py.run()` calls `ruff check --output-format=json`
  and returns a typed `RuffRunResult`. It does not decide whether findings matter.
- **The agent owns the loop**. LangGraph nodes are small, typed, and observable.

## AI / non-AI split (frozen decision table)

| Component | AI? | Approach |
|---|---|---|
| GitHub integration (UI OAuth) | No | GitHub OAuth App for login + repo picker |
| GitHub operations by agent | Yes (via tool) | **GitHub MCP server** (official) — same tool surface human coding agents use |
| Dependency detection | No | `requirements` / `tomli` / `pip` API — parsed deterministically |
| Latest versions | No | PyPI JSON API |
| Dependency graph | No | `pipdeptree` / lock files / metadata |
| Changelog extraction & classification | Yes (offline, frozen) | LLM structured output → dataset |
| API usage detection | No | Ruff first; custom detectors only on demonstrated gap |
| Test execution / coverage | No (IO) | `pytest` / `coverage.py` subprocess — agent calls the tool, parser validates output |
| Priority score & grouping | No | Deterministic formula (`risk_rules.py`) |
| Sandbox orchestration | **Yes (agent)** | LangGraph `Sandboxer` node calls `git worktree` + `uv` through tools |
| Code modification | **Yes (agent)** | LangGraph `Fixer` node uses `apply_patch` / `edit_file` tools |
| Verification retry | **Yes (agent)** | LangGraph `Verifier` returns typed result; agent decides retry policy |
| PR creation | **Yes (agent)** | LangGraph `PR Author` node uses `mcp__github__create_pull_request` |
| Branch creation | **Yes (agent)** | LangGraph `Brancher` node picks `{type}/{name}` and calls GitHub MCP |
| Final pass/fail verdict | No | Real test exit codes only — never the LLM's self-assessment |

## Evidence hierarchy

Evidence answers different questions; never treat one source as universal truth.

| Evidence | Answers |
|---|---|
| Dependency metadata | What is installed? |
| Release notes | What maintainers say changed |
| Migration guide | How consumers should adapt |
| Git diff | What implementation changed |
| Ruff diagnostics | What static issues are observable |
| Tests | What behavior currently fails |
| Coverage | Which affected code is exercised |
| Runtime traces | What actually breaks |
| Git history | Why code looks the way it does |

Strength ordering (indicative): runtime failure > test failure > static diagnostic >
dependency API evidence > migration docs > release notes > commit/PR > heuristic match.

## Upgrade Risk vs Application Impact (two separate numbers)

- **Upgrade Risk** (0–100): how concerning is this upgrade in general? Available pre-sandbox.
- **Application Impact**: how much evidence that *this* application is affected?
  `UNKNOWN` before sandbox → `HIGH` after context collection → `CONFIRMED` after sandbox
  verification (e.g., "7 tests failing").

Never conflate the two in UI or scoring.

## Multi-agent spectral graph (summary — full spec in `feature-spec/multi-agent-graph.md`)

The LangGraph is **spectral**: nodes run as small, single-responsibility async functions;
edges are conditional; the same `WoOpsState` flows through every node. Retry is bounded
by a per-scenario budget; the loop is observable through LangSmith or stdout trace.

Nodes (each is a thin async function that reads `WoOpsState`, calls typed tools, returns
a partial state delta):

1. **Planner** — reads Upgrade Context, decomposes the upgrade into ordered subtasks.
2. **Brancher** — picks `{type}/{branch-name}` based on planned diff scope, calls
   `mcp__github__create_branch`. **No templating in code** — the agent decides the name.
3. **Sandboxer** — creates a `git worktree`, runs `uv sync` and `uv add <package>@<to>`,
   captures install output as a `ToolRunResult`.
4. **Diagnoser** — calls `ruff` + `pytest` + `coverage.py`; emits structured evidence.
5. **Fixer** — applies minimal patches to satisfy lint/tests using `edit_file` /
   `apply_patch` tools. The agent reasons; the tool applies.
6. **Re-checker** — re-runs Diagnoser, compares before/after.
7. **Verifier** — pure parser: builds `VerificationResult` from the comparison. No
   decision-making.
8. **Decision router** (edge function) — if pass → `PR Author`; if fail and budget left
   → `Fixer`; if budget exhausted → `NEEDS WORK` report.
9. **PR Author** — composes structured PR body from accumulated evidence, calls
   `mcp__github__create_pull_request`. The PR body is *generated* by the agent
   (so it can adapt), but its **fields** are typed by `schemas/pr.PRPayload`.
10. **Reporter** — writes the run summary back to the user / UI.

## Invariants (non-negotiable)

1. Frozen experimental matrix — packages and versions never change.
2. Risk score is deterministic, explainable, and lives only in `risk_rules.py`.
3. The LLM extracts/classifies evidence but is **never** the final authority for priority
   score, group assignment, or verification verdict. Test runner exit codes decide.
4. Every piece of dependency evidence carries source + sourceUrl provenance. No hallucinated logs.
5. **The AI agent is the source of truth for execution** — sandbox, code editing,
   branch creation, PR creation, retry policy. Deterministic code is *only* the IO boundary.
6. The agent uses **real, off-the-shelf tools** (GitHub MCP, ruff, pytest, uv, git) — no
   hand-rolled GitHub client, no custom AST/LibCST analyzer, no custom static analysis layer
   without a demonstrated gap.
7. The original repository is never modified on its default branch during analysis; all
   agent edits happen on a new `{type}/{branch-name}` branch in a worktree.
8. The agent receives a compact **Upgrade Context** (Pydantic-typed), never the entire repository.
9. Agent tool set is typed and Pydantic-validated at IO boundary; secrets are loaded via
   `pydantic_settings` from `.env` and **never** appear in tool inputs or traces.
10. Static analysis (Ruff) runs twice — baseline vs upgraded — and WoOps reports the *diff* of findings.
11. **No business logic in `schemas/`** — Pydantic models validate IO only.
12. **No business logic in `tools/`** — tools return typed outputs, no decisions.
13. Missing or unverifiable information is reported as `unknown`, not guessed.
14. **All branches created by the agent follow `{type}/{branch-name}`** (see `project-overview.md`).
15. **Streamlit uses Tailwind CSS via CDN** — no local build, no npm.
16. **Package manager is `uv` only** for the prototype. No pip / poetry / pipenv.
17. The deterministic scoring formula is **never called "ML"** in demos, docs, or PR bodies.
