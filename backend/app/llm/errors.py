"""Errors every provider raises. The API turns them into HTTP errors with the message shown as-is."""


class LLMError(Exception):
    """Shown to the user as-is: keep messages friendly and actionable."""

    status = 502


class LLMUnavailable(LLMError):
    """Not set up or not usable (no key, bad key, unknown model, no credits)."""

    status = 503


class LLMRateLimited(LLMError):
    status = 429
