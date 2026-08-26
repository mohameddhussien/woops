"""Business logic tests — risk_rules + evidence_retrieval + verification."""

import pytest
from src.evidence_retrieval import filter_evidence, prioritize
from src.risk_rules import (
    RULESET_VERSION,
    ScenarioCounts,
    assign_group,
    score_counts,
    upgrade_type,
)
from src.schemas.dataset import (
    DependencyDataset,
    LogEntry,
    PackageRecord,
    RepositoryBlock,
)
from src.schemas.tool_io import (
    GitDiffSummary,
    PytestFailure,
    PytestRunResult,
)
from src.schemas.upgrade_context import (
    RiskSummary,
    UpgradeContext,
    UpgradeSpec,
)
from src.schemas.verification import RepositoryEvidence
from src.verification import build_verification_result


# ── risk_rules (frozen v1) ─────────────────────────────────────────
class TestRiskRules:
    def test_ruleset_version(self):
        assert RULESET_VERSION == "risk-scoring-v1.0"

    def test_upgrade_type_major(self):
        assert upgrade_type("1.10.0", "2.0.0") == "major"

    def test_upgrade_type_minor(self):
        assert upgrade_type("2.0.0", "2.5.0") == "minor"

    def test_upgrade_type_patch(self):
        assert upgrade_type("2.5.0", "2.5.2") == "patch"

    def test_upgrade_type_61_to_61x(self):
        # 6.1 → 6.1.x is a patch
        assert upgrade_type("6.1", "6.1.5") == "patch"

    def test_downgrade_rejected(self):
        with pytest.raises(ValueError):
            upgrade_type("2.0.0", "1.0.0")

    def test_group_a(self):
        assert assign_group(80) == "A"

    def test_group_b(self):
        assert assign_group(45) == "B"

    def test_group_c(self):
        assert assign_group(10) == "C"

    def test_score_saturates_at_100(self):
        # Huge major + many breaking
        counts = ScenarioCounts(
            breaking_change=99, security_issue=99, deprecation=99, guide=99, other=99
        )
        r = score_counts("pydantic", "pydantic", "1.0.0", "2.0.0", counts)
        assert r.total_score == 100
        assert r.group == "A"

    def test_pure_minor(self):
        # Pure 2.0.0 → 2.0.52, no breaking: 15 (minor)
        counts = ScenarioCounts(other=10)
        r = score_counts("pydantic", "pydantic", "2.0.0", "2.0.52", counts)
        assert r.version_risk == 15
        assert r.component_risk["other"] == 10
        assert r.total_score == 25  # 15 + 10


# ── evidence_retrieval ────────────────────────────────────────────
class TestEvidenceRetrieval:
    def _make_dataset(self) -> DependencyDataset:
        return DependencyDataset(
            repositories=[
                RepositoryBlock(
                    repository="repo-1",
                    packages=[
                        PackageRecord(
                            name="pydantic",
                            fromVersion="1.10.26",
                            toVersion="2.13.4",
                            logs=[
                                LogEntry(
                                    description="breaking 1",
                                    source="changelog",
                                    sourceUrl="",
                                    type="breaking_change",
                                    version="2.0.0",
                                ),
                                LogEntry(
                                    description="breaking 2",
                                    source="changelog",
                                    sourceUrl="",
                                    type="breaking_change",
                                    version="2.5.0",
                                ),
                                LogEntry(
                                    description="excluded: baseline",
                                    source="changelog",
                                    sourceUrl="",
                                    type="breaking_change",
                                    version="1.10.26",
                                ),
                            ],
                        ),
                    ],
                ),
            ]
        )

    def test_filter_interval_is_half_open(self):
        ds = self._make_dataset()
        logs = filter_evidence(ds, "pydantic", "1.10.26", "2.13.4")
        # 2.0.0 and 2.5.0 are in (1.10.26, 2.13.4]; 1.10.26 itself is excluded.
        versions = sorted(log.version for log in logs)
        assert "1.10.26" not in versions
        assert "2.0.0" in versions
        assert "2.5.0" in versions

    def test_prioritize_keeps_breaking_first(self):
        ds = self._make_dataset()
        logs = filter_evidence(ds, "pydantic", "1.10.26", "2.13.4")
        ordered = prioritize(logs, token_budget=10000)
        # All our logs are breaking_change so order is stable.
        assert all(log.type == "breaking_change" for log in ordered)


# ── verification ──────────────────────────────────────────────────
class TestVerification:
    def _uc(self) -> UpgradeContext:
        return UpgradeContext(
            upgrade=UpgradeSpec(
                package="pydantic",
                from_version="1.10.26",
                to_version="2.13.4",
                strategy="major",
            ),
            risk=RiskSummary(
                score=50, group="B", reasons=[], ruleset="risk-scoring-v1.0"
            ),
        )

    def test_pass_when_no_new_failures_and_scope_ok(self):
        baseline = RepositoryEvidence(
            pytest=PytestRunResult(passed=10, failed=0, duration_s=1.0),
            git_diff=GitDiffSummary(files_changed=["pyproject.toml"]),
        )
        upgraded = RepositoryEvidence(
            pytest=PytestRunResult(passed=10, failed=0, duration_s=1.1),
            git_diff=GitDiffSummary(files_changed=["pyproject.toml"]),
        )
        v = build_verification_result(
            upgrade_context=self._uc(),
            baseline=baseline,
            upgraded=upgraded,
            intended_files=["pyproject.toml"],
        )
        assert v.status == "pass"
        assert v.diff_scope_ok is True

    def test_fail_on_new_test_failure(self):
        baseline = RepositoryEvidence(
            pytest=PytestRunResult(passed=10, failed=0),
            git_diff=GitDiffSummary(),
        )
        upgraded = RepositoryEvidence(
            pytest=PytestRunResult(
                passed=9,
                failed=1,
                failures=[
                    PytestFailure(
                        test_id="tests/test_x.py::test_a", traceback_excerpt="boom"
                    )
                ],
            ),
            git_diff=GitDiffSummary(files_changed=["pyproject.toml"]),
        )
        v = build_verification_result(
            upgrade_context=self._uc(),
            baseline=baseline,
            upgraded=upgraded,
            intended_files=["pyproject.toml"],
        )
        assert v.status == "fail"
        assert len(v.new_failures) == 1

    def test_fail_on_out_of_scope(self):
        baseline = RepositoryEvidence(
            pytest=PytestRunResult(passed=10, failed=0),
            git_diff=GitDiffSummary(),
        )
        upgraded = RepositoryEvidence(
            pytest=PytestRunResult(passed=10, failed=0),
            git_diff=GitDiffSummary(files_changed=["secret.txt"]),
        )
        v = build_verification_result(
            upgrade_context=self._uc(),
            baseline=baseline,
            upgraded=upgraded,
            intended_files=["pyproject.toml"],
        )
        assert v.status == "fail"
        assert v.diff_scope_ok is False


# ── redact (secrets never leak) ────────────────────────────────────
class TestRedact:
    def test_redacts_token_assignment(self):
        from src.utils.redact import redact_secrets

        out = redact_secrets("Authorization: ghp_abc1234567890abcdef1234")
        assert "ghp_abc" not in out
        assert "REDACTED" in out

    def test_redacts_openai_key(self):
        from src.utils.redact import redact_secrets

        out = redact_secrets("OPENAI_API_KEY=sk-proj-abc123def456")
        assert "sk-proj" not in out
        assert "REDACTED" in out

    def test_idempotent(self):
        from src.utils.redact import redact_secrets

        a = redact_secrets("OPENAI_API_KEY=sk-abc123def456")
        b = redact_secrets(a)
        assert a == b

    def test_no_secret_unchanged(self):
        from src.utils.redact import redact_secrets

        assert redact_secrets("just a normal log line") == "just a normal log line"
