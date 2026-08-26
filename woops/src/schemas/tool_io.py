"""Tool IO + LangGraph state schemas. Typed wrappers for ruff, pytest, git, MCP."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


# ── Generic shell wrapper ──────────────────────────────────────────
class ToolRunResult(BaseModel):
    command: str
    exit_code: int
    stdout: str = ""
    stderr: str = ""
    duration_s: float = 0.0
    timed_out: bool = False

    @property
    def ok(self) -> bool:
        return self.exit_code == 0 and not self.timed_out


# ── Ruff findings ──────────────────────────────────────────────────
class RuffFinding(BaseModel):
    file: str
    line: int
    column: int
    rule: str
    message: str
    severity: Literal["error", "warning", "info"] = "error"
    fixability: Literal["always", "unsafe", "none"] = "none"


class RuffRunResult(BaseModel):
    findings: list[RuffFinding] = Field(default_factory=list)
    phase: Literal["baseline", "upgraded"] = "upgraded"
    raw: dict = Field(default_factory=dict)

    def diff(self, baseline: RuffRunResult) -> RuffRunResult:
        """Return the findings present in self but not in baseline."""
        base_keys = {(f.file, f.line, f.column, f.rule) for f in baseline.findings}
        new = [
            f
            for f in self.findings
            if (f.file, f.line, f.column, f.rule) not in base_keys
        ]
        return RuffRunResult(findings=new, phase=self.phase, raw=self.raw)


# ── Pytest results ─────────────────────────────────────────────────
class PytestFailure(BaseModel):
    test_id: str
    traceback_excerpt: str
    duration_s: float = 0.0


class PytestRunResult(BaseModel):
    passed: int = 0
    failed: int = 0
    errors: int = 0
    skipped: int = 0
    duration_s: float = 0.0
    failures: list[PytestFailure] = Field(default_factory=list)

    @property
    def total(self) -> int:
        return self.passed + self.failed + self.errors + self.skipped

    def diff(self, baseline: PytestRunResult) -> list[PytestFailure]:
        """Tests that newly fail in self but not in baseline."""
        base_ids = {f.test_id for f in baseline.failures}
        return [f for f in self.failures if f.test_id not in base_ids]


# ── Coverage results ───────────────────────────────────────────────
class CoverageRunResult(BaseModel):
    statements: int = 0
    covered: int = 0
    percent: float = 0.0
    missing_lines: list[int] = Field(default_factory=list)
    files: dict[str, float] = Field(default_factory=dict)  # path -> percent

    def diff(self, baseline: CoverageRunResult) -> CoverageRunResult:
        new_pct = max(0.0, self.percent - baseline.percent)
        return CoverageRunResult(
            statements=self.statements,
            covered=self.covered,
            percent=new_pct,
            missing_lines=self.missing_lines,
            files=self.files,
        )


# ── Git summary ────────────────────────────────────────────────────
class GitDiffSummary(BaseModel):
    files_changed: list[str] = Field(default_factory=list)
    insertions: int = 0
    deletions: int = 0

    def is_subset_of(self, intended: list[str]) -> bool:
        """True iff every changed file is in the intended set."""
        intended_set = set(intended)
        return set(self.files_changed).issubset(intended_set)


# ── GitHub MCP call record ─────────────────────────────────────────
class GitHubMCPCallRecord(BaseModel):
    tool: str
    arguments: dict = Field(default_factory=dict)
    response_summary: str = ""
    response_id: str | None = None
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat())


# ── Plan step (Planner output) ────────────────────────────────────
class PlanStep(BaseModel):
    step_id: str
    intent: str
    target_files: list[str] = Field(default_factory=list)
    acceptance_signal: Literal["tests_pass", "ruff_clean", "diff_minimal", "manual"] = (
        "tests_pass"
    )
    rationale: str = ""


# ── Trace entry (append-only audit log) ────────────────────────────
class TraceEntry(BaseModel):
    node: str
    started_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    duration_ms: int = 0
    inputs_summary: str = ""
    outputs_summary: str = ""
    tool_calls: list[GitHubMCPCallRecord] = Field(default_factory=list)
    llm_calls: int = 0
    status: Literal["ok", "warn", "error"] = "ok"
    note: str = ""


__all__ = [
    "CoverageRunResult",
    "GitDiffSummary",
    "GitHubMCPCallRecord",
    "PlanStep",
    "PytestFailure",
    "PytestRunResult",
    "RuffFinding",
    "RuffRunResult",
    "ToolRunResult",
    "TraceEntry",
]
