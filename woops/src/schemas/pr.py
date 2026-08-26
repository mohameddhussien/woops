"""PR payload + BranchName Pydantic types (frozen regex)."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator
from pydantic_extra_types import HttpUrl

from src.schemas.dataset import PackageLiteral

# ── BranchName (frozen regex) ──────────────────────────────────────
_BRANCH_NAME_RE = re.compile(r"^(fix|feat|chore|refactor|docs|test|ci)/[a-z0-9._-]+$")


class BranchName(str):
    """A validated `{type}/{branch-name}` string.

    Validated at the IO boundary — before any GitHub MCP call.
    """

    @classmethod
    def __get_validators__(cls):  # type: ignore[override]
        yield cls.validate

    @classmethod
    def validate(cls, v: object) -> BranchName:
        if not isinstance(v, str):
            raise TypeError(f"BranchName must be a string, got {type(v).__name__}")
        if not _BRANCH_NAME_RE.match(v):
            raise ValueError(
                f"Invalid BranchName: {v!r}. "
                f"Must match {_BRANCH_NAME_RE.pattern!r} "
                f"(one of fix/feat/chore/refactor/docs/test/ci followed by a slug)."
            )
        return cls(v)


# ── PR payload sub-models ──────────────────────────────────────────
class DependencyChange(BaseModel):
    package: PackageLiteral
    from_version: str
    to_version: str
    source_url: str = ""  # HttpUrl | ""


class AnalysisBlock(BaseModel):
    affected_apis: list[str] = Field(default_factory=list)
    call_sites: int = 0
    coverage_pct: float | None = None


class SandboxBlock(BaseModel):
    build_passed: bool
    tests_passed: int = 0
    tests_failed: int = 0
    duration_s: float = 0.0
    failures: list[str] = Field(default_factory=list)


class AIFixEntry(BaseModel):
    file: str
    rationale: str
    diff: str = ""


# ── PRPayload (frozen) ─────────────────────────────────────────────
class PRPayload(BaseModel):
    group: Literal["A", "B", "C"]
    risk_score: int = Field(ge=0, le=100)
    dependency_changes: list[DependencyChange]
    analysis: AnalysisBlock
    sandbox: SandboxBlock
    ai_fixes_applied: list[AIFixEntry] = Field(default_factory=list)
    verification_result: dict  # raw VerificationResult.model_dump()
    recommendation: Literal["READY_FOR_REVIEW", "NEEDS_WORK"]
    branch_name: BranchName
    evidence_links: list[HttpUrl] = Field(default_factory=list)
    body_markdown: str = Field(min_length=1)

    @field_validator("body_markdown")
    @classmethod
    def _validate_body_sections(cls, v: str) -> str:
        """Enforce the required section headers."""
        required = [
            "## Dependency Upgrade",
            "## Analysis",
            "## Sandbox",
            "## AI fixes applied",
            "## Verification",
            "## Recommendation",
            "## Evidence",
        ]
        missing = [h for h in required if h not in v]
        if missing:
            raise ValueError(
                f"PR body missing required section(s): {missing}. "
                f"Body must include every section in {required}."
            )
        return v


__all__ = [
    "AIFixEntry",
    "AnalysisBlock",
    "BranchName",
    "DependencyChange",
    "PRPayload",
    "SandboxBlock",
]
