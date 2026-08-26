"""Coverage wrapper — returns a typed `CoverageRunResult`.

Uses `coverage report --format=json` for structured output.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from src.schemas.tool_io import CoverageRunResult
from src.tools.shell import run as run_cmd


async def run(
    worktree_path: str,
    *,
    phase: Literal["baseline", "upgraded"] = "upgraded",
) -> CoverageRunResult:
    """Run coverage report in the worktree."""
    res = await run_cmd(
        ["coverage", "report", "--format=json"],
        cwd=Path(worktree_path),
    )
    if not res.ok or not res.stdout.strip():
        return CoverageRunResult()
    try:
        data = json.loads(res.stdout)
        totals = data.get("totals", {})
        files = {
            f: float(v.get("percent_covered", 0.0))
            for f, v in data.get("files", {}).items()
        }
        return CoverageRunResult(
            statements=totals.get("num_statements", 0),
            covered=totals.get("covered_lines", 0),
            percent=float(totals.get("percent_covered", 0.0)),
            missing_lines=[],
            files=files,
        )
    except (json.JSONDecodeError, KeyError, TypeError):
        return CoverageRunResult()


__all__ = ["run"]
