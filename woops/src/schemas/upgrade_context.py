"""Upgrade Context — the typed agent input (deterministically assembled)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from src.schemas.dataset import LogEntry, PackageLiteral, VersionJump


class UpgradeSpec(BaseModel):
    """The dependency + version pair being upgraded."""

    package: PackageLiteral
    from_version: str
    to_version: str
    strategy: VersionJump


class RiskSummary(BaseModel):
    """Embed of risk_rules.py output."""

    score: int = Field(ge=0, le=100)
    group: Literal["A", "B", "C"]
    reasons: list[str] = Field(default_factory=list)
    ruleset: str = "risk-scoring-v1.0"


class EvidenceItem(BaseModel):
    """A piece of evidence (with provenance)."""

    description: str = Field(min_length=1)
    source: str
    source_url: str = ""  # HttpUrl | ""
    type: str
    version: str


class RelevantFile(BaseModel):
    path: str
    reason: str
    excerpt: str = ""


class RelevantTest(BaseModel):
    path: str
    test_id: str
    last_status: Literal["passed", "failed", "error", "skipped", "unknown"] = "unknown"
    traceback_excerpt: str = ""


class UpgradeContext(BaseModel):
    """The complete, compact, typed input the agent sees.

    Built deterministically by `evidence_retrieval.build_upgrade_context`.
    """

    upgrade: UpgradeSpec
    risk: RiskSummary
    dependency_evidence: list[LogEntry] = Field(default_factory=list)
    application_evidence: list[EvidenceItem] = Field(default_factory=list)
    static_evidence: list[EvidenceItem] = Field(default_factory=list)
    runtime_evidence: list[EvidenceItem] = Field(default_factory=list)
    historical_evidence: list[EvidenceItem] = Field(default_factory=list)
    relevant_files: list[RelevantFile] = Field(default_factory=list)
    relevant_tests: list[RelevantTest] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)


__all__ = [
    "EvidenceItem",
    "RelevantFile",
    "RelevantTest",
    "RiskSummary",
    "UpgradeContext",
    "UpgradeSpec",
]
