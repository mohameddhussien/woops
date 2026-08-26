# Feature Spec — Verification Loop (deterministic parser + agent retry edge)

Phase 13. The Verifier node and the Decision router edge in the LangGraph spectral
graph. The parser is deterministic; the routing decision is a small typed edge
function — *not* an LLM call.

> **Post-pivot.** The verification **verdict** is still 100% deterministic (real test
> exit codes, real ruff diff, real scope check). What changed is the **routing** of
> the verdict: instead of a deterministic loop, the LangGraph `Decision router` edge
> routes `pass → PR Author` or `fail + budget left → Fixer` or `fail + budget
> exhausted → NEEDS WORK`. The agent decides *what* to do with the verdict; the
> parser decides *what the verdict is*.

## Purpose

Decide — using only deterministic signals — whether the upgraded sandbox actually
works, and feed a structured `FailureEvidence` package back to the agent when it
doesn't. The Verifier never overrides the LLM's self-assessment with a guess; the
LLM never overrides the Verifier's typed result.

## User story

As a developer, I trust WoOps' `READY FOR REVIEW` verdict because it comes from real
test runs and real static checks, not from an LLM's self-assessment. When the agent
loops, every loop's failure is a typed `FailureEvidence` the agent reasons about.

## Inputs

- `BaselineResults` — pre-upgrade ruff findings, pytest results, coverage.
- `UpgradedResults` — post-upgrade ruff findings, pytest results, runtime errors.
- `SandboxGitDiff` — files changed by the agent (from `tools/git_ops.diff`).
- `UpgradeContext.relevant_files` — the intended scope.
- `WOOPS_RETRY_BUDGET` from `Settings`.

## Outputs

- A typed `VerificationResult` (see `data-contracts.md` §5):
  - `status: Literal["pass","fail"]`
  - `ruff_new_findings: list[RuffFinding]`
  - `tests_before: PytestRunResult`
  - `tests_after: PytestRunResult`
  - `diff_scope_ok: bool`
  - `intended_files_changed: list[str]`
  - `raw_comparison: dict`
- On `status == "fail"`: a `FailureEvidence` block carrying:
  - `new_ruff: list[RuffFinding]`
  - `new_test_failures: list[TestFailure]`
  - `tracebacks: list[str]` (truncated)
  - `scope_violations: list[str]`

The agent never sees a raw dict; it sees typed models.

## Behavior (frozen)

### Verifier node (`src/agent/nodes/verifier.py`)

A small async function that:
1. Reads `BaselineResults` and `UpgradedResults` from `WoOpsState`.
2. Computes the test diff: `new_failures = upgraded.failures - baseline.failures`.
3. Computes the ruff diff: `new_findings = upgraded.ruff - baseline.ruff`.
4. Computes the scope check: `changed_files = git_diff()`,
   `out_of_scope = changed_files - upgrade_context.relevant_files`.
5. Sets `status = "pass"` if and only if:
   - `new_failures` is empty
   - `out_of_scope` is empty
   - **and** the install / build produced a runnable environment (no `ToolRunResult`
     with `exit_code != 0` for the install commands)
6. Returns the `VerificationResult` in the state delta. The agent never overrides
   `status`.

### Decision router edge (`src/agent/edges.py`)

A 3-line function, *not* an LLM call:

```python
def route_after_verify(state: WoOpsState) -> str:
    if state["last_verification"].status == "pass":
        return "pr_author"
    if state["iterations"] >= state["settings"].woops_retry_budget:
        return "needs_work"
    return "fixer"
```

This is intentionally not an LLM call. Asking the LLM to "decide whether to retry"
is asking it to reimplement an `if/else` at 100× the cost.

### Reporter on exhaustion

When the router returns `"needs_work"`, the run terminates with:
- `WoOpsState.status = "needs_work"`
- A `RunSummary` (`outputs/agent_runs/<upgrade_id>.json`) containing the full trace
  and the final `FailureEvidence`.
- **No PR is offered** in the Streamlit UI; instead a `NEEDS WORK` card is shown.

## Why the agent decides the retry policy (not deterministic code)

The deterministic layer cannot decide *how* to fix a failure — it can only report
*that* there is a failure. The retry policy ("try a different pydantic config
approach", "loosen a type annotation") is a reasoning call. So the routing
**mechanism** (the edge function) is deterministic, but the **target of the
retry** (the Fixer node) is agent-driven.

Concretely, the agent:
- Reads the `FailureEvidence` from the previous iteration.
- Decides which file to read next.
- Decides which patch to apply.
- Decides when a failure is unfixable within the budget.

The agent cannot:
- Override `VerificationResult.status`.
- Create a branch with a non-conforming name.
- Edit a file outside `UpgradeContext.relevant_files` without flipping
  `diff_scope_ok=false`.

## Boundaries (frozen)

- **100% deterministic verdict.** The Verifier node never sets `status` from LLM
  output; only from real exit codes and diffs.
- **Pre-existing baseline failures are snapshotted** before any modification so they
  can be excluded from "new failures".
- **No business logic in `schemas/`** — `VerificationResult` is a pure Pydantic model.
- **No business logic in `tools/`** — `tools/pytest.py` parses the JSON, it does
  not decide what "failing" means.
- **Budget is a setting, not a magic number** — `WOOPS_RETRY_BUDGET` from
  `pydantic_settings`.

## Anti-hallucination guarantees

- The LLM cannot fabricate `VerificationResult.status` — it is set by the
  deterministic parser.
- The LLM cannot skip a failure — the parser's diff is exhaustive over the captured
  `ToolRunResult`s.
- The LLM cannot make an out-of-scope edit without being caught — the scope check
  runs on every iteration, not just the first.
- The LLM cannot bypass the budget — the edge function reads from `WoOpsState`
  which the agent cannot mutate past the edge.

## Acceptance criteria

1. A scenario where all tests pass after upgrade yields `status="pass"`,
   `diff_scope_ok=True`, `ruff_new_findings=[]`.
2. A scenario with one newly failing test yields `status="fail"`, that test's
   `traceback_excerpt` in `FailureEvidence.tracebacks`, and the agent's next
   iteration receives the typed `FailureEvidence` as input.
3. An agent edit outside intended scope flips `diff_scope_ok=False` and fails
   verification even if tests pass.
4. Verdict is byte-identical across repeated runs on identical inputs (no
   nondeterminism).
5. The `Decision router` edge is a pure function — verified by table-driven tests
   over `(status, iterations, budget)` tuples.
6. On budget exhaustion, no PR is offered; the run trace persisted to
   `outputs/agent_runs/` contains the final `FailureEvidence`.

## Out of scope

- Type-checker gates (pyright/mypy) — deferred unless a demonstrated gap appears.
- Performance / regression benchmarking.
- LLM-as-judge verification (forbidden by architecture).
- Hand-rolled "verifier" logic (use `verification.py` and the typed
  `VerificationResult`).

## See also

- `data-contracts.md` §5 — `VerificationResult` and `FailureEvidence` schemas.
- `multi-agent-graph.md` — the Verifier node and Decision router edge in context.
- `agent-upgrade-fixer.md` — how the agent consumes `FailureEvidence`.
- `code-standards.md` — LangGraph / Pydantic / uv / Tailwind rules.
