"""Tests for the agent edges (pure routing)."""

from src.agent.edges import route_after_verify
from src.schemas.verification import VerificationResult


class _S(dict):
    """TypedDict-friendly shim."""

    def get(self, k, default=None):
        return super().get(k, default)


class TestRouteAfterVerify:
    def test_pass_goes_to_pr_author(self):
        from src.config import Settings

        s = Settings()
        v = VerificationResult(status="pass")
        state = _S(last_verification=v, iterations=0, settings=s)
        assert route_after_verify(state) == "pr_author"

    def test_fail_with_budget_goes_to_fixer(self):
        from src.config import Settings

        s = Settings()
        s.woops_retry_budget = 3
        v = VerificationResult(status="fail")
        state = _S(last_verification=v, iterations=0, settings=s)
        assert route_after_verify(state) == "fixer"

    def test_fail_budget_exhausted_goes_to_needs_work(self):
        from src.config import Settings

        s = Settings()
        s.woops_retry_budget = 3
        v = VerificationResult(status="fail")
        state = _S(last_verification=v, iterations=3, settings=s)
        assert route_after_verify(state) == "needs_work"

    def test_no_verification_defaults_to_fixer(self):
        from src.config import Settings

        s = Settings()
        state = _S(last_verification=None, iterations=0, settings=s)
        assert route_after_verify(state) == "fixer"
