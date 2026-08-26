"""Reporter node — persist the run summary to outputs/agent_runs/<id>.json."""

from __future__ import annotations

import json
import time
from pathlib import Path

from src.agent.nodes import append_trace, trace
from src.agent.state import WoOpsState
from src.utils.redact import redact_secrets


async def run(state: WoOpsState) -> dict:
    started = time.monotonic()
    upgrade_id = state.get("upgrade_id", "woops-run")
    out_dir = Path("woops/outputs/agent_runs")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"{upgrade_id}.json"

    # Sanitize: redact secrets from any string field.
    safe_state = json.loads(json.dumps(state, default=str))
    safe_state = json.loads(redact_secrets(json.dumps(safe_state)))

    out_file.write_text(json.dumps(safe_state, indent=2, default=str), encoding="utf-8")
    return {
        "status": state.get("status", "done"),
        "trace": append_trace(
            state,
            trace("reporter", started, outputs_summary=f"saved → {out_file}"),
        ),
    }


__all__ = ["run"]
