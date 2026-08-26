"""Diagnoser node — run ruff + pytest + coverage in the sandbox."""

from __future__ import annotations

import time

from src.agent.nodes import append_trace, trace
from src.agent.state import WoOpsState
from src.schemas.verification import RepositoryEvidence
from src.tools import coverage, git_ops, ruff
from src.tools import pytest as pytest_tool


async def run(state: WoOpsState) -> dict:
    started = time.monotonic()
    worktree = state["worktree_path"]

    # Run tools in parallel for speed
    import asyncio

    r, p, c, d = await asyncio.gather(
        ruff.run(worktree, phase="upgraded"),
        pytest_tool.run(worktree, phase="upgraded"),
        coverage.run(worktree, phase="upgraded"),
        git_ops.diff(worktree),
    )
    evidence = RepositoryEvidence(ruff=r, pytest=p, coverage=c, git_diff=d)
    return {
        "upgraded_evidence": evidence,
        "status": "fixing",
        "trace": append_trace(
            state,
            trace(
                "diagnoser",
                started,
                inputs_summary=f"worktree: {worktree}",
                outputs_summary=(
                    f"ruff={len(r.findings)} pytest="
                    f"{p.passed}P/{p.failed}F/{p.errors}E"
                ),
            ),
        ),
    }


__all__ = ["run"]
