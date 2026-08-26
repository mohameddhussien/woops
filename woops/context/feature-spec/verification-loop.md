# Feature Spec — Verification Loop

Phase 12. Deterministic pass/fail gate with agent retry.

## Purpose

Decide — using only deterministic signals — whether the upgraded sandbox actually works, and
drive the retry loop back to the agent when it doesn't.

## User story

As a developer, I trust WoOps' "READY FOR REVIEW" verdict because it comes from real test runs
and static checks, not from an LLM's self-assessment.

## Inputs

- Baseline results (pre-upgrade): Ruff findings, pytest results.
- Upgraded results: Ruff findings, pytest results, runtime errors.
- Sandbox git diff (files changed by the agent).

## Outputs

- `VerificationResult` (see data-contracts.md §4):
  `status(pass|fail)`, ruff_new_findings, tests_before/after, diff_scope_ok,
  intended_files_changed.
- On fail: structured failure evidence package fed back to the agent
  (new Ruff diagnostics + failing test tracebacks).

## Behavior

1. Compare before/after test results: pass requires no new failures vs baseline
   (pre-existing failures are recorded but don't block).
2. Compute Ruff diff: new findings = upgraded − baseline; new findings alone do not fail
   verification but are reported prominently.
3. Scope check: changed files ⊆ intended scope (manifest + files implicated by Upgrade Context).
4. Verdict logic is plain code over exit codes and structured results. The LLM has zero input.
5. On fail → return evidence to agent-upgrade-fixer for another iteration (bounded by its budget).

## Boundaries

- 100% deterministic. The agent never writes or influences its own verdict.
- Pre-existing baseline failures must be snapshotted before any modification so they can be
  excluded from "new failures".

## Acceptance criteria

1. A scenario where all tests pass after upgrade yields status=pass.
2. A scenario with one newly failing test yields status=fail plus that test's traceback in the
   feedback package.
3. An agent edit outside intended scope flips diff_scope_ok=false and fails verification even if
   tests pass.
4. Verdict is byte-identical across repeated runs on identical inputs (no nondeterminism).

## Out of scope

Type-checker gates (pyright/mypy) — deferred unless a demonstrated gap appears;
performance/regression benchmarking.