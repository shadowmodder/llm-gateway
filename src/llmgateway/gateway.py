"""Core Gateway class: rate limiting, retry, cost tracking, structured logging."""
from __future__ import annotations
import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from .cost import call_cost_usd
from .ratelimit import TokenBucketLimiter
from .retry import with_retry

logger = logging.getLogger("llmgateway")


@dataclass
class _Metrics:
    requests: int = 0
    errors: int = 0
    total_cost_usd: float = 0.0
    total_input_tokens: int = 0
    total_output_tokens: int = 0

    def to_dict(self) -> dict:
        return {
            "requests": self.requests,
            "errors": self.errors,
            "error_rate": round(self.errors / max(1, self.requests), 4),
            "total_cost_usd": round(self.total_cost_usd, 6),
            "total_input_tokens": self.total_input_tokens,
            "total_output_tokens": self.total_output_tokens,
        }


class Gateway:
    """Wraps an Anthropic client with rate limiting, retry, cost tracking, and logging.

    Args:
        client:       ``anthropic.Anthropic()`` instance.
        rps:          Sustained request rate limit (requests per second).
        burst:        Burst capacity. Defaults to ``rps``.
        max_attempts: Max retry attempts per call.
        log_fn:       Callable for structured log lines. Defaults to ``logger.info``.

    Example::

        import anthropic
        from llmgateway import Gateway

        gw = Gateway(client=anthropic.Anthropic(), rps=5)
        response = gw.call({
            "model": "claude-sonnet-4-6",
            "max_tokens": 256,
            "messages": [{"role": "user", "content": "Hello"}],
        })
        print(response["content"][0]["text"])
        print(gw.metrics())
    """

    def __init__(
        self,
        client,
        rps: float = 10.0,
        burst: float | None = None,
        max_attempts: int = 4,
        log_fn=None,
    ) -> None:
        self.client = client
        self.limiter = TokenBucketLimiter(rps=rps, burst=burst)
        self.max_attempts = max_attempts
        self._log = log_fn or (lambda msg: logger.info(msg))
        self._metrics = _Metrics()

    def call(self, body: dict) -> dict:
        """Execute one messages call with rate limiting, retry, and logging.

        Args:
            body: Dict matching the ``client.messages.create`` keyword arguments.

        Returns:
            The response serialised as a plain dict (``response.model_dump()``).

        Raises:
            Exception: Whatever the underlying client raises after all retries fail.
        """
        req_id = uuid.uuid4().hex[:8]
        model = body.get("model", "unknown")
        self.limiter.acquire()
        t0 = time.perf_counter()

        try:
            response = with_retry(
                lambda: self.client.messages.create(**body),
                max_attempts=self.max_attempts,
            )
        except Exception as exc:
            latency_ms = (time.perf_counter() - t0) * 1000
            self._metrics.errors += 1
            self._metrics.requests += 1
            self._emit_log(req_id, model, latency_ms, error=str(exc))
            raise

        latency_ms = (time.perf_counter() - t0) * 1000
        usage = response.usage
        cw = getattr(usage, "cache_creation_input_tokens", 0) or 0
        cr = getattr(usage, "cache_read_input_tokens", 0) or 0
        cost = call_cost_usd(
            model,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            cache_write_tokens=cw,
            cache_read_tokens=cr,
        )

        self._metrics.requests += 1
        self._metrics.total_cost_usd += cost
        self._metrics.total_input_tokens += usage.input_tokens + cw + cr
        self._metrics.total_output_tokens += usage.output_tokens
        self._emit_log(req_id, model, latency_ms, usage=usage, cost=cost)

        return response.model_dump()

    def metrics(self) -> dict:
        """Return cumulative call statistics."""
        return self._metrics.to_dict()

    def health(self) -> dict:
        return {"status": "ok", "version": "0.1.0"}

    def _emit_log(
        self,
        req_id: str,
        model: str,
        latency_ms: float,
        usage=None,
        cost: float = 0.0,
        error: str | None = None,
    ) -> None:
        record: dict[str, Any] = {
            "req_id": req_id,
            "model": model,
            "latency_ms": round(latency_ms, 1),
        }
        if usage is not None:
            record["tokens"] = {
                "input": getattr(usage, "input_tokens", 0),
                "output": getattr(usage, "output_tokens", 0),
                "cache_read": getattr(usage, "cache_read_input_tokens", 0) or 0,
                "cache_write": getattr(usage, "cache_creation_input_tokens", 0) or 0,
            }
            record["cost_usd"] = round(cost, 6)
        if error:
            record["error"] = error
        self._log(json.dumps(record))
