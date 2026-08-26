"""LangGraph state TypedDict for the WoOps spectral graph."""

from __future__ import annotations

from typing import Literal, TypedDict

from src.config import Settings
from src.schemas.pr import BranchName, PRPayload
from src.schemas.tool_io import PlanStep, TraceEntry
from src.schemas.upgrade_context import UpgradeContext
from src.schemas.verification import RepositoryEvidence, VerificationResult


class WoOpsState(TypedDict, total=False):
    """The single typed state that flows through every LangGraph node."""

    # Inputs (set once at graph start)
    upgrade_id: str
    upgrade_context: UpgradeContext
    repo_url: str  # for the worktree
    intended_files: list[str]  # scope for the Verifier

    # Tool handles / config (set once)
    settings: Settings

    # Plan (set by Planner)
    plan: list[PlanStep]

    # Branch + worktree (set by Brancher + Sandboxer)
    branch_name: BranchName | None
    worktree_path: str | None

    # Evidence (set by Diagnoser / Re-checker)
    baseline_evidence: RepositoryEvidence | None
    upgraded_evidence: RepositoryEvidence | None

    # Verification (set by Verifier)
    last_verification: VerificationResult | None
    iterations: int

    # PR (set by PR Author)
    pr_payload: PRPayload | None
    pr_url: str | None

    # Status
    status: Literal[
        "planning",
        "branching",
        "sandboxing",
        "diagnosing",
        "fixing",
        "verifying",
        "pr_authoring",
        "done",
        "needs_work",
        "failed",
    ]

    # Trace (append-only)
    trace: list[TraceEntry]


__all__ = ["WoOpsState"]
