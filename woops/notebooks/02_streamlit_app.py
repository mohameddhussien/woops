"""WoOps — Streamlit demo (Tailwind via CDN).

The graded artifact is the package + notebooks; this is the live-pitch
wrapper. Renders the risk dashboard from risk_rules.py, then runs the
LangGraph agent and shows a live trace + PR card.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import streamlit as st

# Make `woops` importable when running via `streamlit run` from the repo root.
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config import get_settings  # noqa: E402
from src.evidence_retrieval import build_upgrade_context  # noqa: E402
from src.risk_rules import score_dataset  # noqa: E402
from src.schemas.dataset import (
    DependencyDataset,
)

# ── Streamlit + Tailwind CDN setup (frozen) ────────────────────────
st.set_page_config(page_title="WoOps", page_icon="🔧", layout="wide")
st.markdown(
    '<script src="https://cdn.tailwindcss.com"></script>',
    unsafe_allow_html=True,
)


# ── Sidebar: settings (redacted) ──────────────────────────────────
with st.sidebar:
    st.markdown("### 🔧 WoOps")
    st.caption("Dependency Upgrade Intelligence")
    settings = get_settings()
    with st.expander("Settings (redacted)"):
        st.json(settings.redacted())


# ── Header ──────────────────────────────────────────────────────────
st.markdown(
    """
<div class="rounded-2xl border border-slate-800 bg-slate-900/60 p-6 shadow-lg">
  <h1 class="text-2xl font-bold text-slate-100">WoOps</h1>
  <p class="text-sm text-slate-400">
    Dependency Upgrade Intelligence · Cairo 2026 DevOps Hackathon
  </p>
</div>
""",
    unsafe_allow_html=True,
)

# ── Load the frozen dataset ────────────────────────────────────────
DATA_PATH = ROOT / "woops" / "data" / "woops_dependency_logs.json"
if not DATA_PATH.exists():
    st.error(f"Dataset not found at {DATA_PATH}. Run the risk-scoring notebook first.")
    st.stop()

dataset = DependencyDataset.from_json_file(str(DATA_PATH))
results = score_dataset(
    {"repositories": [r.model_dump() for r in dataset.repositories]}
)

# ── Risk dashboard ─────────────────────────────────────────────────
st.markdown("## 📊 Risk Dashboard")

st.markdown(
    """
<div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
""",
    unsafe_allow_html=True,
)

group_color = {"A": "rose", "B": "amber", "C": "emerald"}
group_label = {"A": "High", "B": "Medium", "C": "Low"}

sorted_results = sorted(results, key=lambda r: -r.total_score)
for r in sorted_results[:18]:
    color = group_color[r.group]
    reasons_html = "".join(
        f'<li class="text-sm text-slate-300">{reason}</li>' for reason in r.reasons[:6]
    )
    st.markdown(
        f"""
<div class="rounded-xl border border-{color}-500/40 bg-slate-900/60 p-5 shadow-lg">
  <div class="flex items-center justify-between">
    <div>
      <h3 class="text-lg font-semibold text-slate-100">{r.package}</h3>
      <p class="text-sm text-slate-400">{r.current_version} → {r.target_version} ·
         <span class="text-{color}-400">{r.upgrade_kind.capitalize()}</span></p>
    </div>
    <div class="text-right">
      <p class="text-3xl font-bold text-{color}-400">{r.total_score}</p>
      <p class="text-xs uppercase tracking-wider text-{color}-400/80">
        Group {r.group} · {group_label[r.group]}
      </p>
    </div>
  </div>
  <ul class="mt-4 space-y-1">
    {reasons_html}
  </ul>
</div>
""",
        unsafe_allow_html=True,
    )

st.markdown("</div>", unsafe_allow_html=True)

# ── Agent run ──────────────────────────────────────────────────────
st.markdown("## 🤖 Agent Run")

repo_url = st.text_input(
    "Repository URL",
    value="https://github.com/example/repo",
    help="Any GitHub URL. In demo mode (no GITHUB_TOKEN) the MCP calls are stubbed.",
)

col1, col2 = st.columns(2)
with col1:
    package = st.selectbox(
        "Package", ["pydantic", "django", "flask", "numpy", "pandas", "sqlalchemy"]
    )
with col2:
    target = st.selectbox(
        "Target version (frozen matrix)",
        ["2.13.4", "6.1", "3.1.3", "2.5.2", "3.0.5", "2.0.52", "6.0.8"],
    )

# Find the matching baseline from the dataset
baseline_version = None
for repo in dataset.repositories:
    for pkg in repo.packages:
        if pkg.name == package and pkg.toVersion == target:
            baseline_version = pkg.fromVersion
            break

if not baseline_version:
    st.warning(f"No frozen-matrix scenario for {package} → {target}.")
    st.stop()

st.success(f"Scenario: **{package} {baseline_version} → {target}**")

# Build the typed UpgradeContext
uc = build_upgrade_context(
    dataset,
    package=package,  # type: ignore[arg-type]
    from_version=baseline_version,
    to_version=target,
    intended_files=["pyproject.toml"],
    token_budget=get_settings().woops_token_budget,
)

st.markdown("### Upgrade Context (typed)")
with st.expander("View UpgradeContext JSON"):
    st.json(uc.model_dump())


async def _run() -> dict:
    # Imported lazily so missing LLM keys don't break the dashboard.
    from src.agent import run_agent

    return await run_agent(
        upgrade_context=uc,
        repo_url=repo_url,
        intended_files=["pyproject.toml", f"src/{package}.py"],
    )


if st.button("🚀 Run agent", type="primary"):
    placeholder = st.empty()
    with placeholder.container():
        st.info("Running agent… this may take a minute for free LLM models.")
        try:
            final = asyncio.run(_run())
        except Exception as e:
            st.error(f"Agent run failed: {e!s}")
            st.stop()

    st.success("Run complete.")

    # Status pill
    status = final.get("status", "?")
    pill_color = (
        "emerald"
        if status == "done"
        else ("amber" if status == "needs_work" else "rose")
    )
    st.markdown(
        f'<span class="inline-block px-3 py-1 rounded-full bg-{pill_color}-500/20 '
        f'text-{pill_color}-400 font-semibold">Status: {status}</span>',
        unsafe_allow_html=True,
    )

    # Trace
    st.markdown("### Trace")
    for entry in final.get("trace", []):
        st.markdown(
            f"- **{entry.node}** · {entry.duration_ms} ms · {entry.outputs_summary}"
        )

    # PR
    if final.get("pr_url"):
        st.markdown("### Pull Request")
        st.markdown(
            f"[Open PR]({final['pr_url']}) on branch `{final.get('branch_name', '?')}`"
        )
        payload = final.get("pr_payload")
        if payload is not None:
            with st.expander("PR body"):
                st.markdown(payload.body_markdown)
