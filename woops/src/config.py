"""WoOps typed configuration.

All configuration and secrets flow through `pydantic_settings.BaseSettings`.
Secret fields default to empty string. The consumer raises `MissingSecretError`
when a key is needed but absent — the error names the key and points at
`.env.example`.

This module owns the Settings class, the get_settings() singleton accessor,
the MissingSecretError, and the .redacted() method. No other module reads
os.environ directly.
"""

from __future__ import annotations

from functools import cache
from typing import Any, Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


# ── Missing-secret error (frozen) ──────────────────────────────────
class MissingSecretError(RuntimeError):
    """Raised when a feature needs a secret that is not in the environment.

    The message names the key and points at `.env.example`.
    """

    def __init__(self, key: str) -> None:
        super().__init__(
            f"Missing required secret: {key!r}. "
            f"Add it to your .env file (see .env.example)."
        )
        self.key = key


# ── Settings (frozen surface) ──────────────────────────────────────
class Settings(BaseSettings):
    """Typed configuration and secrets for WoOps.

    All secret fields default to empty string. See MissingSecretError.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # ── LLM credentials (default: OpenRouter free tier) ─────────────
    openai_api_key: str = ""  # OpenRouter key works here too
    anthropic_api_key: str = ""
    openrouter_api_key: str = ""  # alias
    llm_provider: Literal["openrouter", "openai", "anthropic"] = "openrouter"
    llm_base_url: str = "https://openrouter.ai/api/v1"
    llm_model_planner: str = "qwen/qwen-2.5-coder-32b-instruct:free"
    llm_model_fixer: str = "qwen/qwen-2.5-coder-32b-instruct:free"
    llm_model_pr_author: str = "qwen/qwen-2.5-coder-32b-instruct:free"
    llm_temperature: float = 0.0
    llm_max_tokens: int = 4096

    # ── GitHub integration ─────────────────────────────────────────
    github_token: str = ""
    github_oauth_client_id: str = ""
    github_oauth_client_secret: str = ""

    # ── LangSmith / observability ──────────────────────────────────
    langsmith_api_key: str = ""
    langsmith_project: str = "woops"
    langsmith_tracing: bool = False

    # ── WoOps runtime ──────────────────────────────────────────────
    woops_default_branch: str = "main"
    woops_retry_budget: int = 3
    woops_max_tool_output_bytes: int = 50_000
    woops_log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    woops_token_budget: int = 8000

    # ── Paths ─────────────────────────────────────────────────────
    woops_data_dir: str = "woops/data"
    woops_outputs_dir: str = "woops/outputs"

    # ── Demo mode ─────────────────────────────────────────────────
    woops_demo_mode: bool = False  # True → skip network, use fixtures

    def effective_openai_key(self) -> str:
        """Return whichever OpenAI-compatible key is set."""
        return self.openai_api_key or self.openrouter_api_key

    def require_llm_key(self) -> str:
        """Return the LLM key or raise MissingSecretError."""
        key = self.effective_openai_key() or self.anthropic_api_key
        if not key:
            raise MissingSecretError(
                "OPENAI_API_KEY"
                if self.llm_provider != "anthropic"
                else "ANTHROPIC_API_KEY"
            )
        return key

    def require_github_token(self) -> str:
        if not self.github_token:
            raise MissingSecretError("GITHUB_TOKEN")
        return self.github_token

    def redacted(self) -> dict[str, Any]:
        """Return a copy of the settings with secrets replaced by '***'."""
        d = self.model_dump()
        for key in (
            "openai_api_key",
            "anthropic_api_key",
            "openrouter_api_key",
            "github_token",
            "github_oauth_client_id",
            "github_oauth_client_secret",
            "langsmith_api_key",
        ):
            d[key] = "***" if d.get(key) else ""
        return d


@cache
def get_settings() -> Settings:
    """Return a cached Settings instance.

    Cache is cleared via `get_settings.cache_clear()` in tests.
    """
    return Settings()  # type: ignore[call-arg]


__all__ = ["MissingSecretError", "Settings", "get_settings"]
