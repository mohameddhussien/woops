"""Dataset schemas — the frozen evidence input + typed detector output."""

from __future__ import annotations

from typing import Literal

from packaging.version import InvalidVersion, Version
from pydantic import BaseModel, Field, field_validator

# ── Literals (frozen) ──────────────────────────────────────────────
PackageLiteral = Literal["pydantic", "django", "flask", "numpy", "pandas", "sqlalchemy"]
SUPPORTED_PACKAGES: tuple[str, ...] = (
    "pydantic",
    "django",
    "flask",
    "numpy",
    "pandas",
    "sqlalchemy",
)

LogSource = Literal[
    "changelog",
    "release_notes",
    "package_source",
    "security_advisory",
    "commit_msg",
    "docs",
]

LogType = Literal[
    "breaking_change",
    "security_issue",
    "deprecation",
    "guide",
    "fix",
    "feature",
    "other",
]

VersionJump = Literal["major", "minor", "patch"]


# ── Frozen dataset (read-only) ──────────────────────────────────────
class LogEntry(BaseModel):
    """One piece of dependency evidence. Provenance is mandatory."""

    description: str = Field(min_length=1)
    source: LogSource
    sourceUrl: str = Field(default="", description="URL or '' if unavailable")
    type: LogType
    version: str

    @field_validator("version")
    @classmethod
    def _parse_version(cls, v: str) -> str:
        try:
            Version(v)
        except InvalidVersion as e:
            raise ValueError(f"Unparseable version: {v!r}") from e
        return v

    @field_validator("sourceUrl")
    @classmethod
    def _validate_source_url(cls, v: str) -> str:
        # Empty string is the explicit "no URL" marker; not None.
        if v is None:
            raise ValueError("sourceUrl must be a string, never None")
        return v


class PackageRecord(BaseModel):
    name: PackageLiteral
    fromVersion: str
    toVersion: str
    logs: list[LogEntry] = Field(min_length=0)


class RepositoryBlock(BaseModel):
    repository: Literal["repo-1", "repo-2", "repo-3"]
    packages: list[PackageRecord] = Field(min_length=0)


class DependencyDataset(BaseModel):
    """The frozen input — read-only."""

    repositories: list[RepositoryBlock] = Field(min_length=0)

    @classmethod
    def from_json_file(cls, path: str) -> DependencyDataset:
        import json
        from pathlib import Path

        return cls.model_validate(json.loads(Path(path).read_text(encoding="utf-8")))


# ── Typed detector output (Phase 9) ────────────────────────────────
class ManifestRef(BaseModel):
    path: str
    kind: Literal[
        "requirements.txt",
        "pyproject.toml",
        "Pipfile",
        "poetry.lock",
        "uv.lock",
        "unknown",
    ]


class PackageMatch(BaseModel):
    """A supported package detected in the user's repo and matched to the matrix."""

    package: PackageLiteral
    current_version: str | None  # None if unpinned
    to_version: str
    strategy: VersionJump
    source_manifest: ManifestRef
    evidence_count: int = 0

    @field_validator("to_version")
    @classmethod
    def _parse_to_version(cls, v: str) -> str:
        if v != "unknown":
            Version(v)  # parse to validate
        return v


class UnknownDependency(BaseModel):
    name: str
    reason: Literal[
        "unpinned",
        "ambiguous_range",
        "not_in_matrix",
        "unparseable_manifest",
    ]
    manifest: ManifestRef


class RepositoryDependencies(BaseModel):
    """The typed output of the dependency detector."""

    repository: str
    default_branch: str
    manifests_found: list[ManifestRef]
    packages: list[PackageMatch]
    other_dependencies: list[str]
    unknowns: list[UnknownDependency]


__all__ = [
    "SUPPORTED_PACKAGES",
    "DependencyDataset",
    "LogEntry",
    "LogSource",
    "LogType",
    "ManifestRef",
    "PackageLiteral",
    "PackageMatch",
    "PackageRecord",
    "RepositoryBlock",
    "RepositoryDependencies",
    "UnknownDependency",
    "VersionJump",
]
