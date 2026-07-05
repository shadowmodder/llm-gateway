"""FastAPI application factory."""
from __future__ import annotations

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from .gateway import Gateway


def create_app(client=None, rps: float = 10.0, burst: float | None = None) -> FastAPI:
    """Build and return the FastAPI application.

    Args:
        client: ``anthropic.Anthropic()`` instance. If None, imports and creates one.
        rps:    Sustained request rate limit.
        burst:  Burst capacity.

    The factory pattern makes the app testable — inject a mock client in tests.
    """
    if client is None:
        import anthropic
        client = anthropic.Anthropic()

    gateway = Gateway(client=client, rps=rps, burst=burst)
    app = FastAPI(title="llm-gateway", version="0.1.0")

    @app.post("/v1/messages")
    async def messages(request: Request):
        """Proxy endpoint: accepts the same body as ``/v1/messages`` in the Anthropic API."""
        body = await request.json()
        try:
            result = gateway.call(body)
            return JSONResponse(content=result)
        except Exception as exc:
            status = getattr(exc, "status_code", 502)
            raise HTTPException(status_code=status, detail=str(exc))

    @app.get("/health")
    async def health():
        return gateway.health()

    @app.get("/metrics")
    async def metrics():
        return gateway.metrics()

    return app
