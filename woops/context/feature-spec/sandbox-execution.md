# Feature Spec — Sandbox Execution

Phase 8. Isolated environment for safely testing the upgrade.

## Purpose

Create an isolated copy of the user's repository, install target dependency versions there,
and provide a controlled execution surface for analysis runners and the agent — while the
original repository remains untouched.

## User story

As a developer, I let WoOps test a risky upgrade in an isolated sandbox so my real repository
is never modified during analysis.

## Inputs

- Selected repository (local path or cloned from GitHub).
- Target versions for matched scenarios (frozen matrix).

## Outputs

- Sandbox handle: working tree + isolated Python environment.
- Execution API used by later features: `install(targets)`, `run(cmd) -> stdout/stderr/exit_code`,
  `snapshot_diff()`.
- Install results per package (success/failure + resolver output).

## Behavior

1. Materialize sandbox: clone or git worktree of the repo on a temporary branch.
2. Create isolated environment: venv (MVP default) or Docker container (alternative — decide at
   Phase 8 start; see open items).
3. Install baseline dependencies → verify importability.
4. On upgrade: install target versions inside the sandbox only.
5. All command execution captured with exit codes and bounded output.

## Boundaries

- The sandbox is **deterministic infrastructure, not an AI agent**.
- Original working tree is never written to.
- Network access limited to package installation.
- Secrets are never injected automatically: if tests require env vars (e.g., `DATABASE_URL`),
  WoOps reports "manual intervention required" and lets the user decide.

## Acceptance criteria

1. After a full sandbox run, `git status` in the original repository is clean.
2. Baseline install succeeds for all frozen-matrix scenarios' fromVersions.
3. Command runner returns structured results (exit code, truncated output) for pass and fail cases.
4. Sandbox teardown removes all temporary artifacts.

## Out of scope

Parallel multi-scenario sandboxes, remote/cloud execution, Windows-container parity guarantees
(demo runs on the presenter's machine).