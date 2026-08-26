"""Pydantic v2 schemas — validation only, no business logic.

Every model here is the typed IO contract for the rest of the codebase. If a
file in this package contains an `if/else`, it belongs in a different module.
"""

from src.schemas.dataset import (
    DependencyDataset,
    LogEntry,
    LogSource,
    LogType,
    PackageLiteral,
    PackageMatch,
    PackageRecord,
    RepositoryBlock,
    RepositoryDependencies,
    UnknownDependency,
    VersionJump,
)
from src.schemas.pr import (
    AIFixEntry,
    AnalysisBlock,
    BranchName,
    DependencyChange,
    PRPayload,
    SandboxBlock,
)
from src.schemas.tool_io import (
    CoverageRunResult,
    GitDiffSummary,
    GitHubMCPCallRecord,
    PlanStep,
    PytestFailure,
    PytestRunResult,
    RuffFinding,
    RuffRunResult,
    ToolRunResult,
    TraceEntry,
)
from src.schemas.upgrade_context import (
    EvidenceItem,
    RelevantFile,
    RelevantTest,
    UpgradeContext,
    UpgradeSpec,
)
from src.schemas.verification import (
    FailureEvidence,
    RepositoryEvidence,
    VerificationResult,
)

__all__ = [
    "AIFixEntry",
    # pr
    "AnalysisBlock",
    "BranchName",
    # tool_io
    "CoverageRunResult",
    "DependencyChange",
    # dataset
    "DependencyDataset",
    # upgrade_context
    "EvidenceItem",
    # verification
    "FailureEvidence",
    "GitDiffSummary",
    "GitHubMCPCallRecord",
    "LogEntry",
    "LogSource",
    "LogType",
    "PRPayload",
    "PackageLiteral",
    "PackageMatch",
    "PackageRecord",
    "PlanStep",
    "PytestFailure",
    "PytestRunResult",
    "RelevantFile",
    "RelevantTest",
    "RepositoryBlock",
    "RepositoryDependencies",
    "RepositoryEvidence",
    "RuffFinding",
    "RuffRunResult",
    "SandboxBlock",
    "ToolRunResult",
    "TraceEntry",
    "UnknownDependency",
    "UpgradeContext",
    "UpgradeSpec",
    "VerificationResult",
    "VersionJump",
]
