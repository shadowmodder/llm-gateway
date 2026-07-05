"""Thread-safe token bucket rate limiter."""
from __future__ import annotations
import threading
import time


class TokenBucketLimiter:
    """Token bucket rate limiter — thread-safe, blocking or non-blocking.

    Tokens refill continuously at ``rps`` per second up to a burst cap.
    Each ``acquire()`` call consumes one token.

    Args:
        rps:   Sustained request rate (tokens per second).
        burst: Maximum burst size. Defaults to ``rps`` (no burst above steady rate).

    Example::

        limiter = TokenBucketLimiter(rps=5)

        with ThreadPoolExecutor(max_workers=20) as ex:
            futures = [ex.submit(lambda: (limiter.acquire(), api_call())) for _ in range(100)]
    """

    def __init__(self, rps: float = 10.0, burst: float | None = None) -> None:
        if rps <= 0:
            raise ValueError("rps must be positive")
        self.rps = rps
        self.burst = burst if burst is not None else rps
        self._tokens = float(self.burst)
        self._last = time.monotonic()
        self._lock = threading.Lock()

    def acquire(self, block: bool = True) -> bool:
        """Consume one token.

        Args:
            block: If True (default) sleep until a token is available.
                   If False return immediately — True if token was available.

        Returns:
            True if a token was consumed, False if ``block=False`` and no token.
        """
        with self._lock:
            self._refill()
            if self._tokens >= 1.0:
                self._tokens -= 1.0
                return True
            if not block:
                return False
            wait = (1.0 - self._tokens) / self.rps

        time.sleep(wait)

        with self._lock:
            self._refill()
            self._tokens = max(0.0, self._tokens - 1.0)
        return True

    def _refill(self) -> None:
        now = time.monotonic()
        self._tokens = min(self.burst, self._tokens + (now - self._last) * self.rps)
        self._last = now

    @property
    def available(self) -> float:
        with self._lock:
            self._refill()
            return self._tokens
