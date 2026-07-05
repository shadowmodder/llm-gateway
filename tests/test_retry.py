"""Tests for retry logic — no real API calls."""
import pytest
from unittest.mock import MagicMock, call
from llmgateway.retry import with_retry


class _FakeError(Exception):
    def __init__(self, status_code):
        super().__init__(f"HTTP {status_code}")
        self.status_code = status_code


def test_returns_on_first_success():
    fn = MagicMock(return_value="ok")
    assert with_retry(fn, max_attempts=3) == "ok"
    assert fn.call_count == 1


def test_retries_on_429(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda _: None)
    calls = []
    def fn():
        calls.append(1)
        if len(calls) < 3:
            raise _FakeError(429)
        return "done"
    assert with_retry(fn, max_attempts=4) == "done"
    assert len(calls) == 3


def test_retries_on_500(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda _: None)
    calls = []
    def fn():
        calls.append(1)
        if len(calls) < 2:
            raise _FakeError(500)
        return "ok"
    assert with_retry(fn, max_attempts=3) == "ok"
    assert len(calls) == 2


def test_no_retry_on_400(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda _: None)
    fn = MagicMock(side_effect=_FakeError(400))
    with pytest.raises(_FakeError):
        with_retry(fn, max_attempts=3)
    assert fn.call_count == 1


def test_raises_after_max_attempts(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda _: None)
    fn = MagicMock(side_effect=_FakeError(429))
    with pytest.raises(_FakeError):
        with_retry(fn, max_attempts=3)
    assert fn.call_count == 3


def test_reraises_non_status_exception(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda _: None)
    fn = MagicMock(side_effect=ValueError("bad"))
    with pytest.raises(ValueError):
        with_retry(fn, max_attempts=3)
    assert fn.call_count == 1
