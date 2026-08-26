# AI Workflow Rules

How agents (and humans) build WoOps: workflow, scoping, ownership, and source rules.

> **Post-pivot.** The agent is now the source of truth for execution (sandbox, code
> editing, retry, PR). The rules below treat the agent as a first-class builder; the
> deterministic layer only validates, retrieves, and parses.

## Before any task

1. Read the context files listed in `AGENTS.md` (overview → architecture → contracts →
   standards → this file → implementation rules → progress tracker → packages-and-setup
   → the relevant `feature-spec/*.md`).
2. Check `context/progress-tracker.md` for current phase and open items.
3. Never redesign the project from scratch. Never skip phases. Never jump ahead to the
   agent.

## Build workflow

- Work **one phase at a time**, in the order defined in `implementation-rules.md`.
- Each phase ends with: working code/notebook + updated progress tracker + a short
  "what to test next" note.
- Prefer the smallest end-to-end slice that demonstrates the phase over deep work on one
  component.
- Do not introduce a technology unless a stated problem requires it (see non-goals in
  `project-overview.md`). **Add to `context/packages-and-setup.md` when you do.**

## Scoping rules

- If a change alters architecture, scope, or standards → update the relevant context
  file **first**, then implement.
- Do not modify the frozen experimental matrix (packages/versions) under any circumstances.
- Do not replace deterministic logic with ML, and do not call deterministic logic "ML".
  The risk score is a transparent formula; say so in every demo and document.
- Custom static analysis (AST/LibCST/Pyright) is forbidden until a real scenario
  demonstrates that Ruff + pytest + coverage cannot provide required evidence.
- **Do not hand-roll a GitHub REST client.** Use the official GitHub MCP server
  (preferred) or `langchain_community.tools.github.GitHubAPIWrapper` (fallback).
- **Do not hand-roll a state machine for the agent.** Use LangGraph's `StateGraph`.
- **Do not write validators by hand.** Use Pydantic v2 `Field` / `field_validator` /
  `model_validator`.
- **Do not hand-roll config loading.** Use `pydantic_settings.BaseSettings`.

## Source rules (evidence integrity)

Priority order for dependency evidence:
1. Official migration/upgrade guides, docs, changelogs, release notes, security advisories.
2. Official repository artifacts (`CHANGELOG.md`, `CHANGES.rst`, GitHub releases).
3. Other authoritative sources only when official ones lack the information — preserve
   the actual URL.

Hard rules:
- Every log carries `description, source, sourceUrl, type, version`.
- Never invent a changelog entry, CVE, migration instruction, source URL, or version
  assignment.
- If information cannot be verified → omit it rather than guess.
- No post-target-release information may enter the dataset.

## Branch creation rule (frozen, applies to all agent-created work)

> **Every branch the agent creates must match the conventional pattern
> `{type}/{branch-name}`.**

| `type`     | Used for                                                |
|------------|---------------------------------------------------------|
| `fix/`     | Bug fix produced by an upgrade patch                    |
| `feat/`    | New feature unlocked by an upgrade                      |
| `chore/`   | Pure dependency bump with no semantic code change       |
| `refactor/`| Code reorganization required by an upgrade              |
| `docs/`    | Documentation-only upgrade companion                    |
| `test/`    | Test-only companion change                              |
| `ci/`      | CI / tooling companion change                           |

The **agent decides the `type`** based on the planned diff scope — this is *not* a
template. The `BranchName` Pydantic type in `schemas/pr.py` enforces the regex
`^(fix|feat|chore|refactor|docs|test|ci)/[a-z0-9._-]+$`; validation runs **before**
any GitHub MCP call, so the repo never gets a `random-name` branch.

## LLM usage rules

- LLM extracts/classifies unstructured text (changelogs, failures) into structured output.
- LLM **never decides**: priority score, group, feasibility status, or verification
  pass/fail.
- LLM **never fabricates** branch names, file contents, commit messages, PR bodies, or
  API responses. Anything the LLM "produces" must be the output of a tool call against
  the live system, validated by a Pydantic model, before it is acted on.
- Deterministic retrieval first ("static-context RAG"): filter the frozen JSON by
  package + `(from, to]` interval before building any prompt. No vector DB in the PoC.
- Minimize LLM calls and token usage; send the compact Upgrade Context, never whole
  files/repo.
- **LangGraph nodes are small and typed.** The LLM call inside a node is a single
  `await llm.ainvoke(messages)` against a Jinja-rendered prompt. Reasoning that can
  be expressed as a 3-line edge function goes in `agent/edges.py`, not in the prompt.

## Anti-hallucination guarantees (frozen)

The whole point of the architecture pivot is to make hallucination **structurally
impossible** in the parts that matter:

1. **Branch names** — generated by the LLM, but validated by `BranchName` regex before
   any MCP call. Failure → retry, not commit.
2. **File contents** — the agent reads files via the `read_file` tool, never guesses.
   The `edit_file` tool takes a `before` snippet (asserted by the tool) so the agent
   cannot edit a phantom location.
3. **PR contents** — the body is composed by the LLM from the `UpgradeContext` +
   `VerificationResult` + agent trace, but `PRPayload.body_markdown` is validated by
   Pydantic to contain every required section header. Failure → retry.
4. **Tool outputs** — every tool returns a Pydantic model with a fixed schema. The
   LLM cannot invent new fields; the type system rejects them.
5. **Verification verdict** — the LLM never sees the test runner; it consumes
   `VerificationResult.status` which is set by the deterministic parser from real
   exit codes.
6. **Secrets** — never appear in tool inputs, prompts, or traces. The redaction layer
   scrubs `*_TOKEN`, `*_KEY`, `*_SECRET` substrings before any string is logged.
7. **GitHub operations** — performed by the official GitHub MCP server, the same tool
   surface human coding agents use. The LLM cannot bypass it; it must call the tool.

## Tooling policy (frozen — "prefer ready-made")

When implementing a feature, follow this decision tree:

1. **Official library / MCP server exists?** Use it. Examples: GitHub MCP, LangGraph,
   Pydantic, Ruff, uv, pytest, coverage.py.
2. **LangChain / LangGraph integration exists?** Use it. Examples: `init_chat_model`,
   `langchain_community.tools.github.*`.
3. **Neither?** Write the smallest wrapper in `woops/src/tools/` with a Pydantic IO
   contract. If it's > 50 lines, go back to step 1.

Any new dependency must be added to `pyproject.toml` via `uv add <package>` and noted
in `context/packages-and-setup.md` with a one-line justification.

## Ownership

Every module has one named owner who can explain it live during evaluation
(Phase 2 ownership check). Record ownership in `progress-tracker.md` as modules land.
The agent (LangGraph) is itself a module — its owner can trace any node decision in the
trace log and explain the prompt / tool that produced it.

## After every meaningful change

1. Update `context/progress-tracker.md` (phase status, decisions, open items).
2. Run/execute whatever was built to verify it works — do not assume success from
   missing output.
3. Note explicitly what to test next and what the next implementation step is.
4. If a new dependency was added, update `context/packages-and-setup.md`.
5. If a context file was edited, re-grep the other context files for the same term to
   catch stale references (e.g., "deterministic sandbox" → "agent-orchestrated sandbox").
