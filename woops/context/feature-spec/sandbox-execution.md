# Feature Spec — Sandbox Execution (agent-orchestrated)

Phase 13. The Sandboxer node in the LangGraph spectral graph. The agent provisions
an isolated environment to test the upgrade, while the original repository's default
branch remains untouched.

> **Post-pivot.** The sandbox is no longer a deterministic infrastructure module — it
> is **orchestrated by the LangGraph Sandboxer node** using real tools (`git worktree`,
> `uv`, `git apply`). The typed tool wrappers in `woops/src/tools/` are the IO boundary;
> the agent decides *what* to do, the tools do *how* it gets done.

## Purpose

Give the agent a typed, isolated surface to:
1. Create a new branch on the user's repository using the conventional
   `{type}/{branch-name}` pattern.
2. Materialize a `git worktree` for that branch.
3. Run `uv sync` to install the existing pinned dependencies.
4. Run `uv add <package>@<to>` to install the target version.
5. Run ruff, pytest, and coverage in that environment.
6. Capture every command as a typed `ToolRunResult`.

The agent is the source of truth for *which* commands to run; the tools are the source
of truth for *how* they execute and *what* they return.

## User story

As a developer, I let WoOps test a risky upgrade on a feature branch in an isolated
worktree. My real repository default branch is never modified during analysis, and
every command the agent runs is captured for audit.

## Inputs

- A typed `UpgradeContext` (`schemas/upgrade_context.py::UpgradeContext`).
- A planned `{type}/{branch-name}` written to `WoOpsState.branch_name` by the Brancher
  node (validated by the `BranchName` Pydantic type).
- A `Settings` singleton (default branch name, retry budget, max tool output bytes).
- A GitHub token in `Settings.github_token` (used by the GitHub MCP tool to create
  the branch; never passed to the LLM).

## Outputs

- `WoOpsState.branch_name` — the validated `{type}/{branch-name}`.
- `WoOpsState.worktree_path` — the absolute path to the worktree.
- A list of `ToolRunResult` for every `uv` / `git` command run.
- All commands captured in `WoOpsState.trace` (append-only audit log).

## Behavior (frozen)

The Sandboxer node (an async function in `src/agent/nodes/sandboxer.py`) executes the
following sequence, calling typed tools and assembling a state delta:

1. **Validate inputs.** `branch_name` must be a `BranchName` (regex enforced by
   Pydantic). `worktree_path` is computed as a temp directory
   (`tempfile.mkdtemp(prefix="woops-")`). If the GitHub MCP `create_branch` call
   fails, the run terminates with `status=failed`.

2. **Create the branch** on the remote via the GitHub MCP tool
   (`mcp__github__create_branch`) — from the user's default branch
   (`Settings.woops_default_branch`, default `main`) to the new branch.

3. **Create the worktree** via `tools/git_ops.py::worktree_add(repo_url, branch,
   path)` — runs `git worktree add -b <branch> <path> <remote>/<default_branch>`.
   Captures `ToolRunResult`. A non-zero exit terminates the run with `status=failed`.

4. **Install existing dependencies** via `tools/uv_run.py::sync(path)` — runs
   `uv sync --frozen` inside the worktree. Captures `ToolRunResult`.

5. **Install the target version** via `tools/uv_run.py::add(path, package,
   version)` — runs `uv add <package>==<to_version>`. Captures `ToolRunResult`.
   A non-zero exit (resolver failure) is recorded; the agent decides whether to
   retry with a different version or report `NEEDS WORK`.

6. **Update state** by returning the delta: `{branch_name, worktree_path, status:
   "diagnosing"}` and appending the `ToolRunResult`s to `WoOpsState.trace`.

The node does **not** run ruff / pytest / coverage — those happen in the Diagnoser
node (see `context-collection.md`). Splitting concerns this way keeps each node small
and testable.

## Tool wrappers (in `woops/src/tools/`)

```
git_ops.worktree_add(repo_url: str, branch: BranchName, path: str) -> ToolRunResult
git_ops.diff(path: str) -> ToolRunResult
git_ops.apply_patch(path: str, patch: str) -> ToolRunResult

uv_run.sync(worktree_path: str) -> ToolRunResult
uv_run.add(worktree_path: str, package: PackageLiteral, version: str) -> ToolRunResult
uv_run.run(worktree_path: str, command: str) -> ToolRunResult
```

Every wrapper returns a `ToolRunResult` (see `data-contracts.md` §4). No wrapper
makes a decision; the agent decides what to do with the result.

## Boundaries (frozen)

| Rule | Enforcement |
|---|---|
| Branch name conforms to `{type}/{branch-name}` | `BranchName` Pydantic type validates before any GitHub MCP call |
| Original default branch is never modified | Sandboxer never pushes to the default branch; the Brancher only creates a new branch off it |
| `uv` operations stay inside the worktree | `uv_run.*` accepts `worktree_path` and runs there; no `os.chdir` at module scope |
| Command output is bounded | `WOOPS_MAX_TOOL_OUTPUT_BYTES` truncates `stdout` / `stderr` in `ToolRunResult` |
| Network is limited | `uv add` is the only network operation in the sandbox; no other subprocess opens sockets |
| Secrets never appear in tool inputs | The GitHub token is read from `Settings` and passed via the GitHub MCP client config, not via the LLM |
| No business logic in `tools/` | Wrappers are pure IO — no `if/else` that decides *what* to do, only *how* |

## Anti-hallucination guarantees

- The Sandboxer **cannot** create a branch with an invalid name — `BranchName`
  validation rejects before the GitHub MCP call.
- The Sandboxer **cannot** install a package outside the frozen matrix without
  surfacing it in the trace — `uv_run.add` records the exact `uv add` invocation.
- The Sandboxer **cannot** modify the default branch — `worktree_add` always points
  at the new branch and the remote is read-only via the worktree's own checkout.
- The Sandboxer **cannot** exceed the output budget — `ToolRunResult` truncates
  before the LLM ever sees the output.

## Acceptance criteria

1. After a full sandbox run, `git status` in the original repository default branch
   is clean.
2. `uv sync` succeeds for all frozen-matrix scenarios' `fromVersion` baselines
   against the fixture repository.
3. `uv add <package>@<to>` produces a `ToolRunResult` with a recorded command, exit
   code, and bounded stdout / stderr.
4. `ToolRunResult` for a failing `uv add` (e.g., resolver conflict) has
   `exit_code != 0`, `timed_out=False`, and a `stderr` that contains the resolver
   error.
5. Worktree teardown (`git worktree remove`) is invoked by the Reporter node at the
   end of the run; no orphan worktrees remain.
6. The Sandboxer never opens a socket other than via the registered tools.

## Out of scope

- Hand-rolled GitHub REST client (use MCP).
- Hand-rolled `uv` wrapper (use `uv_run.py`; one wrapper per command).
- Docker-based isolation (deferred unless `git worktree` proves insufficient).
- Parallel multi-scenario sandboxes.
- Cloud / remote execution.
- Windows-container parity guarantees (demo runs on the presenter's machine).
