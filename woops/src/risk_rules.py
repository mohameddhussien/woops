"""WoOps deterministic risk scoring rules — SINGLE SOURCE OF TRUTH.

This module owns ALL scoring constants and logic:
    - version-jump weights
    - per-evidence-type weights and caps
    - risk-group thresholds
    - evidence-type mapping (dataset types -> scoring types)

Both ``notebooks/01_risk_scoring.ipynb`` and the future ``app/streamlit_app.py``
import from here. Change a weight HERE, nowhere else.

RULESET STATUS: POC / initial deterministic rules (Risk Scoring v1 draft).
The weights are heuristics for explainable prioritization, NOT statistically
validated values. Sensitivity analysis lives in the notebook; any tuning
happens here so every consumer stays in sync.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass, field
from typing import Any

from packaging.version import InvalidVersion, Version

# ---------------------------------------------------------------------------
# Ruleset identity — recorded in outputs so every CSV/result is traceable
# ---------------------------------------------------------------------------
RULESET_VERSION = "risk-scoring-v1.0"

# ---------------------------------------------------------------------------
# Evidence-type mapping
#
# The brief allows five scoring types:
#   breaking_change | security issue | deprecation | guide | other
# The current dataset additionally contains "fix" and "feature" entries.
# We conservatively fold both into "other" (weight 1, capped at 10).
# This mapping is itself part of the sensitivity analysis in the notebook.
# ---------------------------------------------------------------------------
KNOWN_TYPES = frozenset({"breaking_change", "security issue", "deprecation", "guide", "other"})
LOG_TYPE_MAP: dict[str, str] = {
    "fix": "other",
    "feature": "other",
}

# ---------------------------------------------------------------------------
# Weights (§7 of the plan)
# ---------------------------------------------------------------------------
VERSION_JUMP_WEIGHTS: dict[str, int] = {
    "major": 30,
    "minor": 15,
    "patch": 5,
}

TYPE_WEIGHTS: dict[str, int] = {
    "breaking_change": 10,
    "security issue": 8,
    "deprecation": 6,
    "guide": 3,
    "other": 1,
}

# Caps per component (§7). None = uncapped.
TYPE_CAPS: dict[str, int | None] = {
    "breaking_change": 40,
    "security issue": 24,
    "deprecation": 18,
    "guide": 9,
    "other": 10,
}
VERSION_RISK_CAP: int | None = None  # max version jump contributes 30 anyway

SCORE_MIN, SCORE_MAX = 0, 100  # final clamp

# ---------------------------------------------------------------------------
# Risk grouping thresholds (§8) — initial, NOT statistically validated
# ---------------------------------------------------------------------------
GROUP_A_MIN = 60  # score >= 60        -> A (High)
GROUP_B_MIN = 30  # 30 <= score < 60   -> B (Medium)
# otherwise                          -> C (Low)

PLURAL_LABELS: dict[str, str] = {
    "breaking_change": "breaking change(es)",
    "security issue": "security issue(s)",
    "deprecation": "deprecation(s)",
    "guide": "migration guide(s)",
    "other": "other change(s)",
}

_ATTR_FOR_TYPE: dict[str, str] = {
    "breaking_change": "breaking_change",
    "security issue": "security_issue",
    "deprecation": "deprecation",
    "guide": "guide",
    "other": "other",
}


def _attr_for(scored_type: str) -> str:
    """Field name on ScenarioCounts for a scored type."""
    return _ATTR_FOR_TYPE[scored_type]


# ---------------------------------------------------------------------------
# Version handling
# ---------------------------------------------------------------------------
def parse_version(version: str) -> Version:
    """Parse a version string, raising a clear error for unparseable input."""
    try:
        return Version(str(version))
    except InvalidVersion as exc:
        raise ValueError(f"Unparseable version string: {version!r}") from exc


def upgrade_type(from_version: str, to_version: str) -> str:
    """Classify the jump as 'major' | 'minor' | 'patch'.

    Compares (major, minor) of both endpoints:
      major changed            -> major
      same major, minor up     -> minor
      same major+minor         -> patch  (covers x.y.z -> x.y.z' and 6.1 -> 6.1.x)
    Downgrades or equal versions raise -- they are not valid upgrade scenarios.
    """
    old, new = parse_version(from_version), parse_version(to_version)
    if new < old:
        raise ValueError(f"Not an upgrade: {old} -> {new}")
    if new.major > old.major:
        return "major"
    if new.minor > old.minor:
        return "minor"
    return "patch"


def normalize_log_type(log_type: str, *, strict: bool = True) -> str:
    """Map a raw dataset log type onto a known scoring type."""
    if log_type in KNOWN_TYPES:
        return log_type
    mapped = LOG_TYPE_MAP.get(log_type)
    if mapped is not None:
        return mapped
    if strict:
        raise ValueError(
            f"Unknown log type {log_type!r}. Known: {sorted(KNOWN_TYPES)}, "
            f"mapped: {sorted(LOG_TYPE_MAP)}. Extend LOG_TYPE_MAP in risk_rules.py."
        )
    return "other"


# ---------------------------------------------------------------------------
# Scenario model
# ---------------------------------------------------------------------------
@dataclass
class ScenarioCounts:
    """Evidence counts for one upgrade scenario, after type normalization."""

    breaking_change: int = 0
    security_issue: int = 0
    deprecation: int = 0
    guide: int = 0
    other: int = 0
    total_logs: int = 0
    unmapped_types: dict[str, int] = field(default_factory=dict)

    def get(self, scored_type: str) -> int:
        return getattr(self, _attr_for(scored_type))

    def increment(self, scored_type: str) -> None:
        setattr(self, _attr_for(scored_type), self.get(scored_type) + 1)


@dataclass
class ScoreResult:
    """Full explainable scoring outcome for one upgrade scenario."""

    repository: str
    package: str
    current_version: str
    target_version: str
    upgrade_kind: str
    counts: ScenarioCounts
    version_risk: int
    component_risk: dict[str, int]          # per-type capped contributions
    total_score: int                        # clamped to [SCORE_MIN, SCORE_MAX]
    raw_total: int                          # pre-clamp sum (== total unless clamped hit)
    group: str                              # 'A' | 'B' | 'C'
    reasons: list[str]
    ruleset_version: str = RULESET_VERSION


# ---------------------------------------------------------------------------
# Counting
# ---------------------------------------------------------------------------
def count_evidence(logs: list[dict[str, Any]], *, strict: bool = True) -> ScenarioCounts:
    """Count normalized evidence types across a scenario's logs.

    Each log must have 'type'; missing types count as 'other' but emit a warning.
    With strict=False, unknown types are counted under 'other' and recorded in
    ``unmapped_types`` instead of raising.
    """
    counts = ScenarioCounts()
    for i, log in enumerate(logs):
        raw = log.get("type")
        if raw is None:
            warnings.warn(f"log[{i}] has no 'type'; counting as 'other'")
            raw = "other"
        try:
            t = normalize_log_type(raw, strict=strict)
        except ValueError:
            if strict:
                raise
            counts.unmapped_types[raw] = counts.unmapped_types.get(raw, 0) + 1
            t = "other"
        counts.increment(t)
        counts.total_logs += 1
    return counts


# ---------------------------------------------------------------------------
# Core scoring -- works on plain numbers so the UI never needs raw JSON
# ---------------------------------------------------------------------------
def capped_component(count: int, scored_type: str) -> tuple[int, bool]:
    """Return (capped_contribution, cap_was_applied) for one evidence type."""
    contribution = count * TYPE_WEIGHTS[scored_type]
    cap = TYPE_CAPS[scored_type]
    if cap is not None and contribution > cap:
        return cap, True
    return contribution, False


def score_components(upgrade_kind: str, counts: ScenarioCounts) -> tuple[int, dict[str, int], list[str]]:
    """Compute version risk + per-type capped components + human-readable reasons."""
    if upgrade_kind not in VERSION_JUMP_WEIGHTS:
        raise ValueError(f"Unknown upgrade kind: {upgrade_kind!r}")

    version_risk = VERSION_JUMP_WEIGHTS[upgrade_kind]
    reasons = [f"{upgrade_kind.capitalize()} version upgrade (+{version_risk})"]

    components: dict[str, int] = {}
    for scored_type in ("breaking_change", "security issue", "deprecation", "guide", "other"):
        n = counts.get(scored_type)
        value, was_capped = capped_component(n, scored_type)
        components[scored_type] = value
        if n == 0:
            continue
        line = f"{n} {PLURAL_LABELS[scored_type]} (+{value})"
        if was_capped:
            line += f" [capped; uncapped would be +{n * TYPE_WEIGHTS[scored_type]}]"
        reasons.append(line)

    return version_risk, components, reasons


def assign_group(score: int) -> str:
    """Group A/B/C per the initial thresholds. NOT statistically validated."""
    if score >= GROUP_A_MIN:
        return "A"
    if score >= GROUP_B_MIN:
        return "B"
    return "C"


def score_counts(
    repository: str,
    package: str,
    from_version: str,
    to_version: str,
    counts: ScenarioCounts,
) -> ScoreResult:
    """Score one scenario from pre-computed counts (pure, no I/O)."""
    kind = upgrade_type(from_version, to_version)
    version_risk, components, reasons = score_components(kind, counts)
    raw_total = version_risk + sum(components.values())
    total = max(SCORE_MIN, min(SCORE_MAX, raw_total))
    if total != raw_total:
        reasons.append(f"Final score clamped to {SCORE_MAX} (raw sum was {raw_total})")
    return ScoreResult(
        repository=repository,
        package=package,
        current_version=from_version,
        target_version=to_version,
        upgrade_kind=kind,
        counts=counts,
        version_risk=version_risk,
        component_risk=components,
        total_score=total,
        raw_total=raw_total,
        group=assign_group(total),
        reasons=reasons,
    )


def score_scenario(scenario: dict[str, Any], *, strict: bool = True) -> ScoreResult:
    """Score one scenario dict: {'name', 'fromVersion', 'toVersion', 'logs'}."""
    counts = count_evidence(scenario.get("logs", []), strict=strict)
    return score_counts(
        repository=str(scenario.get("repository", "")),
        package=str(scenario.get("name", "")),
        from_version=str(scenario["fromVersion"]),
        to_version=str(scenario["toVersion"]),
        counts=counts,
    )


def score_dataset(dataset: dict[str, Any], *, strict: bool = True) -> list[ScoreResult]:
    """Score every scenario in {'repositories': [{'repository', 'packages': [...]}]}."""
    results: list[ScoreResult] = []
    for repo in dataset.get("repositories", []):
        for pkg in repo.get("packages", []):
            enriched = {**pkg, "repository": repo.get("repository", "")}
            results.append(score_scenario(enriched, strict=strict))
    return results
