"""Planner node — decompose UpgradeContext into ordered PlanSteps."""

from __future__ import annotations

import json
import re
import time

from src.agent.llm import get_llm
from src.agent.nodes import append_trace, trace
from src.agent.prompts import render as render_prompt
from src.agent.state import WoOpsState
from src.schemas.tool_io import PlanStep


async def run(state: WoOpsState) -> dict:
    started = time.monotonic()
    ctx = state["upgrade_context"]
    llm = get_llm("planner", state.get("settings"))
    prompt = render_prompt(
        "planner.j2",
        context_json=ctx.model_dump_json(indent=2),
    )
    try:
        resp = await llm.ainvoke(prompt)
        text = resp.content if isinstance(resp.content, str) else str(resp.content)
        m = re.search(r"\{.*\}", text, re.DOTALL)
        steps_data = json.loads(m.group(0)).get("steps", []) if m else []
    except Exception as e:
        # Free-tier models sometimes return malformed JSON; fall back to a
        # deterministic single-step plan.
        steps_data = [
            {
                "step_id": "s1",
                "intent": f"Upgrade {ctx.upgrade.package} from {ctx.upgrade.from_version} to {ctx.upgrade.to_version}",
                "target_files": [f.path for f in ctx.relevant_files]
                or ["pyproject.toml"],
                "acceptance_signal": "tests_pass",
                "rationale": f"Fallback deterministic plan: {e!s}"[:200],
            }
        ]
    plan = [PlanStep(**s) for s in steps_data][:4]
    return {
        "plan": plan,
        "status": "branching",
        "trace": append_trace(
            state,
            trace(
                "planner",
                started,
                llm_calls=1,
                inputs_summary=str(ctx.upgrade),
                outputs_summary=f"{len(plan)} plan steps",
            ),
        ),
    }


__all__ = ["run"]
