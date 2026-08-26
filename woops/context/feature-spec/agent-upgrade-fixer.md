# Feature Spec — Agent Upgrade Fixer (multi-agent LangGraph)

Phase 13. The **multi-agent spectral graph** that performs the upgrade modifications
end-to-end. **The agent is the source of truth for execution** — sandbox, code
editing, retry, and PR are all driven by the agent through real tools.

> See `multi-agent-graph.md` for the full graph spec. This spec covers the agent's
> responsibilities from the user's perspective (what it does, what it doesn't do, what
> guarantees it provides). The other specs (`sandbox-execution.md`, `verification-loop.md`,
> `pr-creation.md`) cover the tools the agent uses.

## Purpose

Take a typed `UpgradeContext`, run a LangGraph spectral graph that creates a
`{type}/{branch-name}` branch on the user's repository, provisions a sandbox,
diagnoses the upgrade impact with ruff / pytest / coverage, applies minimal patches
to make the upgrade pass, and authors a verified PR with full evidence.

The agent **iterates** until the deterministic `VerificationResult` is `pass` or its
retry budget is exhausted; on exhaustion it produces a structured `NEEDS WORK`
report (no PR is offered).

## User story

As a developer, I see a high-risk upgrade in the dashboard, click "Start Upgrade",
and watch WoOps create a branch, run the upgrade in a sandbox, fix what breaks, and
hand me a verified PR with the full evidence trail — so I review instead of
debugging changelogs.

## Inputs

- **Typed `UpgradeContext`** (`schemas/upgrade_context.py::UpgradeContext`) — never
  the whole repository, never free-form dicts.
- **`Settings`** loaded from `.env` via `pydantic_settings` — model name, retry
  budget, default branch, max tool output size, etc.
- **Real tools** the LangGraph nodes can call:
  - `mcp__github__*` (or `langchain_community.tools.github.*` fallback) — branch, PR,
    file read / write.
  - `tools/git_ops.py` — `git worktree add`, `git diff`, `git apply`.
  - `tools/uv_run.py` — `uv sync`, `uv add <pkg>@<to>`, `uv run <cmd>`.
  - `tools/ruff.py` — `ruff check --output-format=json`.
  - `tools/pytest.py` — `pytest -q --tb=line --json-report` (or junit-xml).
  - `tools/coverage.py` — `coverage report --format=json` (or `pytest-cov`).
- **Typed `WoOpsState`** (`src/agent/state.py`) — the LangGraph state that flows
  through every node.

## Outputs

- A new branch `{type}/{branch-name}` on the user's repository.
- A git worktree containing the upgraded + patched code.
- A `VerificationResult` (`schemas/verification.py`) — `pass` or `fail` with
  structured evidence.
- A `PRPayload` (`schemas/pr.py`) — typed; the body is validated by Pydantic.
- A `GitHubMCPCallRecord` list — the full audit trail of every GitHub operation.
- A `RunSummary` written to `outputs/agent_runs/<upgrade_id>.json` for replay.

## Behavior (LangGraph spectral graph, frozen)

```
   ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐
   │ Planner  │──▶│ Brancher │──▶│ Sandboxer│──▶│Diagnoser │
   └──────────┘    └──────────┘    └──────────┘    └──────────┘
                                                       │
                                                       ▼
                          ┌──────────┐    ┌──────────┐
                          │  Fixer   │◀─── Re-checker│
                          └──────────┘    └──────────┘
                               │              ▲
                               │  (fail)      │
                               └──────────────┘
                               │  (pass)
                               ▼
                          ┌──────────┐    ┌──────────┐    ┌──────────┐
                          │ Verifier │──▶│PR Author │──▶│ Reporter │
                          └──────────┘    └──────────┘    └──────────┘
```

Each node is a small async function returning a state delta. The `Decision router`
edge reads `VerificationResult.status` and routes to `Fixer` (retry) or `PR Author`
(commit). Budget exhaustion routes to `NEEDS WORK`.

## Anti-hallucination guarantees (every one enforced by code, not by prompt)

| Hallucination risk | Enforcement |
|---|---|
| Random branch name | `BranchName` Pydantic type rejects anything not matching `^(fix\|feat\|chore\|refactor\|docs\|test\|ci)/[a-z0-9._-]+$` before any GitHub MCP call |
| Fabricated file content | `read_file` returns the real bytes; `edit_file` requires a `before` snippet asserted to match the live file |
| Fabricated test result | `VerificationResult.status` is set by the deterministic parser from real exit codes; the LLM never writes it |
| Fabricated PR body | `PRPayload.body_markdown` is validated to contain every required section header; missing sections → retry |
| Secret leakage | `*_TOKEN`, `*_KEY`, `*_SECRET` substrings are redacted from any string before logging or display |
| Phantom API response | Every GitHub operation goes through the official MCP server; the LLM cannot bypass it |

## Boundaries (frozen)

| Rule | Enforcement |
|---|---|
| No arbitrary shell commands | The agent can only call registered tools (typed wrappers); no `subprocess` from nodes |
| No network access beyond tools | Tools handle their own network policy; the agent does not open sockets |
| No secrets in tool inputs | `Settings` provides tokens via `RunnableConfig`; tool wrappers read from config, not from LLM output |
| No verdict authority | `VerificationResult` is set by `verification.py` (deterministic) and the LLM only consumes it |
| Scope discipline | The `Verifier` compares changed files against `UpgradeContext.relevant_files`; out-of-scope edits fail verification |
| Branch naming | `BranchName` validates before any GitHub MCP call |
| `schemas/` purity | No business logic in schemas — only validation. No `if/else` in `schemas/*.py` |
| `tools/` purity | No business logic in tools — only IO. No `if/else` in `tools/*.py` |
| Budget bound | `iterations < WOOPS_RETRY_BUDGET`; exhaustion → `NEEDS WORK` |

## Acceptance criteria

1. Given a typed `UpgradeContext` for a frozen-matrix scenario, the agent produces
   a branch that matches `{type}/{branch-name}` and a `PRPayload` whose
   `body_markdown` passes the section validator.
2. Every `mcp__github__*` call appears in `WoOpsState.trace` with a
   `GitHubMCPCallRecord`; no call happens off-record.
3. On a scenario with a recoverable failure, the agent loops through Fixer →
   Re-checker → Verifier until pass or budget exhaustion.
4. On budget exhaustion, the final state is `status=needs_work` with a
   `FailureEvidence` summary, **no PR is offered**, and the run is persisted to
   `outputs/agent_runs/`.
5. The LLM cannot create a branch with a non-conforming name — verified by a
   negative test that injects `random-name` and asserts the GitHub MCP call is
   blocked.
6. The `Decision router` edge is a 3-line function, not an LLM call — verified by
   reading `src/agent/edges.py`.
7. Tool outputs are Pydantic models; the LLM never sees a raw dict. Verified by
   asserting every tool's return type.

## Out of scope (post-pivot, restated)

- Hand-rolled GitHub REST client (use MCP).
- Hand-rolled state machine (use LangGraph).
- Hand-rolled validators (use Pydantic).
- Hand-rolled config loading (use `pydantic_settings`).
- Multi-agent orchestration beyond the spectral graph (no nested graphs, no
  supervisor agent, no message-passing between graphs).
- Autonomous repo-wide refactors outside the upgrade scope.
- Self-written verification logic.
- Auto-merge.

## See also

- `multi-agent-graph.md` — full LangGraph state, node, edge, and prompt spec.
- `sandbox-execution.md` — the Sandboxer node's tools.
- `verification-loop.md` — the Verifier node and retry edge.
- `pr-creation.md` — the PR Author node and the `PRPayload` schema.
- `data-contracts.md` — every IO model this feature uses.
- `code-standards.md` — LangGraph / Pydantic / uv / Tailwind rules.
