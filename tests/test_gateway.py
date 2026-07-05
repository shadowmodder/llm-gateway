"""Tests for Gateway — mock client, no real API calls."""
import json
import pytest
from unittest.mock import MagicMock
from llmgateway.gateway import Gateway


def _mock_usage(input_tokens=100, output_tokens=50):
    u = MagicMock()
    u.input_tokens = input_tokens
    u.output_tokens = output_tokens
    u.cache_creation_input_tokens = 0
    u.cache_read_input_tokens = 0
    return u


def _mock_response(text="hello", model="claude-sonnet-4-6"):
    r = MagicMock()
    r.usage = _mock_usage()
    r.model_dump.return_value = {
        "content": [{"type": "text", "text": text}],
        "model": model,
    }
    return r


def _make_gw(response=None, side_effect=None, log_fn=None):
    client = MagicMock()
    if side_effect:
        client.messages.create.side_effect = side_effect
    else:
        client.messages.create.return_value = response or _mock_response()
    gw = Gateway(client=client, rps=1000, log_fn=log_fn or (lambda _: None))
    return gw, client


def test_call_returns_response_dict():
    gw, _ = _make_gw()
    result = gw.call({"model": "claude-sonnet-4-6", "max_tokens": 10, "messages": []})
    assert result["content"][0]["text"] == "hello"


def test_metrics_increment():
    gw, _ = _make_gw()
    gw.call({"model": "claude-sonnet-4-6", "max_tokens": 10, "messages": []})
    gw.call({"model": "claude-sonnet-4-6", "max_tokens": 10, "messages": []})
    m = gw.metrics()
    assert m["requests"] == 2
    assert m["errors"] == 0
    assert m["total_cost_usd"] > 0


def test_error_increments_errors():
    class _Err(Exception):
        status_code = 500
    gw, _ = _make_gw(side_effect=_Err("boom"))
    with pytest.raises(_Err):
        gw.call({"model": "claude-sonnet-4-6", "max_tokens": 10, "messages": []})
    m = gw.metrics()
    assert m["errors"] == 1
    assert m["requests"] == 1


def test_error_rate():
    class _Err(Exception):
        status_code = 400
    gw, _ = _make_gw()
    gw.call({"model": "claude-sonnet-4-6", "max_tokens": 10, "messages": []})
    gw2, _ = _make_gw(side_effect=_Err("bad"))
    with pytest.raises(_Err):
        gw2.call({"model": "claude-sonnet-4-6", "max_tokens": 10, "messages": []})


def test_health():
    gw, _ = _make_gw()
    h = gw.health()
    assert h["status"] == "ok"


def test_log_emitted(capsys):
    logs = []
    gw, _ = _make_gw(log_fn=logs.append)
    gw.call({"model": "claude-sonnet-4-6", "max_tokens": 10, "messages": []})
    assert len(logs) == 1
    record = json.loads(logs[0])
    assert "req_id" in record
    assert "latency_ms" in record
    assert record["tokens"]["input"] == 100
