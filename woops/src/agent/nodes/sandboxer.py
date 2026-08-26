"""Sandboxer node — git worktree + uv sync + uv add."""

from __future__ import annotations

import time

from src.agent.nodes import append_trace, trace
from src.agent.state import WoOpsState
from src.tools import git_ops, uv_run


async def run(state: WoOpsState) -> dict:
    started = time.monotonic()
    ctx = state["upgrade_context"]
    branch = state["branch_name"]
    worktree = state["worktree_path"]
    settings = state.get("settings")
    default_branch = settings.woops_default_branch if settings else "main"

    # 1. Clone the repo (the Brancher created the branch on the remote).
    clone = await git_ops.worktree_add(
        state["repo_url"],
        str(branch),
        worktree,
        default_branch=default_branch,
    )

    # 2. Sync existing dependencies.
    sync = await uv_run.sync(worktree)

    # 3. Add the target version.
    add = await uv_run.add(
        worktree,
        ctx.upgrade.package,
        ctx.upgrade.to_version,
    )

    ok = clone.ok and sync.ok and add.ok
    return {
        "status": "diagnosing" if ok else "failed",
        "trace": append_trace(
            state,
            trace(
                "sandboxer",
                started,
                inputs_summary=f"branch: {branch}",
                outputs_summary=f"worktree: {worktree} (ok={ok})",
            ),
        ),
    }


__all__ = ["run"]
