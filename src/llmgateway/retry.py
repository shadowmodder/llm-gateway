"""Exponential backoff retry for Anthropic API calls."""
from __future__ import annotations
import random
import time
from typing import Callable, TypeVar

T = TypeVar("T")

_RETRYABLE_STATUS = {429, 500, 502, 503, 529}


def with_retry(
    fn: Callable[[], T],
    max_attempts: int = 4,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    jitter: float = 1.0,
) -> T:
    """Retry ``fn`` with exponential backoff and full jitter.

    Retries on:
    - ``RateLimitError`` (429)
    - ``APIStatusError`` with status >= 500 (transient server errors, 529 overload)

    Non-retryable errors (4xx except 429, auth, validation) are re-raised immediately.

    Args:
        fn:           Zero-argument callable that performs the API call.
        max_attempts: Total call attempts before giving up.
        base_delay:   Base seconds for the first retry wait.
        max_delay:    Cap on wait time in seconds.
        jitter:       Uniform jitter range added to the computed delay.

    Returns:
        Whatever ``fn`` returns on success.

    Raises:
        The last exception if all attempts fail.
    """
    last_exc: Exception | None = None

    for attempt in range(max_attempts):
        try:
            return fn()
        except Exception as exc:
            status = getattr(exc, "status_code", None)
            # Non-API errors (no status_code) are not transient; bail immediately
            if status is None:
                raise
            # 4xx errors other than 429 are permanent; bail immediately
            if status not in _RETRYABLE_STATUS and status < 500:
                raise
            last_exc = exc
            if attempt == max_attempts - 1:
                break
            delay = min(base_delay * (2 ** attempt), max_delay) + random.uniform(0, jitter)
            time.sleep(delay)

    raise last_exc  # type: ignore[misc]
