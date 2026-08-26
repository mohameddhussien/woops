# Packages & Setup

The exact `uv` install plan, dependency inventory, and environment configuration
for the WoOps prototype. Use this as the single source of truth when bootstrapping
a fresh checkout.

> **Post-pivot.** The stack has changed: the prototype now uses **LangGraph** +
> **Pydantic v2** + **`pydantic_settings`** + the **GitHub MCP server** + the
> **Tailwind Play CDN**. The package manager is `uv` (not pip / poetry / pipenv).
> All dependency additions are tracked here with a one-line justification.

## TL;DR — one-shot bootstrap

```bash
# 1. Install uv (the only pip use ever allowed)
pip install uv
#   or use the standalone installer: https://docs.astral.sh/uv/getting-started/installation/

# 2. Clone + enter the project
git clone https://github.com/mohameddhussien/woops.git
cd woops

# 3. Sync the environment (reads pyproject.toml + uv.lock)
uv sync

# 4. Copy the env template and fill in your secrets
cp .env.example .env
# Edit .env: set OPENAI_API_KEY and GITHUB_TOKEN at minimum.

# 5. Sanity-check the install
uv run python -c "import pydantic, langgraph, langchain, streamlit, ruff, pytest; print('ok')"

# 6. Run the notebooks / Streamlit app
uv run jupyter lab woops/notebooks/
# or:
uv run streamlit run woops/notebooks/02_streamlit_app.py
```

## Tooling versions (frozen, latest stable as of 2026-08-26)

| Tool | Version | Why |
|---|---|---|
| Python | `>=3.12,<3.14` | `pydantic` v2 and `langgraph` 0.2+ are tested on 3.12; tomllib is stdlib |
| `uv` | `>=0.4` | package manager + venv + lockfile |
| `ruff` | `>=0.6` | lint + format |
| `pytest` | `>=8.0` | tests |
| `coverage` | `>=7.0` | coverage |
| `jupyterlab` | `>=4.0` | notebooks |

## Runtime dependencies (frozen, added via `uv add`)

| Package | Min version | Why |
|---|---|---|
| `pydantic` | `>=2.7` | All IO validation, settings, and `models`. **Required.** |
| `pydantic-settings` | `>=2.4` | `BaseSettings` for `Settings` (`.env` loading). **Required.** |
| `python-dotenv` | `>=1.0` | Reads `.env` for `pydantic_settings`. **Required.** |
| `packaging` | `>=24.0` | `Version` parsing in `risk_rules.py`. **Required.** |
| `streamlit` | `>=1.39` | The demo UI. **Required.** |
| `langgraph` | `>=0.2` | The agent spectral graph (`StateGraph`). **Required.** |
| `langgraph-checkpoint` | `>=2.0` | Persistence for the graph (optional but recommended). |
| `langchain` | `>=0.3` | `init_chat_model`, prompt templates, message types. **Required.** |
| `langchain-core` | `>=0.3` | Core types used by LangGraph nodes. **Required.** |
| `langchain-mcp-adapters` | `>=0.1` | `load_mcp_tools` to bind GitHub MCP tools to the graph. **Required.** |
| `langchain-openai` | `>=0.2` | OpenAI chat model integration (planner / fixer / pr_author). **Required** (or `langchain-anthropic`). |
| `langchain-anthropic` | `>=0.2` | Anthropic chat model integration. **Optional** (alternative to OpenAI). |
| `langchain-community` | `>=0.3` | `GitHubAPIWrapper` fallback when MCP is unavailable. **Required.** |
| `langsmith` | `>=0.2` | Optional observability; set `LANGSMITH_TRACING=true` to enable. |
| `mcp` | `>=1.0` | Model Context Protocol SDK (for the official GitHub MCP server client). **Required.** |
| `httpx` | `>=0.27` | Used by `langchain-mcp-adapters` for HTTP MCP transports. **Required transitively.** |
| `jinja2` | `>=3.1` | Templating for prompts in `src/agent/prompts/`. **Required.** |
| `pandas` | `>=2.2` | Already used by `notebooks/01_risk_scoring.ipynb` for analysis. |
| `matplotlib` | `>=3.9` | Already used for `outputs/risk_distribution.png`. |
| `pydantic-extra-types` | `>=2.0` | `HttpUrl` and other extra validators used in schemas. |

## Dev dependencies (frozen, added via `uv add --dev`)

| Package | Min version | Why |
|---|---|---|
| `pytest` | `>=8.0` | Tests. |
| `pytest-asyncio` | `>=0.23` | Tests for the async LangGraph nodes. |
| `pytest-cov` | `>=5.0` | Coverage. |
| `coverage` | `>=7.0` | Underlying coverage engine. |
| `ruff` | `>=0.6` | Lint + format (`uv run ruff check .`, `uv run ruff format .`). |
| `mypy` | `>=1.10` | Type checking (optional; `uv run mypy woops/src/`). |
| `ipykernel` | `>=6.29` | Jupyter kernel for `notebooks/`. |
| `jupyterlab` | `>=4.0` | Notebook UI. |
| `pre-commit` | `>=3.8` | Optional pre-commit hook for ruff + mypy. |

## External services (frozen)

| Service | Used by | Required? | How to obtain |
|---|---|---|---|
| OpenAI API | All LLM calls (planner / fixer / pr_author) | Yes (or Anthropic) | https://platform.openai.com/api-keys |
| Anthropic API | Alternative to OpenAI | Optional | https://console.anthropic.com/ |
| GitHub Personal Access Token | GitHub MCP server + UI OAuth | Yes | Fine-grained PAT with `repo` scope: https://github.com/settings/tokens |
| GitHub OAuth App credentials | Streamlit UI OAuth flow (optional) | Optional (PAT works for the PoC) | https://github.com/settings/developers |
| LangSmith | Observability | Optional | https://smith.langchain.com/ |
| Official GitHub MCP server | Agent's GitHub operations | Yes (or fall back to `langchain_community`) | https://github.com/github/github-mcp-server |

## `.env` keys inventory (frozen)

| Key | Type | Default | Required by | Notes |
|---|---|---|---|---|
| `OPENAI_API_KEY` | secret | `""` | OpenAI planner/fixer/PR author | Leave empty if using Anthropic only |
| `ANTHROPIC_API_KEY` | secret | `""` | Anthropic alternative | Leave empty if using OpenAI only |
| `LLM_PROVIDER` | literal | `openai` | All LLM nodes | `openai` or `anthropic` |
| `LLM_MODEL_PLANNER` | str | `gpt-4o-mini` | Planner node | Cheap reasoning model |
| `LLM_MODEL_FIXER` | str | `gpt-4o` | Fixer node | Strong model for code edits |
| `LLM_MODEL_PR_AUTHOR` | str | `gpt-4o` | PR Author node | Strong model for prose |
| `LLM_TEMPERATURE` | float | `0.0` | All LLM calls | Deterministic |
| `LLM_MAX_TOKENS` | int | `4096` | All LLM calls | Bound |
| `GITHUB_TOKEN` | secret | `""` | MCP server + UI OAuth | Fine-grained PAT with `repo` scope |
| `GITHUB_OAUTH_CLIENT_ID` | secret | `""` | UI OAuth (optional) | Only if using a GitHub OAuth App instead of PAT |
| `GITHUB_OAUTH_CLIENT_SECRET` | secret | `""` | UI OAuth (optional) | Only if using a GitHub OAuth App instead of PAT |
| `LANGSMITH_API_KEY` | secret | `""` | Optional tracing | https://smith.langchain.com/ |
| `LANGSMITH_PROJECT` | str | `woops` | Optional tracing | Project name in LangSmith |
| `LANGSMITH_TRACING` | bool | `false` | Optional tracing | `true` to enable |
| `WOOPS_DEFAULT_BRANCH` | str | `main` | Brancher | The user's default branch |
| `WOOPS_RETRY_BUDGET` | int | `3` | Decision router | Max Fixer iterations |
| `WOOPS_MAX_TOOL_OUTPUT_BYTES` | int | `50000` | Tool wrappers | Truncation limit for stdout / stderr |
| `WOOPS_LOG_LEVEL` | literal | `INFO` | Logging | `DEBUG` / `INFO` / `WARNING` / `ERROR` |
| `WOOPS_TOKEN_BUDGET` | int | `8000` | `evidence_retrieval` | Max tokens for `UpgradeContext` |

**Important:** any secret field left empty in `.env` will surface as
`MissingSecretError("KEY_NAME")` (from `woops/src/config.py`) the moment a
consumer reads it. This is by design — the user is told exactly which key is
missing rather than getting a cryptic `KeyError`.

## `.gitignore` rules (frozen)

```
# Python
__pycache__/
*.py[cod]
*.egg-info/
.venv/
venv/

# uv
.uv-cache/
uv.lock.bak

# Environment
.env
.env.*
!.env.example

# Outputs (regenerable)
woops/outputs/agent_runs/
woops/outputs/*.png.tmp

# IDE
.vscode/
.idea/
*.swp

# OS
.DS_Store
Thumbs.db
```

## First-run commands (frozen order)

```bash
# 1. Install uv
pip install uv

# 2. Clone + enter
git clone https://github.com/mohameddhussien/woops.git
cd woops

# 3. Sync env (creates .venv, installs from pyproject.toml + uv.lock)
uv sync

# 4. Configure env
cp .env.example .env
# Edit .env: at minimum set OPENAI_API_KEY and GITHUB_TOKEN.

# 5. Install pre-commit (optional but recommended)
uv run pre-commit install

# 6. Run the existing tests (phases 1–3 are frozen)
uv run pytest

# 7. Run the existing notebook (scoring reproducibility)
uv run jupyter lab woops/notebooks/

# 8. Run the Streamlit app
uv run streamlit run woops/notebooks/02_streamlit_app.py
```

## Adding a new dependency (frozen workflow)

1. Check this file's **decision tree** in `ai-workflow-rules.md` ("prefer
   ready-made"): is there an existing library / MCP server / LangChain
   integration that does what you need? If yes, use it. If no, propose a
   new dep here.
2. Add it with `uv add <package>` (or `uv add --dev <package>` for dev deps).
   This updates `pyproject.toml` and `uv.lock`.
3. Append a one-line justification to the **Runtime dependencies** or
   **Dev dependencies** table in this file.
4. Note the addition in `context/progress-tracker.md` (decisions log).

## What is NOT a dependency (frozen)

- **No `npm`, `node_modules`, `tailwindcss` package, `postcss`, `autoprefixer`.**
  Tailwind is loaded via the Play CDN inside Streamlit; no build step.
- **No `pip`, `poetry`, `pipenv`, `conda`.** `uv` only.
- **No `unittest`, `nose`.** `pytest` only.
- **No `requests` (alone).** `httpx` (used by `langchain-mcp-adapters`) is the
  HTTP client. Add `requests` only if a third-party library requires it.
- **No `ast` / `libcst` / `pyright` / `pylint` until a benchmark shows Ruff +
  pytest + coverage miss a real signal.**
- **No vector DB (`qdrant`, `weaviate`, `chroma`, `pgvector`).** Static-context
  RAG is JSON filtering, not embeddings.

## See also

- `architecture-context.md` — the directory layout these packages populate.
- `code-standards.md` — the "prefer ready-made" rule.
- `ai-workflow-rules.md` — the tooling decision tree.
- `data-contracts.md` §7 — the `Settings` schema that uses these env keys.
- `feature-spec/config-and-secrets.md` — full env / settings surface.
- `feature-spec/multi-agent-graph.md` — the LangGraph package surface.
- `progress-tracker.md` — open items including provider / MCP confirmation.
