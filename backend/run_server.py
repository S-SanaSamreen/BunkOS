"""BunkOS server entry point for Windows.

Sets the asyncio event loop policy to SelectorEventLoop BEFORE uvicorn
creates its event loop. This is required because psycopg 3 async is
incompatible with Windows' default ProactorEventLoop.

Usage:
    python run_server.py [--port 8000] [--host 127.0.0.1] [--reload]
"""

import sys
import asyncio

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import uvicorn

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="BunkOS API Server")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host", type=str, default="127.0.0.1")
    parser.add_argument("--reload", action="store_true")
    args = parser.parse_args()

    uvicorn.run(
        "app.main:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
        log_level="info",
    )
