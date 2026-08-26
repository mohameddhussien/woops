"""Node helpers shared by every LangGraph node."""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any

from src.agent.state import WoOpsState
from src.schemas.tool_io import TraceEntry


def trace(node_name: str, started: float, **fields: Any) -> TraceEntry:
    """Build a TraceEntry capturing this node's run."""
    return TraceEntry(
        node=node_name,
        started_at=datetime.utcfromtimestamp(started).isoformat(),
        duration_ms=int((time.monotonic() - started) * 1000),
        **fields,
    )


def append_trace(state: WoOpsState, entry: TraceEntry) -> list[TraceEntry]:
    """Return a new trace list with the entry appended (LangGraph immutability)."""
    return [*state.get("trace", []), entry]


__all__ = ["append_trace", "trace"]
