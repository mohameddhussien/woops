# Feature Spec — Config & Secrets (`pydantic_settings` + `.env`)

Phase 4. The typed configuration surface for WoOps. All settings and secrets flow
through `pydantic_settings.BaseSettings`; secrets default to empty strings; the
`.env` file is gitignored; `.env.example` is committed with empty values.

> **Why this is a feature spec, not just a config file.** Config and secrets are
> the load-bearing IO layer of the whole post-pivot architecture: every node
> reads `Settings`, every tool receives tokens via the MCP server's env, the UI
> surfaces redacted settings, and the trace logger scrubs `*_TOKEN` / `*_KEY` /
> `*_SECRET` substrings. Getting this layer right is the difference between a
> working demo and a security incident.

## Purpose

Provide a single, typed, validated source of truth for every configurable value
in WoOps — model names, retry budgets, output limits, log levels, GitHub / LLM
credentials, and observability keys. Surface missing-required keys as clear
Pydantic validation errors that name the key.

## User story

As a developer, I copy `.env.example` to `.env`, fill in the keys I have, and
the rest of the system tells me — at the moment a feature needs a missing key —
exactly which one is required, instead of failing with a cryptic
`KeyError` somewhere deep in a tool wrapper.

## Where it lives (frozen)

- **Implementation:** `woops/src/config.py` (`Settings` class).
- **Schema declarations:** `woops/src/schemas/config.py` (Pydantic models used by
  `Settings`).
- **Singleton accessor:** `woops/src/config.py::get_settings()` (cached via
  `functools.cache`).
- **`.env`:** at the project root, **gitignored**.
- **`.env.example`:** at the project root, **committed**, with empty values.
- **`pyproject.toml`:** contains the `pydantic-settings` and `python-dotenv`
  dependencies (added via `uv add`).

## Settings surface (frozen)

```python
from functools import cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed configuration and secrets for WoOps.

    All secret fields default to empty string. A feature that needs a secret
    checks the field and raises MissingSecretError(<field_name>) if empty.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # ── LLM credentials ────────────────────────────────────────────────
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    llm_provider: Literal["openai", "anthropic"] = "openai"
    llm_model_planner: str = "gpt-4o-mini"        # cheap reasoning
    llm_model_fixer: str = "gpt-4o"               # strong code edits
    llm_model_pr_author: str = "gpt-4o"           # strong prose
    llm_temperature: float = 0.0                  # deterministic
    llm_max_tokens: int = 4096

    # ── GitHub integration ─────────────────────────────────────────────
    github_token: str = ""                        # used by MCP server + UI OAuth
    github_oauth_client_id: str = ""              # UI OAuth only
    github_oauth_client_secret: str = ""          # UI OAuth only

    # ── LangSmith / observability ──────────────────────────────────────
    langsmith_api_key: str = ""                   # optional
    langsmith_project: str = "woops"
    langsmith_tracing: bool = False               # toggles @traceable

    # ── WoOps runtime ──────────────────────────────────────────────────
    woops_default_branch: str = "main"
    woops_retry_budget: int = 3
    woops_max_tool_output_bytes: int = 50_000
    woops_log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    woops_token_budget: int = 8000                # UpgradeContext budget

    # ── Paths (overridable for tests) ─────────────────────────────────
    woops_data_dir: str = "woops/data"
    woops_outputs_dir: str = "woops/outputs"


@cache
def get_settings() -> Settings:
    """Return a cached Settings instance.

    The cache means the .env file is read once per process. Tests can clear
    the cache via get_settings.cache_clear().
    """
    return Settings()  # type: ignore[call-arg]
```

## `.env.example` (frozen, committed)

```dotenv
# ── LLM credentials (one provider is enough) ──────────────────────
OPENAI_API_KEY=
ANTHROPIC_API_KEY=
LLM_PROVIDER=openai
LLM_MODEL_PLANNER=gpt-4o-mini
LLM_MODEL_FIXER=gpt-4o
LLM_MODEL_PR_AUTHOR=gpt-4o
LLM_TEMPERATURE=0.0
LLM_MAX_TOKENS=4096

# ── GitHub integration ────────────────────────────────────────────
# Used by the GitHub MCP server (agent) and the Streamlit OAuth (UI).
# A fine-grained personal access token is preferred over a classic PAT.
GITHUB_TOKEN=
GITHUB_OAUTH_CLIENT_ID=
GITHUB_OAUTH_CLIENT_SECRET=

# ── LangSmith / observability (optional) ──────────────────────────
LANGSMITH_API_KEY=
LANGSMITH_PROJECT=woops
LANGSMITH_TRACING=false

# ── WoOps runtime ─────────────────────────────────────────────────
WOOPS_DEFAULT_BRANCH=main
WOOPS_RETRY_BUDGET=3
WOOPS_MAX_TOOL_OUTPUT_BYTES=50000
WOOPS_LOG_LEVEL=INFO
WOOPS_TOKEN_BUDGET=8000
```

## `.gitignore` rule (frozen)

```
.env
.env.*
!.env.example
```

## Behavior (frozen)

### Loading

- `Settings()` is called once at process start; the result is cached.
- Pydantic reads the OS env first, then `.env` (lower precedence than the real
  env). This is `pydantic_settings`' default.
- `case_sensitive=False` means `GITHUB_TOKEN` and `github_token` both work.
- `extra="ignore"` means unknown env vars do not raise — a contributor can
  have leftover vars in their shell without breaking anything.

### Missing-secret handling (frozen)

- **Secret fields default to `""`.** No field is marked `required=True` for
  secrets, because the user may not have all of them (e.g., only OpenAI, not
  Anthropic).
- **Consumers raise a clear error** when a secret is required and missing:

  ```python
  from woops.src.config import get_settings, MissingSecretError

  def use_github_mcp():
      settings = get_settings()
      if not settings.github_token:
          raise MissingSecretError("GITHUB_TOKEN")
      ...
  ```

  `MissingSecretError` is a small custom exception defined in `woops/src/config.py`:

  ```python
  class MissingSecretError(RuntimeError):
      def __init__(self, key: str) -> None:
          super().__init__(
              f"Missing required secret: {key!r}. "
              f"Add it to your .env file (see .env.example)."
          )
          self.key = key
  ```

### Settings redaction in UI / traces

- `Settings` has a `redacted()` method that returns a copy with every secret
  field replaced by `"***"`:

  ```python
  def redacted(self) -> dict[str, Any]:
      return self.model_dump() | {
          "openai_api_key": "***" if self.openai_api_key else "",
          "anthropic_api_key": "***" if self.anthropic_api_key else "",
          "github_token": "***" if self.github_token else "",
          "github_oauth_client_id": "***" if self.github_oauth_client_id else "",
          "github_oauth_client_secret": "***" if self.github_oauth_client_secret else "",
          "langsmith_api_key": "***" if self.langsmith_api_key else "",
      }
  ```

- The Streamlit UI calls `settings.redacted()` for the settings disclosure panel.
- The trace logger scrubs `*_TOKEN`, `*_KEY`, `*_SECRET` substrings from any
  string it logs — see `utils/redact.py`.

## Dependencies (frozen)

Added to `pyproject.toml` via:

```bash
uv add pydantic pydantic-settings python-dotenv
```

Pinned in `pyproject.toml` (resolved by `uv lock`):

```
pydantic >= 2.7
pydantic-settings >= 2.4
python-dotenv >= 1.0
```

## Boundaries (frozen)

- **`Settings` is the only place secrets are read.** Tool wrappers, nodes, the
  UI, and the OAuth flow all import `get_settings()`. No module reads
  `os.environ["GITHUB_TOKEN"]` directly.
- **No secrets in `Settings.model_dump_json()`.** Anyone calling `model_dump_json`
  on `Settings` is making a bug. The `redacted()` method is the safe path.
- **No secrets in LangGraph prompts.** The LLM clients are constructed with
  `api_key=settings.openai_api_key` from the LangChain integration; the value
  never appears in a prompt.
- **No secrets in `pyproject.toml` or any committed file.** `.env` is
  gitignored; `.env.example` is empty.
- **No business logic in `schemas/config.py`.** Only Pydantic field declarations
  and validators.

## Anti-hallucination guarantees

- The agent cannot see secret values — the LLM is constructed with the key
  outside its context; the key never appears in any tool input.
- The trace cannot leak secret values — the redaction layer scrubs before
  write.
- The PR body cannot leak secret values — the redaction layer scrubs before
  the `mcp__github__create_pull_request` call.
- The UI cannot leak secret values — the settings panel uses `redacted()`.

## Acceptance criteria

1. `Settings()` on a fresh checkout with an empty `.env` returns an instance
   with all secret fields equal to `""` and all non-secret fields at their
   defaults.
2. `Settings(openai_api_key="sk-...")` (or the equivalent env var) is reflected
   in `settings.openai_api_key`.
3. A consumer that needs `github_token` and finds it empty raises
   `MissingSecretError("GITHUB_TOKEN")` with a message that names the key and
   points at `.env.example`.
4. `settings.redacted()` returns a dict in which every secret field is `"***"`
   (or `""` if it was empty), suitable for UI display.
5. `get_settings()` returns the same instance on repeated calls (cached).
6. `get_settings.cache_clear()` resets the cache (used by tests).
7. `.env` is gitignored; `.env.example` is committed.
8. The trace logger never logs a string that contains a `*_TOKEN`, `*_KEY`, or
   `*_SECRET` value (verified by a test that injects fake values).

## Out of scope (frozen)

- Hashicorp Vault / AWS Secrets Manager / any external secret store (PoC uses
  `.env`; a future migration to Vault is straightforward via a custom
  `BaseSettings` source).
- Per-user settings (the PoC is single-user; OAuth is for repo access, not
  user preferences).
- Settings versioning / migration (the `Settings` class is the version).
- Hand-rolled `os.environ` parsing (use `pydantic_settings`).

## See also

- `data-contracts.md` §7 — the `Settings` schema in the contracts doc.
- `architecture-context.md` — config in the directory layout.
- `code-standards.md` — `pydantic_settings` and the "prefer ready-made" rule.
- `multi-agent-graph.md` — how `Settings` is threaded through the graph.
- `packages-and-setup.md` — the `uv add` commands and the env-var inventory.
