"""Brancher node — choose a {type}/{name} and call GitHub MCP."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

from src.agent.llm import get_llm
from src.agent.nodes import append_trace, trace
from src.agent.prompts import render as render_prompt
from src.agent.state import WoOpsState
from src.schemas.pr import BranchName
from src.tools import github_mcp


async def run(state: WoOpsState) -> dict:
    started = time.monotonic()
    ctx = state["upgrade_context"]
    intended = state.get("intended_files") or [f.path for f in ctx.relevant_files]
    llm = get_llm("planner", state.get("settings"))
    prompt = render_prompt(
        "brancher.j2",
        package=ctx.upgrade.package,
        from_version=ctx.upgrade.from_version,
        to_version=ctx.upgrade.to_version,
        strategy=ctx.upgrade.strategy,
        intended_files=intended,
    )
    try:
        resp = await llm.ainvoke(prompt)
        text = resp.content if isinstance(resp.content, str) else str(resp.content)
        m = re.search(r"\{.*\}", text, re.DOTALL)
        branch = (
            json.loads(m.group(0)).get("branch", "fix/upgrade") if m else "fix/upgrade"
        )
    except Exception:
        branch = f"fix/{ctx.upgrade.package}-{ctx.upgrade.to_version}-upgrade"

    # Validate via Pydantic; this is the gate that enforces the regex.
    try:
        branch_name = BranchName.validate(branch)
    except Exception:
        # Hard fallback: always a valid name
        branch_name = BranchName.validate(f"fix/{ctx.upgrade.package}-upgrade")

    # Make the GitHub MCP call (stubbed in demo mode).
    owner_repo = state["repo_url"].rstrip("/").removeprefix("https://github.com/")
    if "/" in owner_repo:
        owner, repo = owner_repo.split("/", 1)
    else:
        owner, repo = "", owner_repo
    rec = await github_mcp.call(
        "create_branch",
        {
            "owner": owner,
            "repo": repo,
            "new_branch": str(branch_name),
            "from_branch": (
                state.get("settings").woops_default_branch
                if state.get("settings")
                else "main"
            ),
        },
    )

    worktree_path = str(
        Path("/tmp/woops-worktrees") / str(branch_name).replace("/", "-")
    )

    return {
        "branch_name": branch_name,
        "worktree_path": worktree_path,
        "status": "sandboxing",
        "trace": append_trace(
            state,
            trace(
                "brancher",
                started,
                llm_calls=1,
                inputs_summary=f"plan: {len(state.get('plan', []))} steps",
                outputs_summary=f"branch: {branch_name}",
                tool_calls=[rec],
            ),
        ),
    }


__all__ = ["run"]
