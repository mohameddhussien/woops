"""Generic async shell wrapper used by every tool.

Returns a typed `ToolRunResult` with stdout / stderr truncated to
`Settings.woops_max_tool_output_bytes`. No business logic.
"""

from __future__ import annotations

import asyncio
import time
from pathlib import Path

from src.config import get_settings
from src.schemas.tool_io import ToolRunResult


async def run(
    cmd: list[str],
    *,
    cwd: str | Path | None = None,
    timeout: float = 300.0,
    env: dict[str, str] | None = None,
) -> ToolRunResult:
    """Run a subprocess asynchronously and return a typed ToolRunResult.

    Output is truncated to `Settings.woops_max_tool_output_bytes` per stream.
    """
    settings = get_settings()
    cap = settings.woops_max_tool_output_bytes

    cwd_str = str(cwd) if cwd else None
    started = time.monotonic()
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=cwd_str,
            env=env,
        )
        try:
            stdout_b, stderr_b = await asyncio.wait_for(
                proc.communicate(), timeout=timeout
            )
        except TimeoutError:
            proc.kill()
            await proc.wait()
            return ToolRunResult(
                command=" ".join(cmd),
                exit_code=-1,
                stdout="",
                stderr=f"timeout after {timeout}s",
                duration_s=time.monotonic() - started,
                timed_out=True,
            )
        stdout = stdout_b.decode("utf-8", errors="replace")[:cap]
        stderr = stderr_b.decode("utf-8", errors="replace")[:cap]
        return ToolRunResult(
            command=" ".join(cmd),
            exit_code=proc.returncode or 0,
            stdout=stdout,
            stderr=stderr,
            duration_s=time.monotonic() - started,
            timed_out=False,
        )
    except FileNotFoundError as e:
        return ToolRunResult(
            command=" ".join(cmd),
            exit_code=127,
            stdout="",
            stderr=str(e),
            duration_s=time.monotonic() - started,
            timed_out=False,
        )


__all__ = ["run"]
