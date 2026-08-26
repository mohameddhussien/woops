# WoOps — Dependency Upgrade Intelligence

> **Cairo 2026 DevOps Hackathon · Track 2 — Accelerate Development with AI & DevOps**

WoOps is a **multi-agent LangGraph system** that performs a full dependency
upgrade end-to-end on a `{type}/{branch-name}` branch: planning, branching,
sandboxing, diagnosis, fix, verification, and PR authoring — all driven by
the agent through real, off-the-shelf tools.

**Architecture pivot (2026-08-26, frozen):** the **AI agent is the source of
truth for execution**. The deterministic layer is reduced to typed
validation (`src/schemas/`), evidence retrieval (`evidence_retrieval.py`),
risk scoring (`risk_rules.py`), context assembly (`context_builder.py`),
and the verification result parser (`verification.py`). The agent uses the
**official GitHub MCP server** (with `langchain_community.tools.github`
fallback) so the LLM can never hallucinate a branch, a file edit, or a PR
body — the Pydantic validators gate every action.

## Quick start

```bash
# 1. Install uv (the only pip use ever allowed)
pip install uv

# 2. Sync the environment
uv sync

# 3. Configure secrets
cp .env.example .env
# Edit .env: set OPENAI_API_KEY (use an OpenRouter free key).
# Optional: set GITHUB_TOKEN to enable real GitHub PRs.

# 4. Run the tests
uv run pytest

# 5. Launch the Streamlit app (with Tailwind via CDN)
uv run streamlit run woops/notebooks/02_streamlit_app.py
```

The Streamlit app shows the **risk dashboard** (from `risk_rules.py`) for
all 18 frozen-matrix scenarios, then runs the **LangGraph spectral graph**
on the selected package and renders a live trace + PR card.

## Repo layout

```
woops/
├── context/                       # 13 frozen .md files — read these first
│   ├── project-overview.md
│   ├── architecture-context.md
│   ├── data-contracts.md
│   ├── code-standards.md
│   ├── ai-workflow-rules.md
│   ├── implementation-rules.md
│   ├── progress-tracker.md
│   ├── competition-constraints.md
│   ├── ui-context.md
│   ├── packages-and-setup.md
│   └── feature-spec/
│       ├── 00-feature-roadmap.md
│       ├── agent-upgrade-fixer.md
│       ├── context-collection.md
│       ├── dependency-detection.md
│       ├── github-integration.md
│       ├── multi-agent-graph.md
│       ├── pr-creation.md
│       ├── risk-dashboard.md
│       ├── risk-scoring-grouping.md
│       ├── sandbox-execution.md
│       ├── static-context-rag.md
│       ├── verification-loop.md
│       └── config-and-secrets.md
├── data/
│   └── woops_dependency_logs.json  # frozen 18-scenario / 588-log dataset
├── notebooks/
│   ├── 01_risk_scoring.ipynb
│   └── 02_streamlit_app.py        # thin demo wrapper (Tailwind CDN)
├── outputs/                       # regenerable artifacts
├── src/                           # the package
│   ├── risk_rules.py              # frozen v1 scoring (deterministic)
│   ├── evidence_retrieval.py
│   ├── verification.py            # deterministic parser
│   ├── dependency_detection.py
│   ├── config.py                  # pydantic_settings
│   ├── schemas/                   # Pydantic v2 — validation only
│   ├── tools/                     # typed wrappers — IO only
│   ├── utils/                     # redaction, helpers
│   └── agent/                     # LangGraph spectral graph
│       ├── state.py
│       ├── edges.py               # pure routing
│       ├── llm.py
│       ├── graph.py
│       ├── prompts/               # Jinja templates
│       └── nodes/                 # planner, brancher, sandboxer, ...
└── tests/                         # business logic + IO contracts
```

## The LangGraph spectral graph

```
Planner → Brancher → Sandboxer → Diagnoser → Fixer → Re-checker → Verifier
                                                                    │
                ┌───────────────────────────────────────────────────┤
                ▼                                                   ▼
            PR Author                                        needs_work
                │                                                 │
                └─────────────────→ Reporter ←─────────────────────┘
                                       │
                                       ▼
                                      END
```

* **Source of truth for execution:** every node calls a typed tool wrapper.
* **No hand-rolled anything:** LangGraph `StateGraph`, Pydantic v2,
  `pydantic_settings`, the official GitHub MCP server, `ruff`, `pytest`,
  `coverage.py`, `uv`, `git`. Anti-hallucination by construction.
* **Deterministic verdict:** `VerificationResult.status` is set by
  `verification.py` from real exit codes; the LLM never writes it.
* **Branch convention:** `{type}/{branch-name}` enforced by the
  `BranchName` Pydantic regex `^(fix|feat|chore|refactor|docs|test|ci)/[a-z0-9._-]+$`.

## Free LLM by default

The prototype is wired to use **OpenRouter free models** by default
(`qwen/qwen-2.5-coder-32b-instruct:free` for planner/fixer/PR author). Get
a free key at <https://openrouter.ai/keys> and put it in `.env` as
`OPENAI_API_KEY`. Override the model via `LLM_MODEL_PLANNER` /
`LLM_MODEL_FIXER` / `LLM_MODEL_PR_AUTHOR` in `.env`. Other free alternatives
in `.env.example`:

* `google/gemini-2.0-flash-exp:free`
* `meta-llama/llama-3.3-70b-instruct:free`
* `mistralai/mistral-small-3.1-24b-instruct:free`

## Tests

```
uv run pytest
```

Tests focus on the high-value layers (schemas, business logic, edge
routing) per `code-standards.md`:

* `tests/test_schemas.py` — `BranchName` regex, `PRPayload` body validator
* `tests/test_business_logic.py` — `risk_rules`, `evidence_retrieval`,
  `verification`, `redact`
* `tests/test_config.py` — `Settings` defaults, `MissingSecretError`
* `tests/test_agent_edges.py` — `route_after_verify` routing table

## License

MIT.
