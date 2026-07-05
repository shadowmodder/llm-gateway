"""Entry point: python -m llmgateway [--host HOST] [--port PORT] [--rps RPS]"""
import argparse
import os


def main() -> None:
    parser = argparse.ArgumentParser(description="llm-gateway")
    parser.add_argument("--host", default=os.environ.get("HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8080")))
    parser.add_argument("--rps", type=float, default=float(os.environ.get("RPS", "10")))
    args = parser.parse_args()

    import uvicorn
    from .app import create_app
    app = create_app(rps=args.rps)
    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
