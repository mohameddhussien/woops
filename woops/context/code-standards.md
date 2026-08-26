# Code Standards

Scope: notebook-first Python PoC for WoOps (Dependency Upgrade Intelligence).

> **Post-pivot standards.** With the agent now driving execution, the codebase splits into
> three zones with very different rules: **schemas/** (validation only), **tools/**
> (IO only), and **business logic** (`risk_rules.py`, `context_builder.py`,
> `agent/`). Read this file top-to-bottom before writing any code in any zone.

---

## General

- Keep modules small and responsibility-focused.
- Prefer explicit domain names over generic utility names
  (`risk_rules`, `evidence_retrieval`, `sandbox` — not `utils`, `helpers`).
- Fix root causes instead of layering workarounds.
- Separate calculation logic from I/O and presentation.
- **One job per module**: a `schemas/*.py` file validates; a `tools/*.py` file calls a
  CLI / library; a `risk_rules.py` computes; a `nodes/*.py` orchestrates. Crossing these
  is a code-review red flag.
- Public functions and classes have docstrings.
- Every assumption and externally sourced value has a named version/classification.

## The "prefer ready-made" rule (frozen)

> **Default to existing, battle-tested libraries and frameworks. Do not hand-roll what
> `pydantic`, `langgraph`, `ruff`, `pytest`, `uv`, the GitHub MCP server, or
> `pydantic_settings` already give you.**

Concretely:

- **Pydantic v2** for all IO validation, settings, and config. Do not write a manual
  `__init__` validator when `Field(..., min_length=1)` will do.
- **LangGraph** for the agent graph. Do not write a hand-rolled state machine.
- **GitHub MCP server (official)** for any GitHub operation the agent needs. Do not
  hand-roll a GitHub REST client.
- **Ruff** for static analysis. Do not write a custom AST visitor unless a benchmark
  shows Ruff misses a real signal on the frozen matrix.
- **uv** for env + install. Do not use pip / poetry / pipenv.
- **pytest** for tests, **coverage.py** for coverage. No unittest, no nose.
- **httpx** (or `urllib`) only when a library truly doesn't exist; prefer the official
  client where one exists.
- **Streamlit + Tailwind CDN** for the UI. No npm, no build pipeline.

This rule does not forbid writing code — it forbids *re-inventing* code that the standard
stack already provides. Adding a new dependency requires a one-line justification in
the progress tracker (existing rule; restated for emphasis).

## Determinism & provenance

- Scoring logic lives **only** in `src/risk_rules.py`. Notebooks, the Streamlit app, the
  agent nodes, and tests import from it — never copy-paste weights or thresholds.
- Every constant that encodes a decision (weight, cap, threshold) is a named module-level
  constant, not an inline magic number.
- Every dependency-evidence item keeps `{description, source, sourceUrl, type, version}`.
  Never fabricate URLs, versions, or changelog entries; omit unverifiable information.
- Missing data is represented explicitly (`unknown`, empty list, `""`) — never silently defaulted.

## Pydantic v2 — separation of validation from logic (frozen)

This is the single most important rule in the post-pivot codebase.

- **All Pydantic models live in `woops/src/schemas/`.** Submodules: `dataset.py`,
  `upgrade_context.py`, `tool_io.py`, `verification.py`, `pr.py`, `config.py`.
- **A `schemas/*.py` file may import Pydantic and the `woops` version helpers. Nothing
  else.** No business logic, no `if score > 60: ...` — that lives in `risk_rules.py`.
- **A `tools/*.py` file returns Pydantic models and calls one external thing.** No
  cross-tool composition, no business decisions.
- Business logic that consumes schemas (`risk_rules.py`, `context_builder.py`,
  `agent/nodes/*.py`) imports the schemas and operates on the typed instances. It
  must not redefine fields or do ad-hoc dict parsing.
- **Pydantic `model_validator`s and `field_validator`s are allowed** *inside* `schemas/`
  to enforce structural rules (e.g., `version` parseable; `source_url` is `""` or an
  `HttpUrl`; PR body contains every required section). This is validation, not logic.

### Why this split

- The IO boundary is trivial to test: feed JSON in, assert model out.
- The agent's anti-hallucination guarantee comes from typed tool outputs. If `tools/`
  returned `dict`, the LLM could misread field names; with `PytestRunResult`, the field
  names are part of the type system.
- `risk_rules.py` becomes trivially testable because it operates on validated data.
- The directory layout makes the architecture self-documenting: a new contributor can
  tell what a file does from its path.

## LangGraph agent code (frozen)

- Agent code lives under `woops/src/agent/`:
  ```
  agent/
    state.py          # WoOpsState TypedDict
    graph.py          # StateGraph wiring
    nodes/            # one file per node, each is a small async function
    edges.py          # conditional edge functions (pure, typed, no LLM calls)
    prompts/          # Jinja-templated prompts, version-controlled
  ```
- **Nodes are async functions** with signature `async def node(state: WoOpsState) -> dict[str, Any]`
  returning a partial state delta. They never mutate `state` in place; they return what
  changed.
- **Nodes are thin**: each calls one or two typed tools and assembles the delta. The
  *reasoning* lives in the LLM call inside the node, not in Python branching.
- **Edges are pure typed functions**, not LLM calls. `if last_verification.status == "pass" → PR_AUTHOR`
  is a 3-line edge function. Do not ask the LLM to make routing decisions — that is
  `if/else` in disguise and it is slower and more expensive.
- **Prompts are Jinja templates in `prompts/`.** No f-strings inlined into Python. This
  makes prompts reviewable in PRs and testable with snapshot tests.
- **No global mutable state.** Configuration comes from `Settings` (singleton via
  `functools.cache`); tool clients are passed via LangGraph's `RunnableConfig`.

## Ready-made tools vs hand-rolled (deeper guidance)

When the agent needs to do something, follow this decision tree:

1. **Is there an official tool / library that does it?** Use it. Examples:
   - GitHub operations → `mcp__github__*` tools
   - Install / env → `uv add`, `uv sync`, `uv run`
   - Lint / format → `ruff check`, `ruff format`
   - Test → `pytest`
   - Coverage → `coverage.py` (or `pytest-cov`)
   - Git worktree → `git worktree add`
   - Apply patch → standard `git apply` or `patch` library
2. **Is there a LangChain / LangGraph integration for it?** Use it. Examples:
   - `langchain_community.tools.github.GitHubAPIWrapper` if MCP is unavailable
   - `langchain.chat_models.init_chat_model(...)` for the LLM
3. **Neither exists?** Write the smallest possible wrapper, give it a Pydantic IO
   contract, and put it in `woops/src/tools/`. If you find yourself writing > 50 lines
   of glue, stop and look for a library again.

## Notebooks

- One notebook per phase/stage (`01_risk_scoring.ipynb`, `02_streamlit_app.ipynb`, ...),
  numbered.
- Notebooks orchestrate and visualize; they do not contain business logic that modules need.
- Any notebook cell whose output matters must be re-runnable top-to-bottom without manual state.
- Heavy logic goes into `woops/src/`; notebooks call it and display results.
- The Streamlit app is a notebook-style script (`02_streamlit_app.py`) that uses
  `streamlit run` and loads the Tailwind CDN in `st.markdown`.

## Streamlit + Tailwind (frozen)

- The Streamlit app loads **Tailwind CSS via the official Play CDN** at the top of
  `02_streamlit_app.py`:
  ```python
  st.markdown(
      '<script src="https://cdn.tailwindcss.com"></script>',
      unsafe_allow_html=True,
  )
  ```
- **No `npm`, no `node_modules`, no local build.** Tailwind utility classes work directly
  inside `st.markdown(..., unsafe_allow_html=True)` blocks.
- Use semantic color tokens (`bg-slate-900`, `text-emerald-400`) so the dark theme stays
  consistent with the demo pitch.
- Streamlit-native components (`st.metric`, `st.dataframe`, `st.code`) are preferred over
  hand-rolled HTML; only fall back to HTML for layout the native widgets cannot express.

## Data handling

- The frozen dataset (`data/woops_dependency_logs.json`) is read-only. Never mutate, re-sort
  loss, or "fix" versions in place.
- All version-interval filtering uses half-open `(from, to]` semantics consistently.
- Outputs written to `outputs/` are regenerable artifacts; never hand-edit them.

## Testing (frozen — pivoted toward business logic)

> **Test what is hard to get right, not what is easy to spell.**

The codebase has three testable layers with very different value:

1. **Schemas (`schemas/`)** — validation rules, edge cases of `HttpUrl`, branch-name
   regex, `body_markdown` section presence, `Version` parsing. **High value, fast tests.**
2. **Business logic (`risk_rules.py`, `context_builder.py`, `verification.py`)** — the
   scoring formula, the upgrade-context assembly, the verification result parser. **High
   value, fast tests, this is where bugs hurt.**
3. **Tool wrappers (`tools/`)** — parse the real CLI's JSON output into the Pydantic
   model. **One happy-path + one error-path test per tool.** Do not snapshot the entire
   output of `ruff` or `pytest`; just assert the typed model has the expected fields.
4. **Agent nodes (`agent/nodes/`)** — assert that the node returns a state delta with
   the right keys and the right tool was called (use a fake tool). **Do not re-test the
   LLM.** Re-testing the LLM is testing the model vendor.
5. **LangGraph edges** — pure functions, test them with table-driven cases.
6. **End-to-end** — one notebook that runs the full pipeline on `repo-1` against a
   fixture repository. Manual observation; no automation of the LLM.

**Do not** write:
- Unit tests for trivial `__init__` methods.
- Tests that re-derive scores by hand.
- Snapshot tests for full tool output (brittle, low value).
- Tests for third-party libraries (that's their job).

## Tooling

- **Python 3.12+** (latest stable; `uv` defaults to 3.12+).
- **`uv` for everything**: env creation, package install, script execution, lockfile.
  No `requirements.txt`, no `poetry.lock`, no `Pipfile`.
  ```bash
  uv sync                    # install from pyproject.toml + uv.lock
  uv add <package>           # add a dependency
  uv run <script>            # run inside the env
  uv run pytest              # run tests
  ```
- **Pydantic v2** for validation, settings, and config.
- **LangGraph** for the agent.
- **Ruff** for lint/format of `woops/src/` (`uv run ruff check .`, `uv run ruff format .`).
- **pytest** for tests.
- **GitHub MCP server** for agent-driven GitHub operations.
- **Streamlit + Tailwind CDN** for the UI.
- No new dependencies without a stated reason in the progress tracker.

## Configuration and secrets (frozen)

- All config flows through `pydantic_settings.BaseSettings` (see
  `feature-spec/config-and-secrets.md` and `data-contracts.md` §7).
- `Settings` is loaded once at process start (`get_settings()` cached).
- **All secret fields default to empty string `""`.** If a secret is required for a
  feature, the consuming code checks `if not settings.github_token: raise MissingSecretError(...)`.
- **`.env` is never committed** (`.gitignore` rule, see `packages-and-setup.md`).
- A `.env.example` with empty values is committed so contributors know the full surface.
- **Secrets never appear in tool inputs, prompts, or trace logs.** Tool wrappers and
  LangGraph `RunnableConfig` use the `Settings` singleton; the trace redaction layer
  (`utils/redact.py`) scrubs `*_TOKEN`, `*_KEY`, `*_SECRET` substrings from any string
  before logging.

## Branch naming in code (frozen)

- The `BranchName` Pydantic type enforces the `{type}/{branch-name}` regex. Any code path
  that creates a branch must use `BranchName(...)`; the value comes from the agent, but
  validation is in code.
- Acceptable `type` values: `fix`, `feat`, `chore`, `refactor`, `docs`, `test`, `ci`.
- Slug rules: lowercase, alphanumerics, `.`, `_`, `-`. No spaces, no slashes after the
  first one.
