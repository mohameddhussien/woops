"""Verification schemas — the deterministic parser's output."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from src.schemas.tool_io import (
    CoverageRunResult,
    GitDiffSummary,
    PytestFailure,
    PytestRunResult,
    RuffFinding,
    RuffRunResult,
)


class VerificationResult(BaseModel):
    """The deterministic pass/fail verdict. Set by the parser, not the LLM."""

    status: Literal["pass", "fail"]
    ruff_new_findings: list[RuffFinding] = Field(default_factory=list)
    tests_before: PytestRunResult = Field(default_factory=PytestRunResult)
    tests_after: PytestRunResult = Field(default_factory=PytestRunResult)
    diff_scope_ok: bool = True
    intended_files_changed: list[str] = Field(default_factory=list)
    coverage_after: CoverageRunResult | None = None
    raw_comparison: dict = Field(default_factory=dict)

    @property
    def new_failures(self) -> list[PytestFailure]:
        return self.tests_after.diff(self.tests_before)


class FailureEvidence(BaseModel):
    """Structured failure package fed back to the agent on `status == "fail"`."""

    new_ruff: list[RuffFinding] = Field(default_factory=list)
    new_test_failures: list[PytestFailure] = Field(default_factory=list)
    tracebacks: list[str] = Field(default_factory=list)
    scope_violations: list[str] = Field(default_factory=list)


class RepositoryEvidence(BaseModel):
    """Bundle of tool outputs from a single Diagnoser / Re-checker pass."""

    ruff: RuffRunResult | None = None
    pytest: PytestRunResult | None = None
    coverage: CoverageRunResult | None = None
    runtime_errors: list[str] = Field(default_factory=list)
    git_diff: GitDiffSummary = Field(default_factory=GitDiffSummary)
    relevant_files: list[str] = Field(default_factory=list)


__all__ = [
    "FailureEvidence",
    "RepositoryEvidence",
    "VerificationResult",
]
