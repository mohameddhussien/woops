# Architecture Context

Notebook-first module structure, boundaries, and invariants for the WoOps PoC.

## End-to-end pipeline

```
GitHub Repository
      |
1. DISCOVER   dependencies + versions + changelogs          (deterministic)
2. ANALYZE    changes + usage + relationships + coverage     (deterministic + LLM extraction)
3. PRIORITIZE group packages, rank upgrade groups            (deterministic)
4. SANDBOX    isolated install -> test -> diagnose -> fix    (deterministic infra)
5. AGENT      inspect -> plan -> modify -> re-check loop     (AI, constrained tools)
6. VERIFY     ruff + pytest + diff comparison                (deterministic)
7. PR         commit changes + evidence + explanation        (deterministic)
```

## Conceptual architecture (frozen)

```
Dependency Upgrade Candidate
        ↓
Dependency Intelligence
  ├── Package Metadata
  ├── Dependency Graph
  ├── Release Notes
  ├── Migration Guides
  ├── GitHub Changes
  └── Security Advisories
        ↓
Upgrade Groups → Risk / Priority → explainable WHY
        ↓ (user starts analysis)
Sandbox → Install Target Versions
        ↓
Context Collection
  Ruff · pytest · coverage.py · runtime errors · git history ·
  source/tests · dependency metadata · migration evidence
        ↓
Upgrade Context (compact evidence package)
        ↓
Agent: Inspect → Plan → Modify → Run Ruff/pytest → Verification
        ↓ pass? ── no → agent loop / yes → Review Changes → User creates PR
```

## Module structure (`woops/src/`)

One responsibility per module. The notebook orchestrates; modules compute.

| Module | Responsibility | Status |
|---|---|---|
| `risk_rules.py` | Single source of truth: weights, caps, thresholds, type mapping, version classification, explainable scoring | ✅ exists |
| `evidence_retrieval.py` | Filter dataset logs by package + `(from, to]` version interval; prioritize breaking/security/deprecation/guide | planned |
| `context_builder.py` | Assemble the Upgrade Context package (dependency + application + verification evidence) | planned |
| `sandbox.py` | Isolated environment: clone/worktree/venv, install targets, run commands, capture output | planned |
| `analysis_runners.py` | Ruff (baseline vs upgraded diff), pytest, coverage.py wrappers with machine-readable output | planned |
| `upgrade_agent.py` | Constrained LLM agent loop with fixed tool set | planned |
| `verification.py` | Deterministic pass/fail: exit codes, before/after diff, scope check | planned |
| `github_client.py` | OAuth, repo selection, manifest fetch, PR creation | planned |

Rule: **never duplicate scoring logic** — notebook and Streamlit app both import from `risk_rules.py`.

## AI / non-AI split (frozen decision table)

| Component | AI? | Approach |
|---|---|---|
| GitHub integration | No | GitHub API/App |
| Dependency detection | No | Package manager manifests |
| Latest versions | No | Registry APIs |
| Dependency graph | No | pipdeptree / lock files / metadata |
| Changelog extraction & classification | Yes | LLM structured output (already done offline → frozen dataset) |
| API usage detection | No | Ruff first; custom detectors only on demonstrated gap |
| Test execution / coverage | No | pytest / coverage.py |
| Priority score & grouping | No | Deterministic formula (`risk_rules.py`) |
| Sandbox | No | Docker / worktree / venv — infrastructure, not an agent |
| Failure diagnosis & code repair | Yes | LLM agent with constrained tools |
| Verification | No | Actual test execution decides |
| PR creation | No | GitHub API |

## Evidence hierarchy

Evidence answers different questions; never treat one source as universal truth.

| Evidence | Answers |
|---|---|
| Dependency metadata | What is installed? |
| Release notes | What maintainers say changed |
| Migration guide | How consumers should adapt |
| Git diff | What implementation changed |
| Ruff diagnostics | What static issues are observable |
| Tests | What behavior currently fails |
| Coverage | Which affected code is exercised |
| Runtime traces | What actually breaks |
| Git history | Why code looks the way it does |

Strength ordering (indicative): runtime failure > test failure > static diagnostic >
dependency API evidence > migration docs > release notes > commit/PR > heuristic match.

## Upgrade Risk vs Application Impact (two separate numbers)

- **Upgrade Risk** (0–100): how concerning is this upgrade in general? Available pre-sandbox.
- **Application Impact**: how much evidence that *this* application is affected?
  `UNKNOWN` before sandbox → `HIGH` after context collection → `CONFIRMED` after sandbox
  verification (e.g., "7 tests failing").

Never conflate the two in UI or scoring.

## Invariants (non-negotiable)

1. Frozen experimental matrix — packages and versions never change.
2. Risk score is deterministic, explainable, and lives only in `risk_rules.py`.
3. The LLM extracts/classifies evidence but is **never** the final authority for priority,
   feasibility, or verification. Test runners decide.
4. Every piece of dependency evidence carries source + sourceUrl provenance. No hallucinated logs.
5. The sandbox is deterministic execution infrastructure, not an agent.
6. The original repository is never modified during analysis; all changes happen in a sandbox.
7. The agent receives a compact **Upgrade Context**, never the entire repository.
8. Agent tool set is fixed and restricted: read/search/patch/test/inspect/diff — no arbitrary
   shell, no network access beyond package install, no secrets exposure.
9. Static analysis (Ruff) runs twice — baseline vs upgraded — and WoOps reports the *diff* of findings.
10. Missing or unverifiable information is reported as unknown, not guessed.