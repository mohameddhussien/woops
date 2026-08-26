# Feature Spec — GitHub Integration (UI OAuth + Agent MCP)

Phase 8. Two distinct surfaces, both critical:

- **UI surface (Streamlit):** GitHub OAuth so the user can log in, list repositories,
  and pick one. Deterministic. Token held in `st.session_state` only.
- **Agent surface (LangGraph):** the **official GitHub MCP server** so the agent
  can create branches, read / write files, and open PRs through the same tool
  surface human coding agents use. Anti-hallucination by construction.

> **Post-pivot.** The agent **never** uses the UI OAuth token; the MCP client is
  configured with the same `Settings.github_token` but the token is injected via
  the MCP server's stdio / HTTP transport, never via the LLM. Two distinct entry
  points, one typed config.

## Purpose

- **UI:** let the user authenticate with GitHub, list their repositories, select
  one, and pass that selection to the agent.
- **Agent:** let the LangGraph nodes call `mcp__github__*` tools to perform
  branch, file, and PR operations against the user's repository using the
  official MCP server.

The two surfaces never share an LLM-visible channel; the OAuth token is for the
UI's HTTP calls; the MCP token is for the agent's tool calls. Both come from the
same `Settings.github_token` field.

## User story (UI)

As a developer, I log in with GitHub and pick the repository I want WoOps to
upgrade. After that, I see a live trace of the agent's actions on that repository
and end up with a verified PR.

## User story (Agent)

As the LangGraph spectral graph, I can call `mcp__github__create_branch`,
`mcp__github__create_or_update_file`, `mcp__github__create_pull_request`, etc. —
all the same tools a human coding agent would use — without ever sending a raw
HTTP request myself.

## Inputs (UI)

- GitHub OAuth App credentials (`GITHUB_OAUTH_CLIENT_ID`,
  `GITHUB_OAUTH_CLIENT_SECRET` in `.env`).
- Requested scopes: `repo` (read for analysis; write only needed at Phase 14 when
  the PR is actually opened).

## Inputs (Agent)

- The official GitHub MCP server is started with `Settings.github_token` injected
  via its stdio or HTTP transport. The token never appears in the LLM context.
- The MCP client (Python) loads tools at graph compile time and binds them to the
  nodes that need them (Brancher, Fixer, PR Author).

## Outputs (UI)

- An authenticated session token in `st.session_state` only.
- A repository list rendered in the UI.
- The selected repository handle passed to the agent's input.

## Outputs (Agent)

- Typed `GitHubMCPCallRecord`s appended to `WoOpsState.trace` for every MCP call.
- Created branches, committed files, and opened PRs — all surfaced via the typed
  `WoOpsState` fields (`branch_name`, `pr_url`, etc.).

## Behavior (frozen)

### UI side (Streamlit)

1. `[ Continue with GitHub ]` button → redirect to GitHub OAuth.
2. OAuth callback → exchange code for token → store in `st.session_state` (never
   persist, never log, never send to the LLM).
3. `GET /user/repos?per_page=100` → list.
4. User selects a repo → fetch default branch and manifest files for the next
   phase.

### Agent side (LangGraph)

1. The graph is compiled with the GitHub MCP tools bound to the Brancher, Fixer,
   and PR Author nodes.
2. The MCP server is launched as a subprocess (stdio) or HTTP service before the
   graph starts. The token is in the MCP server's env, not the LLM's context.
3. Each MCP call is wrapped in `utils/github_mcp.py::call()` which:
   - Sanitizes arguments (redacts secrets).
   - Captures the response and converts it to a typed `GitHubMCPCallRecord`.
   - Appends to `WoOpsState.trace`.
4. Brancher calls `mcp__github__create_branch(owner, repo, new_branch, from_branch)`.
5. Fixer calls `mcp__github__create_or_update_file(owner, repo, path, content, branch, message)`
   for every file it modifies.
6. PR Author calls `mcp__github__create_pull_request(owner, repo, head, base, title, body)`.

### Fallback (if MCP unreachable)

If the official GitHub MCP server is not available in the demo environment, the
agent uses `langchain_community.tools.github.GitHubAPIWrapper`. The wrapper exposes
similar methods (`create_file`, `create_pull_request`, ...) and is registered the
same way. The `GitHubMCPCallRecord` schema and the redaction layer are unchanged.

## Boundaries (frozen)

| Rule | Enforcement |
|---|---|
| UI token is in `st.session_state` only | Never written to disk, never logged, never sent to the LLM |
| Agent token is in the MCP server's env, not in LLM context | The `Settings.github_token` is read at MCP server startup only |
| Agent uses MCP tools, not raw HTTP | No `httpx` / `requests` calls in `src/agent/` or `src/tools/` |
| Branch names match `{type}/{branch-name}` | `BranchName` Pydantic validation before any MCP call |
| All MCP calls are recorded | `utils/github_mcp.py::call()` always appends to `WoOpsState.trace` |
| Secrets are redacted in trace | The redaction layer scrubs `*_TOKEN` / `*_KEY` / `*_SECRET` substrings |
| UI is read-only until PR creation | The OAuth scope starts at `repo`; write scope is requested only when the PR is actually opened |

## Anti-hallucination guarantees

- The agent cannot call GitHub except through the registered MCP tools.
- The agent cannot fabricate a branch name, file content, or PR body — all are
  validated before the MCP call.
- The agent cannot include the token in any tool call or trace.
- The agent cannot open a PR without a `READY FOR REVIEW` recommendation — the
  PR Author node early-returns otherwise.
- The agent cannot bypass the trace — every MCP call goes through
  `utils/github_mcp.py::call()`.

## Acceptance criteria

1. UI OAuth round-trip completes and the repository list renders in Streamlit.
2. Demo mode (no OAuth) works with a local / fixture repository so the demo never
   depends on network availability during judging.
3. The OAuth token does not appear in any prompt, trace, log output, or PR body.
4. Every `mcp__github__*` call by the agent is recorded in `WoOpsState.trace`.
5. The Brancher, Fixer, and PR Author nodes refuse to call any GitHub tool
   outside the registered set (verified by a negative test).
6. A non-conforming branch name is rejected before any MCP call.
7. If the MCP server is unreachable, the fallback (`langchain_community`) is used
   transparently; no code changes required in the nodes.

## Out of scope

- Hand-rolled GitHub REST client (use MCP, fall back to `langchain_community`).
- Webhooks.
- GitHub Actions integration.
- Organization-level installation.
- Multi-account switching.
- Token persistence across Streamlit sessions (re-auth every time).

## See also

- `data-contracts.md` §4, §6 — `GitHubMCPCallRecord`, `BranchName`, `PRPayload`.
- `config-and-secrets.md` — how `Settings.github_token` is loaded.
- `multi-agent-graph.md` — where the MCP tools are bound in the graph.
- `pr-creation.md` — the PR Author's use of `mcp__github__create_pull_request`.
- `code-standards.md` — the "prefer ready-made" rule that mandates MCP.
