"""LLM client factory.

Constructs a LangChain chat model from the typed Settings. Defaults to an
OpenAI-compatible endpoint (OpenRouter free tier); falls back to Anthropic
when the provider is set explicitly.
"""

from __future__ import annotations

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_openai import ChatOpenAI

from src.config import Settings, get_settings


def get_llm(role: str = "fixer", settings: Settings | None = None) -> BaseChatModel:
    """Return a configured chat model for the given role.

    `role` is one of "planner", "fixer", "pr_author". Picks the model
    declared in Settings; uses the configured base_url and api_key.
    """
    s = settings or get_settings()
    api_key = s.require_llm_key()
    model = {
        "planner": s.llm_model_planner,
        "fixer": s.llm_model_fixer,
        "pr_author": s.llm_model_pr_author,
    }.get(role, s.llm_model_fixer)

    return ChatOpenAI(
        model=model,
        api_key=api_key,
        base_url=s.llm_base_url if s.llm_provider == "openrouter" else None,
        temperature=s.llm_temperature,
        max_tokens=s.llm_max_tokens,
        timeout=120,
    )


__all__ = ["get_llm"]
