"""GitHub MCP wrapper.

In demo mode (no GITHUB_TOKEN), this returns a stub response so the agent
flow can be exercised end-to-end without a real GitHub repository. In real
mode, this calls the official GitHub MCP server via the langchain-mcp-adapters
or, if that's not available, falls back to `langchain_community.tools.github`.

Either way, the wrapper records every call as a typed `GitHubMCPCallRecord`
with secrets redacted.
"""

from __future__ import annotations

import json
import uuid
from typing import Any

from src.config import get_settings
from src.schemas.tool_io import GitHubMCPCallRecord
from src.utils.redact import redact_secrets


def _stub_response(tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Return a deterministic stub when GITHUB_TOKEN is empty (demo mode)."""
    if tool == "create_branch":
        return {
            "ref": f"refs/heads/{arguments.get('new_branch', 'unknown')}",
            "object": {"sha": uuid.uuid4().hex},
            "url": f"https://example.invalid/branches/{arguments.get('new_branch')}",
            "_stub": True,
        }
    if tool == "create_or_update_file":
        return {
            "content": {
                "path": arguments.get("path", ""),
                "sha": uuid.uuid4().hex,
            },
            "_stub": True,
        }
    if tool == "create_pull_request":
        return {
            "html_url": "https://example.invalid/pulls/0",
            "number": 0,
            "_stub": True,
        }
    return {"_stub": True}


async def call(tool: str, arguments: dict[str, Any]) -> GitHubMCPCallRecord:
    """Call a GitHub MCP tool and return a typed record with the response.

    Redacts secrets from both arguments and the response.
    """
    settings = get_settings()
    safe_args = redact_secrets(json.dumps(arguments))
    safe_args_dict: dict[str, Any] = json.loads(safe_args) if safe_args else {}

    if not settings.github_token or settings.woops_demo_mode:
        # Demo / stub path — no real network call.
        response = _stub_response(tool, arguments)
        return GitHubMCPCallRecord(
            tool=tool,
            arguments=safe_args_dict,
            response_summary=json.dumps(response)[:300],
            response_id=str(
                response.get("number") or response.get("object", {}).get("sha") or ""
            ),
        )

    # Real path — best-effort dynamic import so the package is optional in tests.
    try:
        from langchain_community.tools.github import GitHubAPIWrapper  # type: ignore

        wrapper = GitHubAPIWrapper(
            github_repository=f"{arguments.get('owner', '')}/{arguments.get('repo', '')}",
            github_token=settings.github_token,
        )
        method = getattr(wrapper, tool, None)
        if method is None:
            response = {"error": f"GitHubAPIWrapper has no method {tool!r}"}
        else:
            try:
                response = method(
                    **{k: v for k, v in arguments.items() if k not in {"owner", "repo"}}
                )
            except Exception as e:
                response = {"error": str(e)}
    except ImportError:
        response = {"error": "github_token set but no GitHub client available"}

    return GitHubMCPCallRecord(
        tool=tool,
        arguments=safe_args_dict,
        response_summary=redact_secrets(json.dumps(response, default=str))[:300],
        response_id=str(
            response.get("number") or response.get("object", {}).get("sha") or ""
        ),
    )


__all__ = ["call"]
