"""Deterministic evidence retrieval → typed UpgradeContext.

100% deterministic. No LLM. No vector DB. Filters the frozen JSON dataset by
package + `(fromVersion, to]` version interval, prioritizes by type, and
assembles a typed `UpgradeContext` for the agent.
"""

from __future__ import annotations

from collections.abc import Iterable

from packaging.version import Version

from src.risk_rules import score_scenario
from src.schemas.dataset import (
    DependencyDataset,
    LogEntry,
    PackageLiteral,
    VersionJump,
)
from src.schemas.upgrade_context import (
    EvidenceItem,
    RiskSummary,
    UpgradeContext,
    UpgradeSpec,
)

# Type-priority for retrieval (frozen)
_TYPE_PRIORITY: dict[str, int] = {
    "security_issue": 0,
    "breaking_change": 1,
    "deprecation": 2,
    "guide": 3,
    "other": 4,
    "fix": 5,
    "feature": 6,
}


def _version_in_interval(v: str, frm: Version, to: Version) -> bool:
    """Half-open interval: (from, to]."""
    try:
        return frm < Version(v) <= to
    except Exception:
        return False


def filter_evidence(
    dataset: DependencyDataset,
    package: PackageLiteral,
    from_version: str,
    to_version: str,
) -> list[LogEntry]:
    """Filter the dataset to logs for `package` in `(from, to]`."""
    frm = Version(from_version)
    to = Version(to_version)
    out: list[LogEntry] = []
    for repo in dataset.repositories:
        for pkg in repo.packages:
            if pkg.name != package:
                continue
            # The matrix baseline may differ from the requested from_version.
            # We still honor the requested interval (the agent's truth).
            for log in pkg.logs:
                if _version_in_interval(log.version, frm, to):
                    out.append(log)
    return out


def prioritize(
    evidence: Iterable[LogEntry], token_budget: int = 8000
) -> list[LogEntry]:
    """Sort by type priority, then drop lowest-priority items until under the budget.

    Truncation is by *count*, not by token count, because the typed model has
    no built-in tokenizer. The notebook's sensitivity test uses 8000 as the
    default; tune via `Settings.woops_token_budget`.
    """
    items = sorted(evidence, key=lambda e: (_TYPE_PRIORITY.get(e.type, 99), e.version))
    # Rough token estimate: 1 token ≈ 4 chars; budget in tokens.
    char_budget = token_budget * 4
    out: list[LogEntry] = []
    total = 0
    for item in items:
        cost = len(item.description) + len(item.sourceUrl) + len(item.version) + 16
        if total + cost > char_budget and out:
            break
        out.append(item)
        total += cost
    return out


def score_to_risk_summary(
    dataset: DependencyDataset,
    package: PackageLiteral,
    from_version: str,
    to_version: str,
) -> RiskSummary:
    """Compute the deterministic RiskSummary from the dataset."""
    # Find the scenario
    for repo in dataset.repositories:
        for pkg in repo.packages:
            if (
                pkg.name == package
                and pkg.fromVersion == from_version
                and pkg.toVersion == to_version
            ):
                result = score_scenario(
                    {
                        "name": package,
                        "fromVersion": from_version,
                        "toVersion": to_version,
                        "logs": [log.model_dump() for log in pkg.logs],
                    }
                )
                return RiskSummary(
                    score=result.total_score,
                    group=result.group,
                    reasons=result.reasons,
                    ruleset=result.ruleset_version,
                )
    # Not in matrix — return a neutral score
    return RiskSummary(
        score=0,
        group="C",
        reasons=["not in frozen matrix"],
        ruleset="risk-scoring-v1.0",
    )


def _classify_jump(from_version: str, to_version: str) -> VersionJump:
    frm = Version(from_version)
    to = Version(to_version)
    if to.major > frm.major:
        return "major"
    if to.minor > frm.minor:
        return "minor"
    return "patch"


def build_upgrade_context(
    dataset: DependencyDataset,
    package: PackageLiteral,
    from_version: str,
    to_version: str,
    application_evidence: list[EvidenceItem] | None = None,
    static_evidence: list[EvidenceItem] | None = None,
    runtime_evidence: list[EvidenceItem] | None = None,
    historical_evidence: list[EvidenceItem] | None = None,
    relevant_files: list | None = None,
    relevant_tests: list | None = None,
    constraints: list[str] | None = None,
    token_budget: int = 8000,
) -> UpgradeContext:
    """Assemble the typed UpgradeContext. Pure: same input → same output."""
    raw_logs = filter_evidence(dataset, package, from_version, to_version)
    prioritized = prioritize(raw_logs, token_budget=token_budget)
    risk = score_to_risk_summary(dataset, package, from_version, to_version)
    spec = UpgradeSpec(
        package=package,
        from_version=from_version,
        to_version=to_version,
        strategy=_classify_jump(from_version, to_version),
    )
    return UpgradeContext(
        upgrade=spec,
        risk=risk,
        dependency_evidence=prioritized,
        application_evidence=application_evidence or [],
        static_evidence=static_evidence or [],
        runtime_evidence=runtime_evidence or [],
        historical_evidence=historical_evidence or [],
        relevant_files=relevant_files or [],
        relevant_tests=relevant_tests or [],
        constraints=constraints or [],
    )


__all__ = [
    "build_upgrade_context",
    "filter_evidence",
    "prioritize",
    "score_to_risk_summary",
]
