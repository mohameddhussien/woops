"""Dependency detector — typed Pydantic output.

Parses `requirements.txt`, `pyproject.toml`, and `Pipfile` for the supported
packages (pydantic, django, flask, numpy, pandas, sqlalchemy) and returns a
typed `RepositoryDependencies` model.

100% deterministic. No LLM. No HTTP. Reads from local filesystem only — the
agent uses the GitHub MCP tools to read files from a remote repo and passes
the contents in.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from packaging.version import InvalidVersion, Version

from src.schemas.dataset import (
    SUPPORTED_PACKAGES,
    ManifestRef,
    PackageLiteral,
    PackageMatch,
    RepositoryDependencies,
    UnknownDependency,
    VersionJump,
)

# ── Matrix (frozen) ────────────────────────────────────────────────
_MATRIX: dict[tuple[PackageLiteral, str], tuple[str, VersionJump]] = {
    # repo-1 (Major)
    ("pydantic", "1.10.26"): ("2.13.4", "major"),
    ("django", "5.2.17"): ("6.1", "major"),
    ("flask", "2.3.3"): ("3.1.3", "major"),
    ("numpy", "1.26.4"): ("2.5.2", "major"),
    ("pandas", "2.3.3"): ("3.0.5", "major"),
    ("sqlalchemy", "1.4.54"): ("2.0.52", "major"),
    # repo-2 (Minor)
    ("pydantic", "2.0.0"): ("2.13.4", "minor"),
    ("django", "6.0.0"): ("6.1", "minor"),
    ("flask", "3.0.0"): ("3.1.3", "minor"),
    ("numpy", "2.0.0"): ("2.5.2", "minor"),
    ("pandas", "3.0.0"): ("3.0.5", "minor"),
    ("sqlalchemy", "2.0.0"): ("2.0.52", "minor"),
    # repo-3 (Patch)
    ("pydantic", "2.13.0"): ("2.13.4", "patch"),
    ("django", "6.0.0"): ("6.0.8", "patch"),
    ("flask", "3.1.0"): ("3.1.3", "patch"),
    ("numpy", "2.5.0"): ("2.5.2", "patch"),
    ("pandas", "3.0.0"): ("3.0.5", "patch"),
    ("sqlalchemy", "2.0.0"): ("2.0.52", "patch"),
}


# ── Manifest parsers ──────────────────────────────────────────────
_REQ_RE = re.compile(r"^([A-Za-z0-9_.\-]+)\s*([=<>!~]=?|@)\s*([^\s;#]+)?\s*$")


def _parse_requirements(text: str) -> list[tuple[str, str, str | None]]:
    """Return list of (name, op, version_or_None) tuples."""
    out: list[tuple[str, str, str | None]] = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or line.startswith("-"):
            continue
        m = _REQ_RE.match(line)
        if m:
            out.append((m.group(1).lower(), m.group(2), m.group(3)))
    return out


def _parse_pyproject(text: str) -> list[tuple[str, str, str | None]]:
    """Parse dependencies from pyproject.toml (PEP 621)."""
    if sys.version_info >= (3, 11):
        import tomllib
    else:
        import tomli as tomllib  # type: ignore
    data = tomllib.loads(text)
    deps = data.get("project", {}).get("dependencies", []) or []
    out: list[tuple[str, str, str | None]] = []
    for dep in deps:
        m = _REQ_RE.match(dep.strip())
        if m:
            out.append((m.group(1).lower(), m.group(2), m.group(3)))
    # also [tool.poetry.dependencies]
    poetry = data.get("tool", {}).get("poetry", {}).get("dependencies", {}) or {}
    for name, val in poetry.items():
        if name.lower() == "python":
            continue
        if isinstance(val, str):
            m = _REQ_RE.match(f"{name}=={val.lstrip('^~')}")
            if m:
                out.append((m.group(1).lower(), m.group(2), m.group(3)))
        elif isinstance(val, dict):
            ver = val.get("version")
            if isinstance(ver, str):
                m = _REQ_RE.match(f"{name}=={ver.lstrip('^~')}")
                if m:
                    out.append((m.group(1).lower(), m.group(2), m.group(3)))
    return out


# ── Public API ─────────────────────────────────────────────────────
def detect_dependencies(
    repo_path: str | Path,
    *,
    default_branch: str = "main",
) -> RepositoryDependencies:
    """Detect supported dependencies in a local repository path."""
    repo = Path(repo_path)
    manifests: list[ManifestRef] = []
    matches: list[PackageMatch] = []
    unknowns: list[UnknownDependency] = []
    other: list[str] = []

    # requirements.txt
    req = repo / "requirements.txt"
    if req.exists():
        manifests.append(ManifestRef(path="requirements.txt", kind="requirements.txt"))
        for name, op, ver in _parse_requirements(
            req.read_text(encoding="utf-8", errors="replace")
        ):
            _classify(
                name,
                ver,
                op,
                ManifestRef(path="requirements.txt", kind="requirements.txt"),
                matches,
                unknowns,
                other,
            )

    # pyproject.toml
    pyp = repo / "pyproject.toml"
    if pyp.exists():
        manifests.append(ManifestRef(path="pyproject.toml", kind="pyproject.toml"))
        try:
            for name, op, ver in _parse_pyproject(
                pyp.read_text(encoding="utf-8", errors="replace")
            ):
                _classify(
                    name,
                    ver,
                    op,
                    ManifestRef(path="pyproject.toml", kind="pyproject.toml"),
                    matches,
                    unknowns,
                    other,
                )
        except Exception:
            unknowns.append(
                UnknownDependency(
                    name="<unparseable>",
                    reason="unparseable_manifest",
                    manifest=ManifestRef(path="pyproject.toml", kind="pyproject.toml"),
                )
            )

    # Pipfile
    pipfile = repo / "Pipfile"
    if pipfile.exists():
        manifests.append(ManifestRef(path="Pipfile", kind="Pipfile"))
        for line in pipfile.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if line.startswith("[") or not line or "=" not in line:
                continue
            name = line.split("=", 1)[0].strip().strip("\"'").lower()
            val = (
                line.split("=", 1)[1]
                .split("#")[0]
                .strip()
                .strip("\"'")
                .replace("*", "")
            )
            if name in SUPPORTED_PACKAGES:
                op = "==" if val and val != "" else "unpinned"
                _classify(
                    name,
                    val or None,
                    op,
                    ManifestRef(path="Pipfile", kind="Pipfile"),
                    matches,
                    unknowns,
                    other,
                )

    return RepositoryDependencies(
        repository=str(repo),
        default_branch=default_branch,
        manifests_found=manifests,
        packages=matches,
        other_dependencies=other,
        unknowns=unknowns,
    )


def _classify(
    name: str,
    version: str | None,
    op: str,
    source: ManifestRef,
    matches: list[PackageMatch],
    unknowns: list[UnknownDependency],
    other: list[str],
) -> None:
    if name not in SUPPORTED_PACKAGES:
        if name and name not in other:
            other.append(name)
        return
    if not version or op == "unpinned":
        unknowns.append(
            UnknownDependency(name=name, reason="unpinned", manifest=source)
        )
        return
    # Normalize version
    try:
        v = Version(version)
    except InvalidVersion:
        unknowns.append(
            UnknownDependency(name=name, reason="unpinned", manifest=source)
        )
        return
    key = (name, v.base_version)  # type: ignore[arg-type]
    if key in _MATRIX:
        to_v, strategy = _MATRIX[key]
        matches.append(
            PackageMatch(
                package=name,  # type: ignore[arg-type]
                current_version=str(v),
                to_version=to_v,
                strategy=strategy,
                source_manifest=source,
            )
        )
    else:
        unknowns.append(
            UnknownDependency(name=name, reason="not_in_matrix", manifest=source)
        )


__all__ = ["_MATRIX", "detect_dependencies"]
