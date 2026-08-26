# AI Workflow Rules

How agents (and humans) build WoOps: workflow, scoping, ownership, and source rules.

## Before any task

1. Read the context files listed in `AGENTS.md` (overview → architecture → contracts → standards
   → this file → implementation rules → progress tracker).
2. Check `context/progress-tracker.md` for current phase and open items.
3. Never redesign the project from scratch. Never skip phases. Never jump ahead to the agent.

## Build workflow

- Work **one phase at a time**, in the order defined in `implementation-rules.md`.
- Each phase ends with: working code/notebook + updated progress tracker + a short
  "what to test next" note.
- Prefer the smallest end-to-end slice that demonstrates the phase over deep work on one component.
- Do not introduce a technology unless a stated problem requires it (see non-goals in
  `project-overview.md`).

## Scoping rules

- If a change alters architecture, scope, or standards → update the relevant context file **first**,
  then implement.
- Do not modify the frozen experimental matrix (packages/versions) under any circumstances.
- Do not replace deterministic logic with ML, and do not call deterministic logic "ML".
  The risk score is a transparent formula; say so in every demo and document.
- Custom static analysis (AST/LibCST/Pyright) is forbidden until a real scenario demonstrates that
  Ruff + pytest + coverage cannot provide required evidence.

## Source rules (evidence integrity)

Priority order for dependency evidence:
1. Official migration/upgrade guides, docs, changelogs, release notes, security advisories.
2. Official repository artifacts (`CHANGELOG.md`, `CHANGES.rst`, GitHub releases).
3. Other authoritative sources only when official ones lack the information — preserve actual URL.

Hard rules:
- Every log carries `description, source, sourceUrl, type, version`.
- Never invent a changelog entry, CVE, migration instruction, source URL, or version assignment.
- If information cannot be verified → omit it rather than guess.
- No post-target-release information may enter the dataset.

## LLM usage rules

- LLM extracts/classifies unstructured text (changelogs, failures) into structured output.
- LLM never decides: priority score, group, feasibility status, or verification pass/fail.
- Deterministic retrieval first ("static-context RAG"): filter the frozen JSON by package +
  `(from, to]` interval before building any prompt. No vector DB in the PoC.
- Minimize LLM calls and token usage; send the compact Upgrade Context, never whole files/repo.

## Ownership

Every module has one named owner who can explain it live during evaluation
(Phase 2 ownership check). Record ownership in `progress-tracker.md` as modules land.

## After every meaningful change

1. Update `context/progress-tracker.md` (phase status, decisions, open items).
2. Run/execute whatever was built to verify it works — do not assume success from missing output.
3. Note explicitly what to test next and what the next implementation step is.