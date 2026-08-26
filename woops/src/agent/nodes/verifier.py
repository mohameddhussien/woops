"""Verifier node — deterministic parser that sets VerificationResult.status."""

from __future__ import annotations

import time

from src.agent.nodes import append_trace, trace
from src.agent.state import WoOpsState
from src.schemas.verification import RepositoryEvidence
from src.verification import build_verification_result


async def run(state: WoOpsState) -> dict:
    started = time.monotonic()
    baseline: RepositoryEvidence = (
        state.get("baseline_evidence") or RepositoryEvidence()
    )
    upgraded: RepositoryEvidence = (
        state.get("upgraded_evidence") or RepositoryEvidence()
    )
    intended = state.get("intended_files") or [
        f.path for f in state["upgrade_context"].relevant_files
    ]
    result = build_verification_result(
        upgrade_context=state["upgrade_context"],
        baseline=baseline,
        upgraded=upgraded,
        intended_files=intended,
    )
    return {
        "last_verification": result,
        "status": "verifying",
        "trace": append_trace(
            state,
            trace(
                "verifier",
                started,
                outputs_summary=f"status={result.status} scope_ok={result.diff_scope_ok}",
            ),
        ),
    }


__all__ = ["run"]
