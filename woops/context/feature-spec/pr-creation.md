# Feature Spec — PR Creation

Phase 13. Produce the final evidence-rich pull request.

## Purpose

After successful verification, create a GitHub branch, commit the dependency change and
compatibility fixes, and open a Pull Request whose body contains the full evidence trail.

## User story

As a developer, I get a ready-to-review PR that explains what changed, why it's safe, and shows
the verification evidence — so review time drops.

## Inputs

- Verified sandbox state (passing VerificationResult).
- All accumulated context: dependency metadata, evidence logs, analysis results,
  sandbox results, agent fixes, verification result.
- GitHub token with write scope (from github-integration).

## Outputs

- New branch + commits (dependency manifest change + compatibility fixes).
- Pull Request with structured body:

```
Dependency Upgrade
------------------
Group:            <A/B/C> · Risk Score: <N>
Changes:          pandas 2.3.3 → 3.0.5
Analysis:         N affected APIs · M call sites · K covered by tests
Sandbox:          build passed · T tests passed · F failures
AI fixes applied: [list of patches with rationale]
Verification:     PASS (deterministic)
Recommendation:   READY FOR REVIEW
Evidence:         links to release notes / migration guides / advisories used
```

## Behavior

1. Gate: only runs if `VerificationResult.status == pass` and `diff_scope_ok`.
2. Create branch from default branch; commit manifest change first, then fixes.
3. Open PR with the structured body above.
4. Surface PR URL to the UI.

## Boundaries

- Fully deterministic (GitHub API). No AI in this feature.
- Never auto-merge. The user reviews and merges.
- If verification failed → no PR is created; NEEDS WORK report instead.

## Acceptance criteria

1. PR body contains every section above with real values (no placeholders).
2. Diff between base and PR branch contains only intended files.
3. Failed verification demonstrably blocks PR creation.

## Out of scope

Auto-merge policies, multi-repo batch PRs, PR comments/replies automation.