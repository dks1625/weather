from __future__ import annotations

import argparse

import uvicorn

from weather.config import Settings
from weather.server import create_http_app, create_server


def main() -> None:
    parser = argparse.ArgumentParser(description="Weather MCP server")
    parser.add_argument(
        "--transport",
        choices=("stdio", "http"),
        default="stdio",
        help="stdio for local MCP hosts, http for Streamable HTTP (default: stdio)",
    )
    args = parser.parse_args()
    settings = Settings.from_env()

    if args.transport == "stdio":
        create_server(settings).run(transport="stdio")
        return

    app = create_http_app(settings)
    uvicorn.run(app, host=settings.host, port=settings.port, log_level="info")


if __name__ == "__main__":
    main()
