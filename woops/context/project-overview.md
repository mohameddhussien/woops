# Project Overview

## What WoOps is

WoOps is a **Dependency Upgrade Intelligence** system built for the Cairo 2026 DevOps Hackathon
(Track 2 — *Accelerate Development with AI & DevOps*).

Before any AI agent modifies a user's repository during a dependency upgrade, WoOps:

1. Collects high-value **dependency-side evidence** (release notes, changelogs, migration guides,
   security advisories).
2. Collects **repository-side evidence** (static analysis, tests, coverage, runtime errors, git history).
3. Computes an **explainable deterministic risk score** and groups upgrades into priority groups.
4. Hands a compact, verified **Upgrade Context** to a **multi-agent LangGraph** that *itself*
   orchestrates sandbox creation, code modification, verification, and PR authoring using
   **real GitHub / shell / filesystem tools** (not pre-baked deterministic code).
5. Produces a Pull Request with full evidence attached on a feature branch named
   `{type}/{branch-name}` (e.g., `fix/pydantic-2-upgrade`).

Core thesis (frozen):

> WoOps does not predict how to upgrade a dependency. It assembles enough trustworthy context that
> a multi-agent system can safely perform, verify, and document the upgrade end-to-end.

**Deterministic tools produce the evidence. AI agents — wired through LangGraph with real
tools (GitHub MCP, pytest, ruff, git) — act on the evidence. The agent never fabricates;
every action is a tool call against the live repo.**

## Users

- Primary: Python developers / DevOps engineers maintaining repositories with outdated dependencies.
- Demo audience: hackathon judges evaluating innovation, practical impact (DORA metrics relevance),
  technical implementation, usability, and presentation.

## What WoOps answers

- What changed between the current and target dependency versions?
- Which changes are breaking? Which APIs are deprecated? Were security issues fixed?
- What migration instructions exist?
- How risky is this upgrade — and **why** (explainable, per-component breakdown)?
- What repository code may be affected?
- Can an AI agent safely perform the upgrade?
- Did the upgrade pass tests and static analysis? If not, can the agent inspect, fix, and retry?
- Is a verified, evidence-rich PR ready for review?

## Deliverable shape (hackathon PoC)

- Frozen experimental dataset: `woops/data/woops_dependency_logs.json`
  (3 repositories × 6 packages = 18 upgrade scenarios, 588 evidence logs).
- Owned Python modules in `woops/src/` driven end-to-end by notebooks in `woops/notebooks/`.
- A **multi-agent LangGraph** (`woops/src/agent/`) that orchestrates the full upgrade flow using
  real tools — including a **GitHub MCP server** (so the agent never hallucinates PR / branch
  / file content).
- A thin Streamlit prototype (`woops/notebooks/02_streamlit_app.py`) for the live demo,
  styled with the **Tailwind CSS CDN** (no local build pipeline).
- No web app, database, queue, or auth beyond GitHub OAuth for the demo.
- **Package manager: `uv`** (not pip) for the prototype. `pyproject.toml` + `uv.lock` only.

## Architectural pivot (post-hackathon-mid-review, frozen)

The original architecture framed Sandbox / Verify / PR as deterministic code with the agent
as a small fix-it loop. **That has been reversed.** The **AI agent is the source of truth for
execution**: it creates the branch, checks out the worktree, runs install, calls ruff / pytest,
applies patches, and authors the PR — all through real tools. The deterministic layer
shrinks to:

- **Evidence retrieval** (deterministic log filtering by `(from, to]`).
- **Risk scoring** (deterministic formula in `src/risk_rules.py`).
- **Tool wrappers** (typed Pydantic IO, no business logic).
- **Verification result parser** (read exit codes; do not judge).

Everything else — sandbox orchestration, code modification, branch / PR lifecycle — is
**agent-driven via LangGraph** so the system can adapt to any upgrade shape, not just the
frozen matrix.

## Non-goals (explicitly out of scope)

- Model training / ML-based risk prediction (risk score is a transparent deterministic formula).
- Custom AST/LibCST/Pyright static-analysis infrastructure (Ruff + pytest + coverage first;
  custom analysis only when a demonstrated gap exists).
- Multi-ecosystem support (Python only for the PoC).
- Production RAG (vector DB); Phase 1 uses deterministic retrieval over the JSON dataset
  ("static-context RAG").
- Hand-rolled HTTP client for GitHub (we use the **official GitHub MCP server** so the agent
  uses the same tool surface human coding agents use).
- React-heavy dashboard, autonomous infrastructure, observability platform.
- Auto-merging PRs. The human reviews and merges.

## Frozen experimental matrix (do NOT change)

| Repo | Strategy | Packages (from → to) |
|---|---|---|
| repo-1 | Major | pydantic 1.10.26→2.13.4, django 5.2.17→6.1, flask 2.3.3→3.1.3, numpy 1.26.4→2.5.2, pandas 2.3.3→3.0.5, sqlalchemy 1.4.54→2.0.52 |
| repo-2 | Minor | pydantic 2.0.0→2.13.4, django 6.0.0→6.1, flask 3.0.0→3.1.3, numpy 2.0.0→2.5.2, pandas 3.0.0→3.0.5, sqlalchemy 2.0.0→2.0.52 |
| repo-3 | Patch | pydantic 2.13.0→2.13.4, django 6.0.0→6.0.8, flask 3.1.0→3.1.3, numpy 2.5.0→2.5.2, pandas 3.0.0→3.0.5, sqlalchemy 2.0.0→2.0.52 |

Target versions are a historical snapshot — never substitute newer releases discovered later.

## Branch naming convention (frozen, applies to all agent-created work)

The agent creates branches on the user's repository using the conventional pattern
**`{type}/{branch-name}`** (matches `git-flow` / GitHub default-branch-protection defaults):

| `type`     | Used for                                                 |
|------------|----------------------------------------------------------|
| `fix/`     | Bug fix produced by an upgrade patch                     |
| `feat/`    | New feature unlocked by an upgrade (rare in PoC)         |
| `chore/`   | Pure dependency bump with no semantic code change        |
| `refactor/`| Code reorganization required by an upgrade               |
| `docs/`    | Documentation-only upgrade companion                     |
| `test/`    | Test-only companion change                               |
| `ci/`      | CI / tooling companion change                            |

Concrete example for the pydantic 1.x → 2.x upgrade:
`fix/pydantic-2-upgrade` (or `chore/pydantic-2-upgrade` if the upgrade required no source
edits). The agent picks `type` based on the actual `git diff` scope; this is a *decision*
in the LangGraph, not a template.
