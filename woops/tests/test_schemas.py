"""Schema tests — BranchName, PRPayload body validator, package literal."""

import pytest
from pydantic import ValidationError
from src.schemas.dataset import LogEntry
from src.schemas.pr import BranchName, PRPayload


class TestBranchName:
    def test_valid_fix(self):
        assert (
            str(BranchName.validate("fix/pydantic-2-upgrade"))
            == "fix/pydantic-2-upgrade"
        )

    def test_valid_chore(self):
        assert (
            str(BranchName.validate("chore/bump-pandas-3.0.5"))
            == "chore/bump-pandas-3.0.5"
        )

    def test_valid_feat(self):
        assert str(BranchName.validate("feat/add-fastapi")) == "feat/add-fastapi"

    @pytest.mark.parametrize(
        "bad",
        [
            "random-name",  # no type prefix
            "Fix/pydantic",  # uppercase
            "fix/pydantic 2",  # space in slug
            "fix/PYDANTIC",  # uppercase slug
            "fix/",  # empty slug
            "fix",  # no slash
            "wip/pydantic",  # invalid type
            "fix/pydantic/extra",  # extra slash
        ],
    )
    def test_invalid(self, bad):
        with pytest.raises(ValueError):
            BranchName.validate(bad)


class TestPRPayloadBodyValidator:
    REQUIRED_SECTIONS = [  # noqa: RUF012
        "## Dependency Upgrade",
        "## Analysis",
        "## Sandbox",
        "## AI fixes applied",
        "## Verification",
        "## Recommendation",
        "## Evidence",
    ]

    def _valid_body(self) -> str:
        return "\n".join(s + "\nbody" for s in self.REQUIRED_SECTIONS)

    def test_all_sections_present(self):
        PRPayload(
            group="A",
            risk_score=80,
            dependency_changes=[],
            analysis={},
            sandbox={"build_passed": True},
            verification_result={},
            recommendation="READY_FOR_REVIEW",
            branch_name="fix/test",
            body_markdown=self._valid_body(),
        )

    def test_missing_section_rejected(self):
        body = "\n".join(
            s + "\nbody" for s in self.REQUIRED_SECTIONS[:-1]
        )  # missing ## Evidence
        with pytest.raises(ValidationError) as exc:
            PRPayload(
                group="A",
                risk_score=80,
                dependency_changes=[],
                analysis={},
                sandbox={"build_passed": True},
                verification_result={},
                recommendation="READY_FOR_REVIEW",
                branch_name="fix/test",
                body_markdown=body,
            )
        assert "## Evidence" in str(exc.value)


class TestLogEntry:
    def test_valid_entry(self):
        e = LogEntry(
            description="Breaking API change in foo()",
            source="changelog",
            sourceUrl="https://example.com",
            type="breaking_change",
            version="2.0.0",
        )
        assert e.type == "breaking_change"

    def test_empty_source_url_kept(self):
        e = LogEntry(
            description="No URL available",
            source="commit_msg",
            sourceUrl="",
            type="fix",
            version="2.0.1",
        )
        assert e.sourceUrl == ""

    def test_invalid_version_rejected(self):
        with pytest.raises(ValidationError):
            LogEntry(
                description="x",
                source="changelog",
                sourceUrl="",
                type="fix",
                version="not.a.version",
            )
