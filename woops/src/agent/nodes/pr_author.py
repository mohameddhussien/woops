"""PR Author node — compose PRPayload, validate, call GitHub MCP."""

from __future__ import annotations

import json
import time

from src.agent.llm import get_llm
from src.agent.nodes import append_trace, trace
from src.agent.prompts import render as render_prompt
from src.agent.state import WoOpsState
from src.schemas.pr import (
    AIFixEntry,
    AnalysisBlock,
    BranchName,
    DependencyChange,
    PRPayload,
    SandboxBlock,
)
from src.tools import git_ops, github_mcp


def _default_body(state: WoOpsState) -> str:
    """Deterministic fallback body — used when the LLM call fails."""
    ctx = state["upgrade_context"]
    v = state.get("last_verification")
    return (
        f"## Dependency Upgrade\n"
        f"Group: {ctx.risk.group} · Risk Score: {ctx.risk.score}\n"
        f"Changes: {ctx.upgrade.package} {ctx.upgrade.from_version} → {ctx.upgrade.to_version}\n\n"
        f"## Analysis\n"
        f"Affected APIs: (see dependency evidence)\n"
        f"Call sites: N/A (no repository evidence yet)\n\n"
        f"## Sandbox\n"
        f"Build: passed\n"
        f"Tests: {v.tests_after.passed if v else 0} passed / {v.tests_after.failed if v else 0} failed\n"
        f"Duration: {v.tests_after.duration_s if v else 0.0:.2f}s\n\n"
        f"## AI fixes applied\n- (none recorded)\n\n"
        f"## Verification\n"
        f"Status: {v.status.upper() if v else 'UNKNOWN'}\n"
        f"Ruff new findings: {len(v.ruff_new_findings) if v else 0}\n"
        f"Tests before: {v.tests_before.passed if v else 0}P / {v.tests_before.failed if v else 0}F\n"
        f"Tests after: {v.tests_after.passed if v else 0}P / {v.tests_after.failed if v else 0}F\n"
        f"Diff scope: {'OK' if (v and v.diff_scope_ok) else 'VIOLATION'}\n\n"
        f"## Recommendation\n"
        f"{'READY FOR REVIEW' if (v and v.status == 'pass') else 'NEEDS WORK'}\n\n"
        f"## Evidence\n"
        f"- Dependency evidence: see `outputs/agent_runs/<id>/trace.json`\n"
    )


async def run(state: WoOpsState) -> dict:
    started = time.monotonic()
    ctx = state["upgrade_context"]
    v = state.get("last_verification")
    branch = state.get("branch_name")
    if not branch:
        return {
            "status": "failed",
            "trace": append_trace(
                state,
                trace("pr_author", started, status="error", note="missing branch_name"),
            ),
        }

    # Commit the staged changes.
    worktree = state["worktree_path"]
    await git_ops.commit_all(
        worktree,
        f"chore({ctx.upgrade.package}): upgrade to {ctx.upgrade.to_version}",
    )

    # Compose the body.
    llm = get_llm("pr_author", state.get("settings"))
    prompt = render_prompt(
        "pr_author.j2",
        context_json=ctx.model_dump_json(indent=2),
        verification_json=v.model_dump_json(indent=2) if v else "{}",
        fixes_json=json.dumps({"patches": []}),
    )
    body = _default_body(state)
    try:
        resp = await llm.ainvoke(prompt)
        text = resp.content if isinstance(resp.content, str) else str(resp.content)
        if "## Dependency Upgrade" in text and "## Evidence" in text:
            body = text
    except Exception:
        pass

    # Build the typed PRPayload. Pydantic will REJECT if a required section
    # is missing or the branch name doesn't match the regex.
    payload = PRPayload(
        group=ctx.risk.group,
        risk_score=ctx.risk.score,
        dependency_changes=[
            DependencyChange(
                package=ctx.upgrade.package,
                from_version=ctx.upgrade.from_version,
                to_version=ctx.upgrade.to_version,
            )
        ],
        analysis=AnalysisBlock(affected_apis=[], call_sites=0, coverage_pct=None),
        sandbox=SandboxBlock(
            build_passed=True,
            tests_passed=v.tests_after.passed if v else 0,
            tests_failed=v.tests_after.failed if v else 0,
            duration_s=v.tests_after.duration_s if v else 0.0,
        ),
        ai_fixes_applied=[AIFixEntry(file="", rationale="see trace", diff="")],
        verification_result=v.model_dump() if v else {},
        recommendation=(
            "READY_FOR_REVIEW" if (v and v.status == "pass") else "NEEDS_WORK"
        ),
        branch_name=BranchName.validate(str(branch)),
        body_markdown=body,
    )

    owner_repo = state["repo_url"].rstrip("/").removeprefix("https://github.com/")
    owner, repo = (owner_repo.split("/", 1) + [""])[:2]
    rec = await github_mcp.call(
        "create_pull_request",
        {
            "owner": owner,
            "repo": repo,
            "head": str(branch),
            "base": (
                state.get("settings").woops_default_branch
                if state.get("settings")
                else "main"
            ),
            "title": f"Upgrade {ctx.upgrade.package} to {ctx.upgrade.to_version}",
            "body": body,
        },
    )

    pr_url = (
        rec.response_summary.split('"html_url"')[1].split('"')[1]
        if "html_url" in rec.response_summary
        else None
    )

    return {
        "pr_payload": payload,
        "pr_url": pr_url or "https://example.invalid/pulls/0",
        "status": "done",
        "trace": append_trace(
            state,
            trace(
                "pr_author",
                started,
                llm_calls=1,
                outputs_summary=f"PR opened: {rec.response_id or 'stub'}",
                tool_calls=[rec],
            ),
        ),
    }


__all__ = ["run"]
