"""Per-call cost calculation — same pricing model as prompt-cache-bench."""
from __future__ import annotations

# (input, output, cache_write, cache_read) prices per million tokens
_PRICES: dict[str, tuple[float, float, float, float]] = {
    "claude-opus-4-8":   (15.00, 75.00, 18.75, 1.50),
    "claude-sonnet-4-6": ( 3.00, 15.00,  3.75, 0.30),
    "claude-haiku-4-5":  ( 0.80,  4.00,  1.00, 0.08),
}


def _prices_for(model: str) -> tuple[float, float, float, float]:
    for prefix, prices in _PRICES.items():
        if model.startswith(prefix) or prefix.startswith(model):
            return prices
    return _PRICES["claude-sonnet-4-6"]


def call_cost_usd(
    model: str,
    input_tokens: int,
    output_tokens: int,
    cache_write_tokens: int = 0,
    cache_read_tokens: int = 0,
) -> float:
    """Return the USD cost of a single API call."""
    pi, po, pw, pr = _prices_for(model)
    return (
        input_tokens          * pi / 1_000_000
        + output_tokens       * po / 1_000_000
        + cache_write_tokens  * pw / 1_000_000
        + cache_read_tokens   * pr / 1_000_000
    )
