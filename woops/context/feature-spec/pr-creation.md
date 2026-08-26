# Feature Spec — PR Creation (agent-driven via GitHub MCP)

Phase 14. The PR Author node in the LangGraph spectral graph. The agent authors the
PR by calling the official GitHub MCP server — no hand-rolled REST client, no
fabricated branches, no fabricated PR bodies.

> **Post-pivot.** PR creation is the **last node** in the spectral graph. The agent
> composes a `PRPayload` (typed, validated), calls `mcp__github__create_pull_request`,
> and surfaces the URL. The branch was already created by the Brancher node earlier
> in the graph; the commit was made by the Fixer node as it applied patches. This
> spec covers the **PR Author node** specifically.

## Purpose

After a verified sandbox run, create a Pull Request whose body contains the full
evidence trail. The branch name, the body structure, the recommendation, and the
evidence links are all typed; Pydantic validation runs **before** the GitHub MCP
call so the repo never gets a malformed PR.

## User story

As a developer, I get a ready-to-review PR on a `{type}/{branch-name}` branch that
explains what changed, why it's safe, and shows the verification evidence — so
review time drops.

## Inputs

- A `VerificationResult` with `status == "pass"` (otherwise the run terminates with
  `NEEDS WORK` and no PR is offered — see `verification-loop.md`).
- All accumulated context: dependency metadata, evidence logs, analysis results,
  sandbox results, agent fixes, verification result, run trace.
- A GitHub token in `Settings.github_token` (used by the GitHub MCP tool, never
  passed to the LLM).
- The validated `BranchName` already on `WoOpsState.branch_name` (set by Brancher).
- The `WOOPS_DEFAULT_BRANCH` from `Settings` (the PR's base branch).

## Outputs

- A `PRPayload` (`schemas/pr.py`) — the typed, validated representation of the PR.
- A successful `mcp__github__create_pull_request` call whose response is recorded
  as a `GitHubMCPCallRecord` in `WoOpsState.trace`.
- A PR URL surfaced to the Streamlit UI (via `WoOpsState.pr_url`).
- The `RunSummary` persisted to `outputs/agent_runs/<upgrade_id>.json`.

## Behavior (frozen)

The PR Author node (an async function in `src/agent/nodes/pr_author.py`) executes
the following sequence:

1. **Compose `PRPayload`.** The agent fills a typed `PRPayload` from
   `UpgradeContext` + `VerificationResult` + agent trace. Required sections of
   `body_markdown` (see `data-contracts.md` §6):
   - `## Dependency Upgrade`
   - `## Analysis`
   - `## Sandbox`
   - `## AI fixes applied`
   - `## Verification`
   - `## Recommendation`
   - `## Evidence`

2. **Validate `PRPayload`.** Pydantic runs the body-section validator. If any
   section is missing, the node returns a `ValidationError` to the trace and
   retries up to `WOOPS_RETRY_BUDGET` (decrementing). On exhaustion, the run
   terminates with `status="failed"` and a clear error.

3. **Validate `BranchName`.** The branch name is already on `WoOpsState.branch_name`
   and was validated at Brancher time. The PR Author re-validates (defense in
   depth) and aborts on failure.

4. **Call the GitHub MCP tool.** `mcp__github__create_pull_request` with
   `owner`, `repo`, `head=<branch_name>`, `base=<WOOPS_DEFAULT_BRANCH>`,
   `title`, `body=body_markdown`. The call is recorded as a
   `GitHubMCPCallRecord` with arguments sanitized (no tokens, no secrets).

5. **Update state.** Return `{pr_payload, pr_url, status: "done"}` in the state
   delta and append the `GitHubMCPCallRecord` to `WoOpsState.trace`.

6. **UI handoff.** The Streamlit UI reads `WoOpsState.pr_url` and renders the PR
   card (see `ui-context.md` screen 7).

## PR body structure (frozen template, content composed by agent)

The agent writes the prose; Pydantic enforces the section headers. Example body:

```markdown
## Dependency Upgrade
Group: A · Risk Score: 82
Changes: pydantic 1.10.26 → 2.13.4
Rationale: Major version jump; 5 breaking changes; 2 migration guides; 3 deprecations.

## Analysis
Affected APIs: `BaseModel.Config`, `@validator`, `parse_obj`, `dict()`
Call sites: 14 (8 in src/, 6 in tests/)
Coverage: 92% of affected modules

## Sandbox
Build: passed
Tests: 47 passed / 0 failed
Duration: 12.3s
Worktree: /tmp/woops/repo-1.wt
Branch: fix/pydantic-2-upgrade (off main)

## AI fixes applied
- src/api/schemas.py: replaced `class Config` with `model_config = ConfigDict(...)`
  (pydantic v2 migration).
- src/api/validators.py: replaced `@validator` with `@field_validator`.
- tests/conftest.py: replaced `parse_obj` with `model_validate`.

## Verification
Status: PASS (deterministic)
Ruff new findings: 0
Tests before: 45 passed / 2 pre-existing failures
Tests after: 47 passed / 0 new failures
Diff scope: OK (only intended files changed)

## Recommendation
READY FOR REVIEW

## Evidence
- pydantic v2 migration guide: https://docs.pydantic.dev/latest/migration/
- ruff findings (raw): outputs/agent_runs/<id>/ruff.json
- pytest results (raw): outputs/agent_runs/<id>/pytest.json
- run trace: outputs/agent_runs/<id>/trace.json
```

## Tool surface (frozen)

- **Input:** `mcp__github__create_pull_request(owner, repo, head, base, title, body)`.
- **Fallback (if MCP unavailable):** `langchain_community.tools.github.GitHubAPIWrapper`
  with the equivalent method.
- **Never:** a hand-rolled `httpx` / `requests` GitHub client.

## Boundaries (frozen)

| Rule | Enforcement |
|---|---|
| `VerificationResult.status == "pass"` | PR Author returns early with `status="needs_work"` if not |
| `PRPayload` validates | Pydantic `body_markdown` section validator; missing → retry |
| `BranchName` validates | Re-validated before the GitHub MCP call |
| No secrets in PR body | The redaction layer scrubs `*_TOKEN` / `*_KEY` / `*_SECRET` before write |
| Never auto-merge | The PR is opened; the user reviews and merges |
| Failed verification blocks PR | No PR is offered; the UI shows a `NEEDS WORK` report |
| No hand-rolled GitHub client | The agent calls the MCP server (or `langchain_community` fallback) |
| No business logic in `schemas/pr.py` | `PRPayload` is a pure Pydantic model; the body is the agent's prose, the schema checks the structure |

## Anti-hallucination guarantees

- The LLM cannot fabricate the PR body structure — Pydantic rejects missing
  sections.
- The LLM cannot create a PR on the default branch — the `head` parameter is the
  already-validated `BranchName`, never the default branch.
- The LLM cannot include secrets in the body — the redaction layer scrubs before
  write.
- The LLM cannot skip verification — the PR Author early-returns on `status != "pass"`.
- The LLM cannot create a PR without a `READY FOR REVIEW` recommendation — the
  `recommendation` field is a `Literal["READY_FOR_REVIEW","NEEDS_WORK"]` and is
  derived from the typed `VerificationResult`, not generated.

## Acceptance criteria

1. PR body contains every section above (`## Dependency Upgrade`, `## Analysis`, ...)
   with real values (no placeholders).
2. Diff between base (`main`) and PR branch contains only intended files.
3. Failed verification demonstrably blocks PR creation (PR Author early-returns).
4. Branch name on the PR matches the `BranchName` regex.
5. The `mcp__github__create_pull_request` call appears in `WoOpsState.trace` with
   its arguments and response.
6. The Streamlit UI renders the PR card with the URL from `WoOpsState.pr_url`.
7. Re-running the same scenario on the same input produces a PR with the same
   branch name and (modulo LLM prose variation) the same body sections.

## Out of scope

- Auto-merge policies.
- Multi-repo batch PRs.
- PR comments / replies automation.
- Hand-rolled GitHub REST client.
- Hand-rolled PR body validator (use Pydantic `field_validator`).
- LLM-as-judge on whether the PR is "good enough" — the LLM composes the prose;
  the schema checks the structure; the user reviews the substance.

## See also

- `data-contracts.md` §6 — `PRPayload`, `BranchName`, and sub-model schemas.
- `multi-agent-graph.md` — the PR Author node in context.
- `github-integration.md` — how the GitHub token reaches the MCP server.
- `config-and-secrets.md` — how `Settings.github_token` is loaded.
- `agent-upgrade-fixer.md` — the agent's overall responsibilities.
