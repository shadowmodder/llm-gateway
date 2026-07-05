"""Tests for TokenBucketLimiter."""
import time
import threading
import pytest
from llmgateway.ratelimit import TokenBucketLimiter


def test_allows_burst_immediately():
    limiter = TokenBucketLimiter(rps=100, burst=5)
    results = [limiter.acquire(block=False) for _ in range(5)]
    assert all(results)


def test_non_blocking_fails_when_empty():
    limiter = TokenBucketLimiter(rps=100, burst=2)
    limiter.acquire(block=False)
    limiter.acquire(block=False)
    assert not limiter.acquire(block=False)


def test_rejects_nonpositive_rps():
    with pytest.raises(ValueError):
        TokenBucketLimiter(rps=0)
    with pytest.raises(ValueError):
        TokenBucketLimiter(rps=-1)


def test_available_decreases_on_acquire():
    limiter = TokenBucketLimiter(rps=10, burst=10)
    before = limiter.available
    limiter.acquire()
    assert limiter.available < before


def test_thread_safety():
    # rps=0.1 → one token per 10 seconds; 30 threads finishing in <1s won't refill past burst
    limiter = TokenBucketLimiter(rps=0.1, burst=5)
    results = []
    lock = threading.Lock()

    def worker():
        ok = limiter.acquire(block=False)
        with lock:
            results.append(ok)

    threads = [threading.Thread(target=worker) for _ in range(30)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    acquired = sum(results)
    assert 5 <= acquired <= 5
