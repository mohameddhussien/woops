"""Re-checker node — slimmed-down diagnoser (re-runs ruff + pytest)."""

from __future__ import annotations

import asyncio
import time

from src.agent.nodes import append_trace, trace
from src.agent.state import WoOpsState
from src.schemas.verification import RepositoryEvidence
from src.tools import coverage, git_ops, ruff
from src.tools import pytest as pytest_tool


async def run(state: WoOpsState) -> dict:
    started = time.monotonic()
    worktree = state["worktree_path"]
    r, p, c, d = await asyncio.gather(
        ruff.run(worktree, phase="upgraded"),
        pytest_tool.run(worktree, phase="upgraded"),
        coverage.run(worktree, phase="upgraded"),
        git_ops.diff(worktree),
    )
    evidence = RepositoryEvidence(ruff=r, pytest=p, coverage=c, git_diff=d)
    return {
        "upgraded_evidence": evidence,
        "trace": append_trace(
            state,
            trace(
                "re_checker", started, outputs_summary=f"pytest={p.passed}P/{p.failed}F"
            ),
        ),
    }


__all__ = ["run"]
