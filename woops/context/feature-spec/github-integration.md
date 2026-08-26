# Feature Spec — GitHub Integration

Phase 5. Authentication and repository access.

## Purpose

Let the user authenticate with GitHub, list their repositories, select one, and give WoOps
read access (and later write access for PR creation).

## User story

As a developer, I log in with GitHub and pick the repository I want to upgrade.

## Inputs

- GitHub OAuth App (PoC) or GitHub App (future).
- Requested scopes: `repo` (read for analysis; write only needed at Phase 13).

## Outputs

- Authenticated session/token (held server-side in the Streamlit session; never shown in UI).
- Repository list for the user.
- Selected repository handle used by dependency-detection and sandbox features.

## Behavior

1. Login screen → OAuth flow → token stored in session state only.
2. Fetch repositories via REST (`GET /user/repos`, per_page pagination).
3. User selects a repository → fetch default branch + manifest files.
4. Token is used exclusively by deterministic code paths (fetch manifests, create PR).
   It is NEVER placed into LLM prompts or agent context.

## Boundaries

- Fully deterministic. No AI.
- Token handling: no logging, no persistence to disk, no embedding in prompts or logs.
- Read-only until the explicit "Create Pull Request" action (Phase 13).

## Acceptance criteria

1. OAuth round-trip completes and repo list renders.
2. Demo mode (no OAuth) works with a local/fixture repository so the demo never depends on
   network availability during judging.
3. Negative test: token does not appear in any prompt, trace, or log output.

## Out of scope

Webhooks, GitHub Actions integration, organization-level installation, multi-account switching.