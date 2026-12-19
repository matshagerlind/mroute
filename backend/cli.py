from __future__ import annotations

import argparse
import threading
import time
import webbrowser

import uvicorn


def _open_browser_later(url: str, delay: float = 0.8) -> None:
    def _runner() -> None:
        time.sleep(delay)
        try:
            webbrowser.open(url)
        except Exception:
            pass

    threading.Thread(target=_runner, daemon=True).start()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="mroute",
        description="Local cycling workout builder with Garmin Connect sync and .fit export.",
    )
    parser.add_argument(
        "command",
        nargs="?",
        choices=["serve", "mcp"],
        default="serve",
        help="Run the web app ('serve', default) or the stdio MCP server ('mcp').",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Host interface to bind (default: 127.0.0.1).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Port to listen on (default: 8000).",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Do not automatically open the web browser on startup.",
    )
    parser.add_argument(
        "--reload",
        action="store_true",
        help="Enable auto-reload for development.",
    )
    args = parser.parse_args(argv)

    if args.command == "mcp":
        from backend.mcp_server import main as mcp_main

        mcp_main()
        return

    url = f"http://{args.host}:{args.port}"
    print(f"Starting mroute at {url}")
    if not args.no_browser:
        _open_browser_later(url)

    uvicorn.run(
        "backend.main:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
    )


if __name__ == "__main__":
    main()
