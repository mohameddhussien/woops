"""Pytest wrapper — returns a typed `PytestRunResult`.

Uses `--tb=line` to keep tracebacks short. If `pytest-json-report` is
available we read the JSON; otherwise we fall back to parsing stdout.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Literal

from src.schemas.tool_io import PytestFailure, PytestRunResult
from src.tools.shell import run as run_cmd


def _parse_stdout_fallback(stdout: str) -> PytestRunResult:
    """Best-effort parser for `pytest -q --tb=line` output."""
    passed = failed = errors = skipped = 0
    failures: list[PytestFailure] = []
    # Example summary: "5 passed, 2 failed, 1 error in 1.23s"
    summary = re.search(
        r"=+\s*([\d]+ passed)?(,\s*)?([\d]+ failed)?(,\s*)?([\d]+ error)?(,\s*)?([\d]+ skipped)?\s+in\s+([\d.]+)s",
        stdout,
    )
    if summary:
        groups = summary.groups()
        for g in groups[:-1]:
            if g and "passed" in g:
                passed = int(g.split()[0])
            elif g and "failed" in g:
                failed = int(g.split()[0])
            elif g and "error" in g:
                errors = int(g.split()[0])
            elif g and "skipped" in g:
                skipped = int(g.split()[0])
        try:
            duration = float(groups[-1] or 0.0)
        except ValueError:
            duration = 0.0
    else:
        duration = 0.0

    # Try to extract FAILED lines
    for m in re.finditer(r"FAILED\s+(\S+)\s+-+\s*(.+?)(?:\n|$)", stdout):
        failures.append(
            PytestFailure(
                test_id=m.group(1),
                traceback_excerpt=m.group(2).strip()[:500],
            )
        )
    return PytestRunResult(
        passed=passed,
        failed=failed,
        errors=errors,
        skipped=skipped,
        duration_s=duration,
        failures=failures,
    )


async def run(
    worktree_path: str,
    *,
    phase: Literal["baseline", "upgraded"] = "upgraded",
) -> PytestRunResult:
    """Run pytest in the worktree."""
    cmd = ["pytest", "-q", "--tb=line", "--no-header", "-rN"]
    res = await run_cmd(cmd, cwd=Path(worktree_path), timeout=600.0)
    # Try JSON report (via env var if pytest-json-report is installed)
    json_path = Path(worktree_path) / ".woops_pytest.json"
    if json_path.exists():
        try:
            data = json.loads(json_path.read_text(encoding="utf-8"))
            summary = data.get("summary", {})
            failures = []
            for t in data.get("tests", []):
                if t.get("outcome") in ("failed", "error"):
                    call = t.get("call", {})
                    failures.append(
                        PytestFailure(
                            test_id=t.get("nodeid", ""),
                            traceback_excerpt=(call.get("longrepr", "") or "")[:500],
                            duration_s=call.get("duration", 0.0) or 0.0,
                        )
                    )
            return PytestRunResult(
                passed=summary.get("passed", 0),
                failed=summary.get("failed", 0),
                errors=summary.get("error", 0),
                skipped=summary.get("skipped", 0),
                duration_s=data.get("duration", 0.0),
                failures=failures,
            )
        except (json.JSONDecodeError, KeyError):
            pass
    return _parse_stdout_fallback(res.stdout)


__all__ = ["run"]
