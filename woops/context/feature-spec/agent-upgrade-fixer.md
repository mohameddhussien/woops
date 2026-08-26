# Feature Spec — Agent Upgrade Fixer

Phase 11. The single constrained LLM agent that performs the upgrade modifications.

## Purpose

Apply compatibility fixes to the sandboxed repository using the Upgrade Context, iterating until
deterministic verification passes or the retry budget is exhausted.

## User story

As a developer, I want WoOps to automatically fix my code for a dependency upgrade and show me
exactly what it changed and why, so I can review a ready PR instead of debugging changelogs.

## Inputs

- **Upgrade Context package** (see data-contracts.md §3) — never the whole repository.
- Fixed tool set exposed to the agent:
  `read_file()`, `search_code()`, `apply_patch()`, `run_tests()`, `run_ruff()`,
  `inspect_error()`, `git_diff()`.

## Outputs

- Patches applied in the sandbox (tracked as diffs).
- Agent trace: plan → actions → observations per iteration.
- Final handoff to deterministic verification (the agent does NOT declare success itself).

## Behavior

```
Inspect (relevant files + evidence)
   ↓
Plan (which changes, in what order)
   ↓
Modify (apply_patch)
   ↓
Run ruff + tests
   ↓
Failure? → inspect_error → refine plan → loop
   ↓ pass
Hand off to Verification feature
```

- Iteration budget is capped (e.g., max N loops) to bound cost/time; on exhaustion, report
  `NEEDS WORK` with the failure evidence.
- The agent works only inside the sandbox working tree.

## Boundaries

| Rule | Enforcement |
|---|---|
| No arbitrary shell commands | Tool allowlist only |
| No network access | Beyond package install handled by sandbox, not agent |
| No secrets access | Secrets never enter context; missing env vars surface as "manual intervention required" |
| No verdict authority | Verification result comes from test runner exit codes, not LLM output |
| Scope discipline | Changes limited to files implicated by the Upgrade Context |

## Acceptance criteria

1. Given a prepared sandbox with a failing upgrade scenario from the frozen matrix, the agent
   produces at least one valid patch and re-runs checks.
2. All agent actions are logged and reproducible in the trace.
3. Agent cannot execute any tool outside the allowlist (verified by negative test).
4. On retry-budget exhaustion, output is a structured NEEDS WORK report, not a crash.

## Out of scope

Multi-agent orchestration, autonomous repo-wide refactors, self-written verification logic.