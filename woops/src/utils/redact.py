"""Secret redaction layer.

The trace logger, UI display, and PR-body composer all pass strings through
`redact_secrets()` to scrub `*_TOKEN`, `*_KEY`, and `*_SECRET` substrings. This is
the last line of defense against secret leakage — the primary defense is that
secrets never enter tool inputs or prompts in the first place.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

# Match anything that looks like a key=value where the key ends in
# _TOKEN / _KEY / _SECRET, or a "ghp_..." / "sk-..." style token.
_SECRET_VALUE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)(token|key|secret)\s*[=:]\s*['\"]?([A-Za-z0-9_\-]{8,})['\"]?"),
    re.compile(r"sk-[A-Za-z0-9_\-]{16,}"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9\-]{10,}"),
)

REDACTED = "***REDACTED***"


def redact_secrets(text: str | None) -> str:
    """Return `text` with secret-looking substrings replaced by REDACTED.

    Idempotent: running twice is the same as running once.
    """
    if not text:
        return ""
    out = text
    for pat in _SECRET_VALUE_PATTERNS:
        out = pat.sub(REDACTED, out)
    return out


def redact_many(texts: Iterable[str | None]) -> list[str]:
    return [redact_secrets(t) for t in texts]


__all__ = ["REDACTED", "redact_many", "redact_secrets"]
