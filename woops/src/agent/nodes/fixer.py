"""Fixer node — read FailureEvidence, ask LLM for a patch, apply it."""

from __future__ import annotations

import json
import re
import time

from src.agent.llm import get_llm
from src.agent.nodes import append_trace, trace
from src.agent.prompts import render as render_prompt
from src.agent.state import WoOpsState
from src.tools import git_ops


async def run(state: WoOpsState) -> dict:
    started = time.monotonic()
    ctx = state["upgrade_context"]
    worktree = state["worktree_path"]
    last_v = state.get("last_verification")

    iterations = (state.get("iterations", 0) or 0) + 1

    failure = {
        "new_ruff_count": len(last_v.ruff_new_findings) if last_v else 0,
        "new_test_failures": [
            {"test_id": f.test_id, "traceback_excerpt": f.traceback_excerpt}
            for f in (last_v.new_failures if last_v else [])
        ],
    }

    llm = get_llm("fixer", state.get("settings"))
    prompt = render_prompt(
        "fixer.j2",
        context_json=ctx.model_dump_json(indent=2),
        failure_json=json.dumps(failure, indent=2),
    )
    patches_applied: list[str] = []
    try:
        resp = await llm.ainvoke(prompt)
        text = resp.content if isinstance(resp.content, str) else str(resp.content)
        m = re.search(r"\{.*\}", text, re.DOTALL)
        if m:
            data = json.loads(m.group(0))
            for p in data.get("patches", []):
                result = await git_ops.apply_patch(worktree, p.get("diff", ""))
                if result.ok:
                    patches_applied.append(p.get("file", "?"))
    except Exception:
        pass

    return {
        "iterations": iterations,
        "status": "verifying",
        "trace": append_trace(
            state,
            trace(
                "fixer",
                started,
                llm_calls=1,
                inputs_summary=f"iter {iterations}, {len(failure['new_test_failures'])} failures",
                outputs_summary=f"applied {len(patches_applied)} patches",
            ),
        ),
    }


__all__ = ["run"]
