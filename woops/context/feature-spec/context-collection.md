# Feature Spec — Context Collection (typed tool wrappers, agent-orchestrated)

Phases 9–13. The Diagnoser and Re-checker nodes in the LangGraph spectral graph.
Both nodes are tiny async functions that call typed tool wrappers; the wrappers do
the actual IO; the agent decides *what* to run and *when*.

> **Post-pivot.** Context collection is no longer a separate "phase 9" that
> pre-computes evidence; it is the **Diagnoser node** in the spectral graph, called
> once after sandbox provisioning and again after each Fixer iteration. The tool
> wrappers are typed; their output is a Pydantic model that the agent and the
> Verifier can consume without re-parsing.

## Purpose

Run deterministic analysis tools (Ruff, pytest, coverage.py, git history) against
the sandboxed repository and collect structured, typed evidence that feeds the
`UpgradeContext` and the `VerificationResult`. The wrappers do the IO; the agent
orchestrates the calls; the Verifier parses the outputs.

## User story

As the system, before asking an agent to fix code, I collect concrete evidence:
what static issues appear, which tests fail, what actually breaks at runtime, and
why the code looks the way it does — and the agent gets a typed model, not a
free-form dict.

## Inputs

- A `WoOpsState` with a valid `worktree_path` (set by the Sandboxer node).
- A `Settings` singleton (max tool output bytes, log level, ruff rules).
- The frozen `UpgradeContext` (so the Diagnoser knows which packages matter).

## Outputs

- A typed `RepositoryEvidence` bundle (a Pydantic model) embedded in
  `WoOpsState.last_repository_evidence`:
  - `ruff: RuffRunResult` (baseline + upgraded diff)
  - `pytest: PytestRunResult`
  - `coverage: CoverageRunResult | None`
  - `runtime_errors: list[RuntimeError]`
  - `git_diff: GitDiffSummary`
  - `relevant_files: list[RelevantFile]` (heuristic over the upgrade context)
- A list of `ToolRunResult` for every CLI invocation.
- All calls recorded in `WoOpsState.trace`.

## Tool wrappers (in `woops/src/tools/`, frozen)

```
ruff.run(worktree_path, phase: Literal["baseline","upgraded"], rules: list[str] | None) -> RuffRunResult
pytest.run(worktree_path, phase: Literal["baseline","upgraded"]) -> PytestRunResult
coverage.run(worktree_path, phase: Literal["baseline","upgraded"]) -> CoverageRunResult
git_ops.log(worktree_path, range: str) -> GitLogResult
git_ops.diff(worktree_path) -> GitDiffResult
```

Each wrapper:
- Runs the underlying CLI with `--output-format=json` (or the equivalent).
- Parses the JSON into a typed Pydantic model.
- Truncates `stdout` / `stderr` to `WOOPS_MAX_TOOL_OUTPUT_BYTES`.
- Returns a typed model; **never** a dict.

The agent picks the rule set per package (e.g., `PD*` for pandas, `NPY*` for
numpy, `UP*` for pyupgrade). The selection logic is in the Diagnoser node's
prompt; the wrapper just runs whatever rules the agent requests.

## Behavior (frozen)

The Diagnoser node (`src/agent/nodes/diagnoser.py`) executes the following sequence:

1. **Baseline pass** — run ruff + pytest + coverage on the `fromVersion` environment
   (captured by Sandboxer before `uv add`). Store results in
   `WoOpsState.baseline_evidence`.
2. **Upgraded pass** — after `uv add <package>@<to>`, run the same tools. Store
   results in `WoOpsState.upgraded_evidence`.
3. **Diff** — compute `ruff_new_findings = upgraded.ruff - baseline.ruff` and
   `new_test_failures = upgraded.pytest.failures - baseline.pytest.failures`.
   This is a small pure function in `src/verification.py::diff_evidence()`.
4. **Git history** — read `git log -- <relevant_files>` for context on why the
   code looks the way it does.
5. **Assemble `RepositoryEvidence`** as a typed Pydantic model and return the
   state delta.

The Re-checker node is a slimmed-down Diagnoser: it re-runs ruff + pytest +
coverage only (no baseline; no git history) and computes the diff against the
previous `upgraded_evidence`. This is what runs after every Fixer iteration.

## Boundaries (frozen)

| Rule | Enforcement |
|---|---|
| No LLM interpretation here | Tool wrappers are pure IO; they return typed models with no commentary |
| No custom AST/LibCST/Pyright | If dependency evidence names an API Ruff cannot see being used, the gap is recorded as a typed `GapReport`; a targeted detector may be added later only with a demonstrated need |
| Output size bounded | `WOOPS_MAX_TOOL_OUTPUT_BYTES` truncates before the LLM sees anything |
| No business logic in `tools/` | Wrappers return `ToolRunResult` / typed models; they do not decide *what* counts as a finding |
| Tool calls are recorded | Every wrapper appends to `WoOpsState.trace` via `utils/trace.py::record()` |
| Reproducible | Running collection twice on an unchanged sandbox yields identical evidence (no timestamps in the typed models; only CLI version + counts) |

## Why this is post-pivot different

In the v0 architecture, Phase 9 was a one-shot pre-computation that fed a
*static* `UpgradeContext` into a *single* agent. In the new architecture, the
Diagnoser runs **inside the graph**, **multiple times** (once per iteration), and
its output is the `FailureEvidence` that drives the Fixer. The tool wrappers are
the same; the loop is what changed.

## Acceptance criteria

1. Running collection twice on an unchanged sandbox yields byte-identical
   `RepositoryEvidence` (excluding the `id` and `timestamp_iso` fields).
2. Ruff diff correctly attributes findings to baseline vs upgraded phases.
3. Coverage output maps affected files → covered / uncovered status.
4. A repository with no tests still yields valid (empty-but-explicit) test /
   coverage evidence.
5. Every tool call is recorded in `WoOpsState.trace` with a `ToolRunResult`.
6. Tool wrappers never return a raw dict; the return type is a Pydantic model.
7. `WOOPS_MAX_TOOL_OUTPUT_BYTES` is enforced by the wrapper, not the agent.

## Out of scope

- Type checking (pyright/mypy) — deferred unless a demonstrated gap appears.
- Performance benchmarking.
- Multi-language analysis.
- Hand-rolled AST visitor.
- LLM interpretation of findings (the agent does this, not the tools).

## See also

- `data-contracts.md` §4 — `RuffRunResult`, `PytestRunResult`,
  `CoverageRunResult`, `ToolRunResult`, `RepositoryEvidence`.
- `multi-agent-graph.md` — the Diagnoser and Re-checker nodes in context.
- `sandbox-execution.md` — the Sandboxer node that prepares the worktree.
- `verification-loop.md` — how the diff is consumed.
- `code-standards.md` — separation of validation from logic, "prefer ready-made".
