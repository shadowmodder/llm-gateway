"""Tests for cost calculation."""
import pytest
from llmgateway.cost import call_cost_usd


def test_sonnet_basic():
    cost = call_cost_usd("claude-sonnet-4-6", input_tokens=1_000_000, output_tokens=0)
    assert cost == pytest.approx(3.00)


def test_sonnet_output():
    cost = call_cost_usd("claude-sonnet-4-6", input_tokens=0, output_tokens=1_000_000)
    assert cost == pytest.approx(15.00)


def test_opus_input():
    cost = call_cost_usd("claude-opus-4-8", input_tokens=1_000_000, output_tokens=0)
    assert cost == pytest.approx(15.00)


def test_haiku_cheapest():
    cost_haiku = call_cost_usd("claude-haiku-4-5", input_tokens=1000, output_tokens=500)
    cost_sonnet = call_cost_usd("claude-sonnet-4-6", input_tokens=1000, output_tokens=500)
    assert cost_haiku < cost_sonnet


def test_cache_read_cheap():
    no_cache = call_cost_usd("claude-sonnet-4-6", input_tokens=10_000, output_tokens=0)
    with_cache_read = call_cost_usd(
        "claude-sonnet-4-6",
        input_tokens=0,
        output_tokens=0,
        cache_read_tokens=10_000,
    )
    assert with_cache_read < no_cache


def test_unknown_model_falls_back_to_sonnet():
    cost_unknown = call_cost_usd("claude-unknown-model", input_tokens=1_000_000, output_tokens=0)
    cost_sonnet = call_cost_usd("claude-sonnet-4-6", input_tokens=1_000_000, output_tokens=0)
    assert cost_unknown == pytest.approx(cost_sonnet)


def test_zero_tokens_zero_cost():
    assert call_cost_usd("claude-sonnet-4-6", 0, 0) == 0.0
