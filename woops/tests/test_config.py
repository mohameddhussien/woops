"""Config tests — Settings + MissingSecretError."""

import pytest
from src.config import MissingSecretError, Settings


def test_settings_defaults_to_empty_secrets(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    s = Settings()
    assert s.openai_api_key == ""
    assert s.anthropic_api_key == ""
    assert s.github_token == ""
    assert s.llm_provider == "openrouter"
    assert s.woops_retry_budget == 3


def test_settings_redacts_secrets(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-1234")
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_test_5678")
    s = Settings()
    red = s.redacted()
    assert red["openai_api_key"] == "***"
    assert red["github_token"] == "***"


def test_missing_secret_error_names_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    s = Settings()
    with pytest.raises(MissingSecretError) as exc:
        s.require_llm_key()
    assert "OPENAI_API_KEY" in str(exc.value)
    assert exc.value.key == "OPENAI_API_KEY"


def test_missing_github_token(monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    s = Settings()
    with pytest.raises(MissingSecretError) as exc:
        s.require_github_token()
    assert exc.value.key == "GITHUB_TOKEN"
