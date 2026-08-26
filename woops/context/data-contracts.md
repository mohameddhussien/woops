# Data Contracts

Canonical shapes for all data crossing module boundaries. Implement these as Pydantic models in
`woops/src/` when the consuming modules are built; this document is the source of truth for fields,
types, and semantics.

## 1. Dependency evidence dataset (`data/woops_dependency_logs.json`)

Frozen input. Root object:

```json
{ "repositories": [ { "repository": "repo-1", "packages": [ ... ] } ] }
```

### PackageRecord

| Field | Type | Rules |
|---|---|---|
| `name` | str | one of: pydantic, django, flask, numpy, pandas, sqlalchemy |
| `fromVersion` | str | frozen matrix baseline (installed version) |
| `toVersion` | str | frozen matrix target |
| `logs` | list[LogEntry] | changes introduced in `(fromVersion, toVersion]` |

### LogEntry

| Field | Type | Rules |
|---|---|---|
| `description` | str | concise, factual, understandable without surrounding changelog |
| `source` | str | one of: changelog, release_notes, package_source, security_advisory, commit_msg, docs |
| `sourceUrl` | str | real URL or empty string if unavailable — never fabricated |
| `type` | LogType | exactly one allowed value |
| `version` | str | release that introduced the change; within `(fromVersion, toVersion]` |

### LogType (allowed values)

```
breaking_change | security issue | deprecation | guide | fix | feature | other
```

Classification priority when ambiguous:
`security issue → breaking_change → deprecation → guide → other`, and `fix → feature → other`.
`guide` is reserved for migration/upgrade guidance from docs. Distinct contextual duplicates
(changelog fact + migration-guide instruction) are kept as separate logs intentionally.

## 2. Scoring contracts (`src/risk_rules.py`)

### VersionJump (classification)

`major | minor | patch` — derived from the semver boundary crossed between `fromVersion` and
`toVersion`.

### RiskScore

| Field | Type | Semantics |
|---|---|---|
| `package` | str | package name |
| `repository` | str | repo-1 / repo-2 / repo-3 |
| `from_version` / `to_version` | str | scenario identity |
| `version_jump` | VersionJump | major/minor/patch |
| `counts` | dict[LogType→int] | evidence counts per type after interval filtering + type mapping |
| `component_scores` | dict[str→int] | version_risk, breaking_risk, security_risk, deprecation_risk, guide_risk, other_risk |
| `score` | int | sum clamped to 0–100 |
| `group` | str | A (≥60), B (30–59), C (<30) |
| `reasons` | list[str] | human-readable WHY strings, one per contributing component |
| `ruleset` | str | e.g. `risk-scoring-v1.0` — stamped on every output row |

Dataset types `fix` and `feature` map conservatively to `other` (`LOG_TYPE_MAP`). Version intervals
are treated as half-open `(from, to]`.

## 3. Upgrade Context package (agent input)

The compact evidence bundle handed to the agent. Never the whole repository.

```json
{
  "upgrade":        { "dependency": "...", "from": "...", "to": "..." },
  "risk":           { "score": 0, "group": "A", "reasons": [] },
  "dependency_evidence":   [],
  "application_evidence":  [],
  "static_evidence":       [],
  "runtime_evidence":      [],
  "historical_evidence":   [],
  "relevant_files":        [],
  "relevant_tests":        [],
  "constraints":           []
}
```

Each evidence item keeps `{description, source, sourceUrl, type, version}` provenance.

## 4. Analysis runner outputs

### RuffDiffFinding

`file, line, column, rule, message, severity, fixability, phase(baseline|upgraded)` — WoOps reports
**new findings = upgraded − baseline**, retaining exact diagnostics.

### TestRunResult

`passed, failed, errors, skipped, duration_s, failures[]` where each failure carries test id +
traceback excerpt.

### VerificationResult

`status(pass|fail), ruff_new_findings, tests_before, tests_after, diff_scope_ok, intended_files_changed`
— produced only by deterministic code; the agent never writes its own verdict.

## 5. PR payload

```
group, dependency_changes[], analysis(affected_apis, call_sites, coverage),
sandbox(build_passed, tests_passed, failures), ai_fixes_applied[],
verification_result, recommendation("READY FOR REVIEW" | "NEEDS WORK")
```

## Contract rules

1. Frozen dataset fields are immutable; new consumers adapt to them.
2. Every externally sourced value carries named provenance.
3. Scores and statuses are plain serializable types (CSV/JSON friendly).
4. Unknown/unavailable data is represented explicitly (`unknown`, empty list) — never invented.