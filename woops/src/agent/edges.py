"""LangGraph edge functions (pure, no LLM calls).

`route_after_verify` is a 3-line function — the whole point of routing
decisions in this graph is to keep them cheap and explicit.
"""

from __future__ import annotations

from src.agent.state import WoOpsState


def route_after_verify(state: WoOpsState) -> str:
    """Decide the next node after the Verifier runs.

    pass → pr_author
    fail + budget left → fixer
    fail + budget exhausted → needs_work
    """
    v = state.get("last_verification")
    settings = state.get("settings")
    iterations = state.get("iterations", 0) or 0
    budget = settings.woops_retry_budget if settings else 3

    if v is None or v.status == "fail":
        if iterations >= budget:
            return "needs_work"
        return "fixer"
    return "pr_author"


__all__ = ["route_after_verify"]
