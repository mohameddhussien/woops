# Feature Spec — Multi-Agent Spectral Graph (LangGraph)

Phase 12. The full LangGraph spec for WoOps. This is the **contract** that Phase 13
(the multi-agent run) implements. Designing the graph first ensures every node has
typed inputs, typed outputs, and a clearly bounded responsibility.

> **Why "spectral".** The graph is decomposed into single-responsibility async
> functions, each running a small piece of the upgrade flow. "Spectral" here means
> *decomposed* — like decomposing a signal into its frequency components, each
> node handles one frequency of the upgrade work. Edges are pure typed routing
> functions; the state is a single typed `WoOpsState` that flows through the
> graph unchanged in shape.

## Purpose

Define the LangGraph `StateGraph` that drives WoOps end-to-end: from a typed
`UpgradeContext` and `RepositoryDependencies` to a verified PR on a
`{type}/{branch-name}` branch, with full observability through `WoOpsState.trace`.

The graph is the source of truth for **what order nodes run in**, **what data
flows between them**, and **how the retry policy is enforced**. Deterministic code
is the IO boundary; the graph is the orchestration.

## Graph (frozen)

```
                          ┌────────────┐
                          │   START    │
                          └─────┬──────┘
                                ▼
                          ┌────────────┐
                          │  Planner   │  async; reads UpgradeContext, writes plan[]
                          └─────┬──────┘
                                ▼
                          ┌────────────┐
                          │  Brancher  │  async; picks {type}/{name}, mcp__github__create_branch
                          └─────┬──────┘
                                ▼
                          ┌────────────┐
                          │ Sandboxer  │  async; git worktree, uv sync, uv add
                          └─────┬──────┘
                                ▼
                          ┌────────────┐
                          │ Diagnoser  │  async; ruff + pytest + coverage (baseline → upgraded)
                          └─────┬──────┘
                                ▼
                          ┌────────────┐
                          │  Fixer     │  async; reads FailureEvidence, applies patches via
                          └─────┬──────┘  mcp__github__create_or_update_file
                                │
                                ▼
                          ┌────────────┐
                          │Re-checker  │  async; re-runs Diagnoser-style checks
                          └─────┬──────┘
                                │
                                ▼
                          ┌────────────┐
                          │ Verifier   │  async; builds VerificationResult (deterministic)
                          └─────┬──────┘
                                │
              ┌─────────────────┼─────────────────┐
              │                 │                 │
              ▼                 ▼                 ▼
       ┌────────────┐    ┌────────────┐    ┌────────────┐
       │ Decision   │    │ Decision   │    │ Decision   │
       │ router     │    │ router     │    │ router     │
       │ (pass)     │    │ (fail,     │    │ (fail,     │
       │            │    │ budget OK) │    │ exhausted) │
       └─────┬──────┘    └─────┬──────┘    └─────┬──────┘
             ▼                 │                 ▼
       ┌────────────┐          │          ┌────────────┐
       │ PR Author  │          │          │  Reporter  │
       └─────┬──────┘          │          └─────┬──────┘
             ▼                 ▼                 ▼
       ┌────────────┐    (back to Fixer)  ┌────────────┐
       │  Reporter  │                     │   END      │
       └─────┬──────┘                     └────────────┘
             ▼
       ┌────────────┐
       │    END     │
       └────────────┘
```

The `Decision router` is a single pure edge function whose output is one of
`"pr_author"`, `"fixer"`, or `"needs_work"`. It is not an LLM call.

## State (frozen)

`WoOpsState` (TypedDict, defined in `src/agent/state.py`):

```python
class WoOpsState(TypedDict, total=False):
    # Inputs (set once at graph start)
    upgrade_id: str
    upgrade_context: UpgradeContext        # typed Pydantic model
    repository_dependencies: RepositoryDependencies

    # Tool handles / config (set once, never mutated by nodes)
    settings: Settings
    tools: dict[str, Any]                  # MCP tools + uv_run + git_ops + ruff + pytest + coverage

    # Plan (set by Planner, read by Sandboxer, Fixer, Verifier)
    plan: list[PlanStep]

    # Branch + worktree (set by Brancher + Sandboxer)
    branch_name: BranchName | None
    worktree_path: str | None
    default_branch: str

    # Evidence (set by Diagnoser / Re-checker)
    baseline_evidence: RepositoryEvidence | None
    upgraded_evidence: RepositoryEvidence | None
    last_repository_evidence: RepositoryEvidence | None

    # Verification (set by Verifier)
    last_verification: VerificationResult | None
    iterations: int

    # PR (set by PR Author)
    pr_payload: PRPayload | None
    pr_url: HttpUrl | None

    # Status (updated by every node)
    status: Literal["planning","branching","sandboxing","diagnosing",
                    "fixing","verifying","pr_authoring","done",
                    "needs_work","failed"]

    # Trace (append-only)
    trace: list[TraceEntry]
```

`PlanStep` (Pydantic model in `schemas/upgrade_context.py`):

```python
class PlanStep(BaseModel):
    step_id: str
    intent: str                            # free-form intent (the agent decides)
    target_files: list[str]
    acceptance_signal: Literal["tests_pass","ruff_clean","diff_minimal","manual"]
    rationale: str
```

`TraceEntry` (Pydantic model in `schemas/tool_io.py`):

```python
class TraceEntry(BaseModel):
    node: str
    started_at: str                        # ISO timestamp
    duration_ms: int
    inputs_summary: str                    # redacted
    outputs_summary: str                   # redacted
    tool_calls: list[GitHubMCPCallRecord]
    llm_calls: int
```

## Nodes (frozen — one file per node in `src/agent/nodes/`)

Each node is an async function:

```python
async def node(state: WoOpsState) -> dict[str, Any]:
    """Read state, call typed tools, return a partial state delta."""
    ...
```

| Node | File | Reads from state | Writes to state | Calls |
|---|---|---|---|---|
| Planner | `planner.py` | `upgrade_context`, `repository_dependencies` | `plan`, `status="branching"` | LLM with Jinja `prompts/planner.j2` |
| Brancher | `brancher.py` | `plan`, `default_branch` | `branch_name`, `status="sandboxing"` | LLM (proposes name) + `mcp__github__create_branch` (validates + creates) |
| Sandboxer | `sandboxer.py` | `branch_name`, `upgrade_context` | `worktree_path`, `status="diagnosing"`, append to `trace` | `tools/git_ops.worktree_add`, `tools/uv_run.sync`, `tools/uv_run.add` |
| Diagnoser | `diagnoser.py` | `worktree_path`, `upgrade_context` | `baseline_evidence`, `upgraded_evidence`, `last_repository_evidence`, `status="fixing"`, append to `trace` | `tools/ruff.run`, `tools/pytest.run`, `tools/coverage.run`, `tools/git_ops.log` |
| Fixer | `fixer.py` | `last_repository_evidence`, `last_verification`, `upgrade_context` | `iterations` (++), append to `trace` | LLM with Jinja `prompts/fixer.j2` + `mcp__github__create_or_update_file` + `tools/git_ops.diff` |
| Re-checker | `re_checker.py` | `worktree_path`, `last_repository_evidence` | `last_repository_evidence` (overwrite), append to `trace` | `tools/ruff.run`, `tools/pytest.run`, `tools/coverage.run` |
| Verifier | `verifier.py` | `baseline_evidence`, `last_repository_evidence`, `upgrade_context` | `last_verification`, `status="verifying"`, append to `trace` | `verification.py::build_verification_result` (deterministic parser) |
| PR Author | `pr_author.py` | `last_verification`, `upgrade_context`, `branch_name`, `trace` | `pr_payload`, `pr_url`, `status="pr_authoring"`, append to `trace` | LLM with Jinja `prompts/pr_author.j2` + `mcp__github__create_pull_request` |
| Reporter | `reporter.py` | full state | `status` (final: `done` / `needs_work` / `failed`), persist `outputs/agent_runs/<id>.json` | filesystem only |

The `Decision router` edge is a single file in `src/agent/edges.py`:

```python
def route_after_verify(state: WoOpsState) -> str:
    v = state["last_verification"]
    if v is None or v.status == "fail":
        if state["iterations"] >= state["settings"].woops_retry_budget:
            return "needs_work"
        return "fixer"
    return "pr_author"
```

## Edges (frozen)

- `planner → brancher` (always)
- `brancher → sandboxer` (always)
- `sandboxer → diagnoser` (always)
- `diagnoser → fixer` (always, on first iteration)
- `fixer → re_checker` (always)
- `re_checker → verifier` (always)
- `verifier → {pr_author, fixer, needs_work}` via `route_after_verify` edge
- `pr_author → reporter` (always)
- `needs_work → reporter` (always)

## Prompts (Jinja, version-controlled in `src/agent/prompts/`)

| File | Used by | Purpose |
|---|---|---|
| `planner.j2` | Planner | Decompose `UpgradeContext` into ordered `PlanStep`s. Inputs: context fields, `relevant_files`. Outputs: list of `{step_id, intent, target_files, acceptance_signal, rationale}`. |
| `brancher.j2` | Brancher | Propose a `BranchName` (`{type}/{name}`) given the planned diff scope. Output is validated by `BranchName` Pydantic type before any GitHub MCP call. |
| `fixer.j2` | Fixer | Read `FailureEvidence` + relevant files; propose a minimal patch. Output is a unified-diff snippet; the `mcp__github__create_or_update_file` tool requires a `before` assertion. |
| `pr_author.j2` | PR Author | Compose the `PRPayload.body_markdown` from `UpgradeContext` + `VerificationResult` + agent trace. Output is validated by the `PRPayload` body-section validator. |

Prompts are Jinja templates — no f-strings inline. Each prompt is a small file
that can be diffed in PRs and tested with snapshot tests against golden outputs.

## Tool binding (frozen)

The graph is compiled with the typed tools bound to the nodes that need them:

```python
from langgraph.graph import StateGraph, START, END
from langchain_mcp_adapters.tools import load_mcp_tools
from woops.src.config import get_settings
from woops.src.agent.state import WoOpsState
from woops.src.agent.nodes import (
    planner, brancher, sandboxer, diagnoser, fixer,
    re_checker, verifier, pr_author, reporter,
)
from woops.src.agent.edges import route_after_verify

async def build_graph() -> StateGraph:
    settings = get_settings()
    github_tools = await load_mcp_tools(
        server="github",                       # official GitHub MCP server
        env={"GITHUB_TOKEN": settings.github_token},
    )
    tools_by_node = {
        "brancher": [t for t in github_tools if t.name == "create_branch"],
        "fixer":    [t for t in github_tools if t.name == "create_or_update_file"],
        "pr_author": [t for t in github_tools if t.name == "create_pull_request"],
    }

    graph = StateGraph(WoOpsState)
    graph.add_node("planner",    planner.run)
    graph.add_node("brancher",   brancher.run)
    graph.add_node("sandboxer",  sandboxer.run)
    graph.add_node("diagnoser",  diagnoser.run)
    graph.add_node("fixer",      fixer.run)
    graph.add_node("re_checker", re_checker.run)
    graph.add_node("verifier",   verifier.run)
    graph.add_node("pr_author",  pr_author.run)
    graph.add_node("reporter",   reporter.run)

    graph.add_edge(START, "planner")
    graph.add_edge("planner", "brancher")
    graph.add_edge("brancher", "sandboxer")
    graph.add_edge("sandboxer", "diagnoser")
    graph.add_edge("diagnoser", "fixer")
    graph.add_edge("fixer", "re_checker")
    graph.add_edge("re_checker", "verifier")
    graph.add_conditional_edges(
        "verifier",
        route_after_verify,
        {"pr_author": "pr_author", "fixer": "fixer", "needs_work": "reporter"},
    )
    graph.add_edge("pr_author", "reporter")
    graph.add_edge("reporter", END)
    return graph
```

## Retry policy (frozen)

- **Budget**: `WOOPS_RETRY_BUDGET` from `Settings` (default 3).
- **Counter**: `WoOpsState.iterations` (incremented by the Fixer node each time
  it runs).
- **Exhaustion**: when `iterations >= woops_retry_budget`, the `route_after_verify`
  edge returns `"needs_work"`, which routes to the Reporter (not the Fixer).
- **No infinite loops**: the only cycle is `verifier → fixer → re_checker → verifier`;
  the cycle is bounded by the budget.

## Observability (frozen)

- **Stdout trace**: every node prints `[node] started / finished` with a redacted
  summary. The redaction layer scrubs `*_TOKEN`, `*_KEY`, `*_SECRET` substrings.
- **LangSmith**: if `Settings.langsmith_api_key` is set, the graph is compiled
  with `LangSmithTracer`; otherwise the stdout trace is the only record.
- **Run summary**: at the end of every run (success, failure, or `NEEDS WORK`),
  the Reporter writes `outputs/agent_runs/<upgrade_id>.json` containing the full
  state minus secrets.

## Anti-hallucination guarantees (per node, frozen)

| Node | Guarantee | Enforcement |
|---|---|---|
| Planner | Output is a list of typed `PlanStep` | Pydantic validation before the next node |
| Brancher | Output is a valid `BranchName` | `BranchName` regex before any MCP call |
| Sandboxer | Every command is a typed `ToolRunResult` | `tools/uv_run.py` returns Pydantic only |
| Diagnoser | No LLM interpretation; pure tool IO | `tools/ruff.py` etc. are pure IO |
| Fixer | Patches are real `before` / `after` snippets asserted by the tool | `mcp__github__create_or_update_file` requires a `before` match |
| Re-checker | Identical to Diagnoser | Same tool wrappers |
| Verifier | `status` is set by deterministic parser from real exit codes | `verification.py` is pure code |
| PR Author | Body has every required section; branch is `BranchName` | Pydantic `field_validator`s run before the MCP call |
| Reporter | Persists a sanitized state | Secrets are redacted before write |

## Acceptance criteria

1. `build_graph()` returns a `StateGraph` whose `mermaid` diagram matches the
   ASCII diagram above (verified by `graph.get_graph().to_mermaid()`).
2. Running the graph on a fixture input with a stubbed LLM and stubbed tools
   causes every node to execute in the documented order.
3. `route_after_verify` is a pure function — verified by table-driven tests over
   `(status, iterations, budget)` tuples.
4. A `BranchName("random-name")` is rejected by the Brancher before any MCP call.
5. A `PRPayload` missing a required section is rejected by the PR Author before
   any MCP call.
6. The graph refuses to run if `Settings.github_token` is empty and a GitHub MCP
   tool would be needed (the error names the missing key).
7. A full run on a fixture repository produces a `RunSummary` at
   `outputs/agent_runs/<id>.json` with no secret values in any string field.

## Out of scope (frozen)

- Hand-rolled state machine (use LangGraph `StateGraph`).
- Nested graphs (no supervisor agent, no sub-graphs).
- Message-passing between graphs (the only IPC is via `WoOpsState`).
- Auto-merge after PR creation.
- Hand-rolled GitHub client (use the official MCP server, fall back to
  `langchain_community`).

## See also

- `data-contracts.md` §8 — `WoOpsState`, `PlanStep`, `TraceEntry`.
- `architecture-context.md` — full architecture (AI agent as source of truth).
- `agent-upgrade-fixer.md` — the agent's overall responsibilities.
- `sandbox-execution.md`, `context-collection.md`, `verification-loop.md`,
  `pr-creation.md`, `github-integration.md` — the per-node specs.
- `code-standards.md` — LangGraph / Pydantic / uv / Tailwind rules.
