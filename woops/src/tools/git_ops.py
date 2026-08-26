"""Git wrappers — worktree, diff, log."""

from __future__ import annotations

import re
from pathlib import Path

from src.schemas.tool_io import GitDiffSummary, ToolRunResult
from src.tools.shell import run as run_cmd


async def worktree_add(
    repo_url: str,
    branch: str,
    path: str,
    *,
    default_branch: str = "main",
) -> ToolRunResult:
    """Create a worktree at <path> for the new <branch> off <default_branch>."""
    cmd = [
        "git",
        "clone",
        "--depth",
        "50",
        "-b",
        default_branch,
        repo_url,
        path,
    ]
    res = await run_cmd(cmd, timeout=120.0)
    if not res.ok:
        return res
    # Create and checkout the new branch
    return await run_cmd(
        ["git", "-C", path, "checkout", "-b", branch],
        timeout=30.0,
    )


async def worktree_remove(path: str) -> ToolRunResult:
    return await run_cmd(["git", "worktree", "remove", "--force", path], timeout=30.0)


async def diff(worktree_path: str) -> GitDiffSummary:
    """Return a typed summary of the working-tree diff."""
    name_only = await run_cmd(["git", "diff", "--name-only"], cwd=Path(worktree_path))
    numstat = await run_cmd(["git", "diff", "--numstat"], cwd=Path(worktree_path))
    files = [f for f in name_only.stdout.splitlines() if f.strip()]
    insertions = deletions = 0
    for line in numstat.stdout.splitlines():
        m = re.match(r"(\d+)\s+(\d+)\s+", line)
        if m:
            insertions += int(m.group(1))
            deletions += int(m.group(2))
    return GitDiffSummary(
        files_changed=files,
        insertions=insertions,
        deletions=deletions,
    )


async def log(
    worktree_path: str, *, range_: str = "HEAD~5..HEAD", max_count: int = 5
) -> ToolRunResult:
    return await run_cmd(
        ["git", "log", f"--max-count={max_count}", "--oneline", range_],
        cwd=Path(worktree_path),
    )


async def read_file(worktree_path: str, relative_path: str) -> ToolRunResult:
    """Read a file from the worktree."""
    return await run_cmd(["cat", relative_path], cwd=Path(worktree_path))


async def apply_patch(worktree_path: str, diff_text: str) -> ToolRunResult:
    """Apply a unified diff to the worktree.

    The agent is responsible for generating the diff; this wrapper just runs
    `git apply --check` first, then `git apply`.
    """
    check = await run_cmd(
        ["git", "apply", "--check"],
        cwd=Path(worktree_path),
        env={"GIT_PAGER": "cat"},
    )
    # We can't easily pipe stdin via create_subprocess_exec; use a temp file.
    import tempfile

    with tempfile.NamedTemporaryFile("w", suffix=".patch", delete=False) as f:
        f.write(diff_text)
        patch_path = f.name
    try:
        check2 = await run_cmd(
            ["git", "apply", "--check", patch_path],
            cwd=Path(worktree_path),
        )
        if not check2.ok:
            return check2
        return await run_cmd(
            ["git", "apply", patch_path],
            cwd=Path(worktree_path),
        )
    finally:
        Path(patch_path).unlink(missing_ok=True)


async def commit_all(worktree_path: str, message: str) -> ToolRunResult:
    """Stage everything and commit with the given message."""
    await run_cmd(["git", "add", "-A"], cwd=Path(worktree_path))
    return await run_cmd(
        ["git", "commit", "-m", message],
        cwd=Path(worktree_path),
    )


__all__ = [
    "apply_patch",
    "commit_all",
    "diff",
    "log",
    "read_file",
    "worktree_add",
    "worktree_remove",
]
