# Feature Roadmap

Index of feature specs (alphabetical). Each spec defines purpose, inputs/outputs, behavior,
boundaries, and acceptance criteria for one feature. Read the relevant spec before implementing
that feature.

| Spec | Feature | Phase | Status |
|---|---|---|---|
| [risk-scoring-grouping.md](risk-scoring-grouping.md) | Deterministic risk scoring & grouping | 2–3 | ✅ done (v1 frozen) |
| [github-integration.md](github-integration.md) | GitHub OAuth + repository access | 5 | ⬜ planned |
| [dependency-detection.md](dependency-detection.md) | Manifest parsing & supported-package matching | 6 | ⬜ planned |
| [risk-dashboard.md](risk-dashboard.md) | Risk dashboard + evidence viewer UI | 4, 7 | ⬜ next |
| [sandbox-execution.md](sandbox-execution.md) | Isolated upgrade environment | 8 | ⬜ planned |
| [context-collection.md](context-collection.md) | Ruff/pytest/coverage evidence collection | 9 | ⬜ planned |
| [static-context-rag.md](static-context-rag.md) | Deterministic evidence retrieval for prompts | 10 | ⬜ planned |
| [agent-upgrade-fixer.md](agent-upgrade-fixer.md) | Constrained single upgrade agent | 11 | ⬜ planned |
| [verification-loop.md](verification-loop.md) | Deterministic pass/fail + agent retry loop | 12 | ⬜ planned |
| [pr-creation.md](pr-creation.md) | Evidence-rich pull request creation | 13 | ⬜ planned |

Deferred (not specced): multi-agent architecture (Phase 14), vector-DB RAG, non-Python ecosystems.

## Cross-cutting rules for every feature

- Frozen matrix untouched; dataset read-only.
- Deterministic components produce evidence; AI only reasons over it.
- Every output carries provenance or an explicit `unknown`.
- Each feature lands with a runnable demo path and a progress-tracker update.