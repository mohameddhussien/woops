# Feature Spec — Context Collection

Phase 9. Gather repository-side evidence inside the sandbox.

## Purpose

Run deterministic analysis tools against the sandboxed repository (baseline and upgraded) and
collect structured evidence that feeds the Upgrade Context package.

## User story

As the system, before asking an agent to touch code, I collect concrete evidence: what static
issues appear, which tests fail, what actually breaks at runtime, and why this code looks the
way it does.

## Inputs

- Sandbox handle (from sandbox-execution).
- Target dependency versions.
- Dependency-specific Ruff rule selection where available (e.g., pandas → `PD*`, numpy → `NPY*`,
  pyupgrade → `UP*`) merged with a WoOps analysis profile — never mutating the project's own
  Ruff config.

## Outputs (structured, per phase = baseline | upgraded)

- **Ruff findings**: file, line, column, rule, message, severity, fixability → diffed into
  new-findings set.
- **pytest results**: passed/failed/errors/skipped + tracebacks per failure.
- **coverage.py**: which affected modules/call sites are exercised by tests.
- **Runtime errors**: import errors, startup failures, captured exceptions.
- **Git history**: blame/excerpts for relevant files (existing workarounds like
  `# workaround for pandas < 2.1` are high-value signals).
- **Source/tests excerpts**: only files implicated by dependency evidence.

## Behavior

1. Baseline pass: run Ruff + pytest + coverage on fromVersions; snapshot results.
2. Upgrade: install target versions in sandbox.
3. Upgraded pass: re-run identical tooling; capture results + runtime errors.
4. Compute diffs: new Ruff findings, new test failures, coverage gaps over affected code.
5. Emit evidence items conforming to data-contracts.md §4.

## Boundaries

- All runners are deterministic wrappers around real tools; no LLM interpretation here.
- No custom AST/LibCST/Pyright infrastructure. If dependency evidence names an API that Ruff
  cannot see being used, record the gap — a targeted detector may be added later only with a
  demonstrated need.
- Output size bounded: truncate tracebacks/output to configured limits, keeping failure heads.

## Acceptance criteria

1. Running collection twice on an unchanged sandbox yields identical evidence.
2. Ruff diff correctly attributes findings to baseline vs upgraded phases.
3. Coverage output maps affected files → covered/uncovered status.
4. A repo with no tests still yields valid (empty-but-explicit) test/coverage evidence.

## Out of scope

Type checking, performance benchmarking, multi-language analysis.