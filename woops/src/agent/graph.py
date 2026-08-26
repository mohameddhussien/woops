"""LangGraph wiring — the WoOps spectral graph."""

from __future__ import annotations

import uuid
from typing import Any

from langgraph.graph import END, START, StateGraph

from src.agent.edges import route_after_verify
from src.agent.nodes import (
    brancher,
    diagnoser,
    fixer,
    planner,
    pr_author,
    re_checker,
    reporter,
    sandboxer,
    verifier,
)
from src.agent.state import WoOpsState
from src.config import get_settings
from src.schemas.upgrade_context import UpgradeContext


def build_graph() -> Any:
    """Build and compile the WoOps LangGraph spectral graph."""
    g = StateGraph(WoOpsState)

    g.add_node("planner", planner.run)
    g.add_node("brancher", brancher.run)
    g.add_node("sandboxer", sandboxer.run)
    g.add_node("diagnoser", diagnoser.run)
    g.add_node("fixer", fixer.run)
    g.add_node("re_checker", re_checker.run)
    g.add_node("verifier", verifier.run)
    g.add_node("pr_author", pr_author.run)
    g.add_node("reporter", reporter.run)

    g.add_edge(START, "planner")
    g.add_edge("planner", "brancher")
    g.add_edge("brancher", "sandboxer")
    g.add_edge("sandboxer", "diagnoser")
    g.add_edge("diagnoser", "fixer")
    g.add_edge("fixer", "re_checker")
    g.add_edge("re_checker", "verifier")
    g.add_conditional_edges(
        "verifier",
        route_after_verify,
        {"pr_author": "pr_author", "fixer": "fixer", "needs_work": "reporter"},
    )
    g.add_edge("pr_author", "reporter")
    g.add_edge("reporter", END)
    return g.compile()


async def run_agent(
    upgrade_context: UpgradeContext,
    repo_url: str,
    intended_files: list[str] | None = None,
    upgrade_id: str | None = None,
) -> WoOpsState:
    """Convenience entry point — runs the graph end-to-end and returns the final state."""
    settings = get_settings()
    graph = build_graph()
    init: WoOpsState = {
        "upgrade_id": upgrade_id or f"woops-{uuid.uuid4().hex[:8]}",
        "upgrade_context": upgrade_context,
        "repo_url": repo_url,
        "intended_files": intended_files or [],
        "settings": settings,
        "iterations": 0,
        "status": "planning",
        "trace": [],
    }
    final = await graph.ainvoke(init)
    return final  # type: ignore[return-value]


__all__ = ["build_graph", "run_agent"]
