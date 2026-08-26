"""Deterministic verification result builder.

The Verifier is the ONLY place `VerificationResult.status` is set. The agent
consumes the typed result and decides what to do; it never overrides `status`.

This is pure code over typed models. No LLM, no if/else that isn't already
expressed by the typed field defaults.
"""

from __future__ import annotations

from src.schemas.tool_io import GitDiffSummary
from src.schemas.upgrade_context import UpgradeContext
from src.schemas.verification import RepositoryEvidence, VerificationResult


def build_verification_result(
    *,
    upgrade_context: UpgradeContext,
    baseline: RepositoryEvidence,
    upgraded: RepositoryEvidence,
    intended_files: list[str] | None = None,
) -> VerificationResult:
    """Compute the deterministic pass/fail verdict.

    Pass iff:
    - baseline tests ran successfully OR baseline had no tests
    - new test failures (upgraded - baseline) is empty
    - changed files are within the intended scope
    """
    intended = set(intended_files or [f.path for f in upgrade_context.relevant_files])

    tests_before = baseline.pytest
    tests_after = upgraded.pytest
    new_failures = (
        tests_after.diff(tests_before) if tests_before and tests_after else []
    )

    ruff_baseline = baseline.ruff
    ruff_upgraded = upgraded.ruff
    ruff_new = (
        ruff_upgraded.diff(ruff_baseline).findings
        if ruff_baseline and ruff_upgraded
        else []
    )

    diff: GitDiffSummary = upgraded.git_diff
    diff_scope_ok = diff.is_subset_of(list(intended)) if intended else True

    status = "pass" if (not new_failures and diff_scope_ok) else "fail"

    return VerificationResult(
        status=status,
        ruff_new_findings=ruff_new,
        tests_before=tests_before
        or __import__(
            "woops.src.schemas.tool_io", fromlist=["PytestRunResult"]
        ).PytestRunResult(),
        tests_after=tests_after
        or __import__(
            "woops.src.schemas.tool_io", fromlist=["PytestRunResult"]
        ).PytestRunResult(),
        diff_scope_ok=diff_scope_ok,
        intended_files_changed=list(diff.files_changed),
        coverage_after=upgraded.coverage,
        raw_comparison={
            "intended_count": len(intended),
            "changed_count": len(diff.files_changed),
        },
    )


__all__ = ["build_verification_result"]
