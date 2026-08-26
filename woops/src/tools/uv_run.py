"""uv wrapper — sync, add, run."""

from __future__ import annotations

from pathlib import Path

from src.schemas.tool_io import ToolRunResult
from src.tools.shell import run as run_cmd


async def sync(worktree_path: str) -> ToolRunResult:
    """Run `uv sync --frozen` in the worktree."""
    return await run_cmd(
        ["uv", "sync", "--frozen"], cwd=Path(worktree_path), timeout=300.0
    )


async def add(worktree_path: str, package: str, version: str) -> ToolRunResult:
    """Run `uv add <package>==<version>` in the worktree."""
    return await run_cmd(
        ["uv", "add", f"{package}=={version}"],
        cwd=Path(worktree_path),
        timeout=300.0,
    )


async def run(worktree_path: str, command: list[str]) -> ToolRunResult:
    """Run an arbitrary command via `uv run`."""
    return await run_cmd(
        ["uv", "run", *command],
        cwd=Path(worktree_path),
        timeout=600.0,
    )


__all__ = ["add", "run", "sync"]
