# Feature Spec — Risk Dashboard

Phases 4 & 7. The core UI screen: scores, groups, WHY, and evidence viewing.

## Purpose

Present each upgrade scenario's deterministic risk score, group, per-component breakdown,
human-readable reasons, and the underlying evidence — so the user can decide which upgrades
to start.

## User story

As a developer, I see at a glance which of my dependency upgrades are high risk and exactly why,
and I can inspect the raw evidence behind every number.

## Inputs

- Scored scenarios from `src/risk_rules.py` / `outputs/risk_scores.csv` (imported, never re-computed).
- Evidence logs filtered from `data/woops_dependency_logs.json` for the selected interval.
- Application Impact status (`UNKNOWN` until sandbox analysis provides data).

## Outputs

Per scenario card:
- Package, fromVersion → toVersion, strategy badge (Major/Minor/Patch).
- Risk Score + Group (A ≥60 High / B 30–59 Medium / C <30 Low).
- Evidence counts: breaking changes, deprecations, security issues, migration guides.
- WHY list — one line per contributing component with its points.
- Application Impact status.
- Actions: [View Evidence] [Start Upgrade].

Evidence viewer: expandable log list with type badge, version, source, clickable sourceUrl.

## Behavior

1. Render all matched scenarios sorted by score descending.
2. Every displayed number traces to `risk_rules.py` output — zero UI-side arithmetic.
3. Evidence viewer filters logs to `(fromVersion, toVersion]` via the retrieval module.
4. Missing evidence category renders as "0" only when the interval genuinely contains none;
   unavailable data renders as `unknown`.

## Boundaries

- Presentation only. No scoring logic, no LLM calls in this feature.

## Acceptance criteria

1. All 18 frozen scenarios render with values identical to `outputs/risk_scores.csv`.
2. Each WHY line maps 1:1 to a component score in the CSV breakdown.
3. Every evidence item shows a working sourceUrl or an explicit "no URL available".

## Out of scope

Editing weights in the UI, historical trend charts, comparison views across repositories.