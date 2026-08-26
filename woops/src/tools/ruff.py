"""Ruff wrapper — returns a typed `RuffRunResult`."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from src.schemas.tool_io import RuffFinding, RuffRunResult
from src.tools.shell import run as run_cmd


async def run(
    worktree_path: str,
    *,
    phase: Literal["baseline", "upgraded"] = "upgraded",
    rules: list[str] | None = None,
) -> RuffRunResult:
    """Run `ruff check --output-format=json` in the worktree."""
    cmd = ["ruff", "check", ".", "--output-format=json"]
    if rules:
        cmd.extend(["--select", ",".join(rules)])
    cmd.extend(["--no-fix"])
    res = await run_cmd(cmd, cwd=Path(worktree_path))
    findings: list[RuffFinding] = []
    if res.ok and res.stdout.strip():
        try:
            data = json.loads(res.stdout)
            for item in data:
                findings.append(
                    RuffFinding(
                        file=item.get("filename", ""),
                        line=item.get("location", {}).get("row", 0),
                        column=item.get("location", {}).get("column", 0),
                        rule=item.get("code", ""),
                        message=item.get("message", ""),
                        severity=item.get("severity", "error"),
                        fixability=(
                            item.get("fix", {}).get("applicability", "none")
                            if item.get("fix")
                            else "none"
                        ),
                    )
                )
        except json.JSONDecodeError:
            pass
    return RuffRunResult(findings=findings, phase=phase, raw={"stderr": res.stderr})


__all__ = ["run"]
