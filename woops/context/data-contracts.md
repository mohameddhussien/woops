# Data Contracts

Canonical shapes for all data crossing module boundaries. **Implemented as Pydantic v2 models
in `woops/src/schemas/`** — these schemas are the single source of truth for field names,
types, and validation rules. Business logic that *uses* the data lives elsewhere (`risk_rules.py`,
`context_builder.py`, `agent/`). This split is enforced by the directory layout described in
`architecture-context.md`.

> **Rule of separation.** A `schemas/*.py` file may import Pydantic and nothing else.
> If a function in `schemas/` needs an `if/else`, it belongs in a different module.
> This keeps the IO boundary trivial to test and to swap.

---

## 1. Dependency evidence dataset (`data/woops_dependency_logs.json`)

Frozen input. Schema: `schemas/dataset.py::DependencyDataset`.

```json
{ "repositories": [ { "repository": "repo-1", "packages": [ ... ] } ] }
```

### `LogEntry` (`schemas/dataset.py`)

| Field | Type | Pydantic rule | Notes |
|---|---|---|---|
| `description` | `str` | `min_length=1` | concise, factual, understandable without surrounding changelog |
| `source` | `Literal["changelog","release_notes","package_source","security_advisory","commit_msg","docs"]` | strict | the only allowed values |
| `sourceUrl` | `HttpUrl \| ""` | empty string allowed, never `None` | real URL or `""` if unavailable — never fabricated |
| `type` | `LogType` | `Literal[...]` | exactly one allowed value |
| `version` | `str` | parseable by `packaging.version.Version` | release that introduced the change; within `(fromVersion, toVersion]` |

`LogType` is `Literal["breaking_change","security_issue","deprecation","guide","fix","feature","other"]`.
Note: the **dataset** uses the `LogType` literal; the **scoring** layer maps `fix` / `feature`
to `other` via `LOG_TYPE_MAP` in `risk_rules.py`. The mapping is a scoring concern, not a
schema concern — it is **not** baked into `LogEntry`.

### Classification priority when ambiguous
`security_issue → breaking change → deprecation → guide → other`, and `fix → feature → other`.
`guide` is reserved for migration/upgrade guidance from docs. Distinct contextual duplicates
(changelog fact + migration-guide instruction) are kept as separate logs intentionally.

### `PackageRecord` (`schemas/dataset.py`)

| Field | Type | Pydantic rule |
|---|---|---|
| `name` | `str` | `Literal["pydantic","django","flask","numpy","pandas","sqlalchemy"]` |
| `fromVersion` | `str` | parseable Version, equals matrix baseline |
| `toVersion` | `str` | parseable Version, equals matrix target |
| `logs` | `list[LogEntry]` | non-empty for the frozen dataset |

### `RepositoryBlock` (`schemas/dataset.py`)

| Field | Type | Rule |
|---|---|---|
| `repository` | `Literal["repo-1","repo-2","repo-3"]` | strict |
| `packages` | `list[PackageRecord]` | length 6 for the frozen matrix |

### Loading

Use `DependencyDataset.model_validate_json(path.read_text())` at the IO boundary.
Pydantic v2 will reject malformed entries with a precise error path. Never
`json.loads` + dict access — the whole point of the schema is the validation.

---

## 2. Scoring contracts (`src/risk_rules.py`)

### `VersionJump` (classification)

`Literal["major","minor","patch"]` — derived from the semver boundary crossed between
`fromVersion` and `toVersion` (function: `risk_rules.upgrade_type`).

### `ScoreResult` (frozen dataclass; not a Pydantic model — pure logic)

| Field | Type | Semantics |
|---|---|---|
| `repository` | `str` | `repo-1` / `repo-2` / `repo-3` |
| `package` | `str` | package name |
| `current_version` / `target_version` | `str` | scenario identity |
| `upgrade_kind` | `VersionJump` | major/minor/patch |
| `counts` | `ScenarioCounts` | per-type counts after interval filtering + type mapping |
| `version_risk` | `int` | version-jump contribution |
| `component_risk` | `dict[LogType,int]` | per-type capped contributions |
| `total_score` | `int` | sum clamped to 0–100 |
| `raw_total` | `int` | pre-clamp sum |
| `group` | `Literal["A","B","C"]` | A (≥60), B (30–59), C (<30) |
| `reasons` | `list[str]` | human-readable WHY strings |
| `ruleset_version` | `str` | e.g. `risk-scoring-v1.0` |

**Why a dataclass, not a Pydantic model:** `ScoreResult` is the output of *pure logic*. It
has no IO validation job, no JSON round-trip requirement (CSV instead), and stays a
lightweight frozen record. Pydantic models are reserved for the **IO boundary** by the
separation rule.

### `RiskScoreRow` (`schemas/dataset.py`) — CSV row

The CSV variant is a Pydantic model so `outputs/risk_scores.csv` can be regenerated
deterministically from a list of `RiskScoreRow.model_validate(...)` calls.

| Field | Type |
|---|---|
| `repository` | `str` |
| `package` | `str` |
| `from_version` / `to_version` | `str` |
| `version_jump` | `VersionJump` |
| `score` | `int` |
| `group` | `Literal["A","B","C"]` |
| `counts` | `dict[str,int]` (serialized JSON) |
| `component_scores` | `dict[str,int]` (serialized JSON) |
| `reasons` | `str` (joined with `; `) |
| `ruleset` | `str` |

---

## 3. Upgrade Context package (agent input)

The compact evidence bundle handed to the agent. **Never the whole repository.**
Schema: `schemas/upgrade_context.py::UpgradeContext`. The Pydantic model is what the
agent sees; `context_builder.py` is responsible for filling it from deterministic sources.

```python
class UpgradeContext(BaseModel):
    upgrade: UpgradeSpec                         # dependency + version
    risk: RiskSummary                            # score + group + reasons
    dependency_evidence: list[LogEntry]          # filtered by (from, to]
    application_evidence: list[EvidenceItem]     # ruff, runtime, etc.
    static_evidence: list[EvidenceItem]
    runtime_evidence: list[EvidenceItem]
    historical_evidence: list[EvidenceItem]
    relevant_files: list[RelevantFile]           # path + reason + excerpt
    relevant_tests: list[RelevantTest]
    constraints: list[str]                       # e.g. "Do not modify generated/*"
```

| Sub-model | Fields |
|---|---|
| `UpgradeSpec` | `package: PackageLiteral`, `from_version: str`, `to_version: str` |
| `RiskSummary` | `score: int`, `group: GroupLiteral`, `reasons: list[str]`, `ruleset: str` |
| `EvidenceItem` | `description: str`, `source: str`, `source_url: HttpUrl \| ""`, `type: str`, `version: str` (matches `LogEntry` shape) |
| `RelevantFile` | `path: str`, `reason: str`, `excerpt: str` (bounded size) |
| `RelevantTest` | `path: str`, `test_id: str`, `last_status: Literal["passed","failed","error","skipped","unknown"]`, `traceback_excerpt: str` |

All sub-models enforce non-empty strings where applicable. `source_url = ""` is the
explicit "no URL available" marker; `None` is forbidden.

---

## 4. Tool IO contracts (`schemas/tool_io.py`)

Every tool wrapper in `woops/src/tools/` returns a Pydantic model. **No raw dicts cross
the IO boundary.** This is the agent's anti-hallucination guarantee: the LLM sees typed
data, not free-form JSON it could misread.

### `RuffRunResult`

```
file, line, column, rule, message, severity, fixability, phase(baseline|upgraded)
```

WoOps reports **new findings = upgraded − baseline**, retaining exact diagnostics.

### `PytestRunResult`

```
passed, failed, errors, skipped, duration_s, failures[ {test_id, traceback_excerpt} ]
```

`failures` is bounded (configurable truncation) and tracebacks keep their failure head.

### `CoverageRunResult`

```
file, statements, covered, percent, missing_lines[list[int]]
```

### `ToolRunResult` (generic shell wrapper)

```
command: str, exit_code: int, stdout: str, stderr: str, duration_s: float, timed_out: bool
```

Used for `uv`, `git`, and any free-form CLI the agent invokes. Truncation is enforced
by the wrapper, never by the agent.

### `GitHubMCPCallRecord`

Every GitHub MCP call the agent makes is recorded as:

```
tool: str, arguments: dict, response_summary: str, response_id: str | None, timestamp: str
```

`arguments` is sanitized: tokens, secrets, and `.env` values are redacted before logging.
This is the audit trail for "did the agent actually do the work?".

---

## 5. Verification contracts (`schemas/verification.py`)

### `VerificationResult`

```
status(Literal["pass","fail"]), ruff_new_findings, tests_before, tests_after,
diff_scope_ok, intended_files_changed, raw_comparison: dict
```

Produced only by `verification.py` (deterministic parser). **The agent never writes its
own verdict.** The agent receives the typed result and decides the next step.

### `FailureEvidence` (fed back to the agent on `status == "fail"`)

```
new_ruff: list[RuffFinding], new_test_failures: list[TestFailure],
tracebacks: list[str], scope_violations: list[str]
```

The `Decision router` LangGraph edge reads `VerificationResult` and routes to `Fixer`,
`PR Author`, or `NEEDS WORK` based on its fields — but the *routing logic* is a small
edge function, not an LLM call (it would just be reimplementing `if`).

---

## 6. PR payload (`schemas/pr.py`)

```
PRPayload(
  group: Literal["A","B","C"],
  risk_score: int,
  dependency_changes: list[DependencyChange],
  analysis: AnalysisBlock,
  sandbox: SandboxBlock,
  ai_fixes_applied: list[AIFixEntry],
  verification_result: VerificationResult,
  recommendation: Literal["READY_FOR_REVIEW","NEEDS_WORK"],
  branch_name: BranchName,            # typed: matches r"^(fix|feat|chore|refactor|docs|test|ci)/[a-z0-9._-]+$"
  evidence_links: list[HttpUrl],
  body_markdown: str,                 # rendered by the agent, validated by the schema
)
```

`BranchName` is a `StringConstraints` type that rejects anything not matching
`{type}/{branch-name}`. If the agent proposes a non-conforming name, validation fails
**before** the GitHub MCP call — so the repo never gets a `random-name` branch.

### `DependencyChange`

```
package, from_version, to_version, source_url: HttpUrl | ""
```

### `AnalysisBlock`

```
affected_apis: list[str], call_sites: int, coverage_pct: float | None
```

### `SandboxBlock`

```
build_passed: bool, tests_passed: int, tests_failed: int, duration_s: float, failures: list[TestFailure]
```

### `AIFixEntry`

```
file: str, rationale: str, diff: str   # bounded diff excerpt
```

The `body_markdown` is a Pydantic `Field` whose validator ensures the body contains
every required section header (`## Dependency Upgrade`, `## Analysis`, `## Sandbox`,
`## AI fixes applied`, `## Verification`, `## Recommendation`, `## Evidence`). The
agent writes the prose; the schema checks the structure.

---

## 7. Config and secrets (`src/config.py`)

All configuration flows through `pydantic_settings.BaseSettings`. See
`feature-spec/config-and-secrets.md` for the full surface. The schema files in
`woops/src/schemas/config.py` declare the typed config model.

```
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    github_token: str = ""                # empty in repo, user fills in .env
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    langsmith_api_key: str = ""           # optional observability
    woops_default_branch: str = "main"
    woops_retry_budget: int = 3
    woops_max_tool_output_bytes: int = 50_000
    woops_log_level: Literal["DEBUG","INFO","WARNING","ERROR"] = "INFO"
```

`.env` is **never committed** (`.gitignore` rule). The `Settings` class loads with empty
defaults; any required key missing at runtime raises a clear validation error naming the
key. See `context/packages-and-setup.md` for the full list of env vars to set.

---

## 8. LangGraph state (`src/agent/state.py`)

```
class WoOpsState(TypedDict):
    upgrade_id: str
    upgrade_context: UpgradeContext
    plan: list[PlanStep]                  # written by Planner node
    branch_name: BranchName | None         # written by Brancher
    worktree_path: str | None
    iterations: int                       # bounded by retry_budget
    last_verification: VerificationResult | None
    pr_payload: PRPayload | None
    pr_url: HttpUrl | None
    status: Literal["planning","branching","sandboxing","diagnosing",
                    "fixing","verifying","pr_authoring","done","needs_work","failed"]
    trace: list[TraceEntry]               # append-only audit log
```

`PlanStep` is a Pydantic model with `step_id`, `intent`, `target_files`,
`acceptance_signal`. `TraceEntry` carries `node`, `inputs_summary`, `outputs_summary`,
`duration_ms`, `tool_calls: list[GitHubMCPCallRecord]`.

---

## Contract rules (frozen)

1. **Frozen dataset fields are immutable**; new consumers adapt to them.
2. **Every externally sourced value carries named provenance** (source, sourceUrl, version).
3. **Pydantic models live in `schemas/` and contain no business logic** — they validate
   and serialize only. Any function with an `if/else` belongs elsewhere.
4. **Tool wrappers live in `tools/` and return Pydantic models** — no `dict` returns.
5. **Agent never writes its own verdict**; it consumes `VerificationResult` and routes
   through a typed edge function.
6. **Secrets are typed in `Settings` and never appear in tool inputs or traces**.
7. **Branch names are typed** (`BranchName`); invalid names fail validation before any
   GitHub MCP call.
8. **All scores and statuses are plain serializable types** (CSV/JSON friendly).
9. **Unknown/unavailable data is represented explicitly** (`unknown`, empty list, `""`) —
   never invented.
10. **The frozen matrix is data, not config** — it lives in `data/`, not in `Settings`.
