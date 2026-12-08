from __future__ import annotations

import hmac
import logging
from typing import Any

from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from weather.config import Settings
from weather.tools import get_alerts as get_alerts_impl
from weather.tools import get_forecast as get_forecast_impl

log = logging.getLogger(__name__)


class BearerTokenMiddleware:
    """Small shared-secret bearer-token guard for the MCP HTTP route.

    This is static-token authentication, not OAuth 2.1. Use an identity provider
    and the SDK TokenVerifier/AuthSettings integration for production OAuth.
    """

    def __init__(self, app: Any, *, token: str, public_paths: tuple[str, ...]) -> None:
        self.app = app
        self.token = token
        self.public_paths = public_paths

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope["type"] != "http" or scope.get("path") in self.public_paths:
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        authorization = headers.get(b"authorization", b"").decode("latin-1")
        scheme, _, supplied = authorization.partition(" ")
        valid = (
            bool(self.token)
            and scheme.lower() == "bearer"
            and bool(supplied)
            and hmac.compare_digest(supplied, self.token)
        )
        if valid:
            await self.app(scope, receive, send)
            return

        response = JSONResponse(
            {"error": "unauthorized", "message": "A valid bearer token is required."},
            status_code=401,
            headers={"WWW-Authenticate": "Bearer"},
        )
        await response(scope, receive, send)


def create_server(settings: Settings | None = None) -> MCPServer:
    config = settings or Settings.from_env()
    server = MCPServer(
        "weather-mcp",
        instructions=(
            "Weather tools backed by the US National Weather Service. "
            "NWS data covers US locations only."
        ),
    )

    @server.tool()
    async def get_alerts(state: str) -> str:
        """Get active National Weather Service alerts for a two-letter US state code."""
        return await get_alerts_impl(state, settings=config)

    @server.tool()
    async def get_forecast(latitude: float, longitude: float) -> str:
        """Get the next five NWS forecast periods for US latitude and longitude."""
        return await get_forecast_impl(latitude, longitude, settings=config)

    @server.custom_route(config.health_path, methods=["GET"])
    async def health(_: Request) -> Response:
        return JSONResponse(
            {
                "status": "ok",
                "service": "weather-mcp",
                "transport": "streamable-http",
            }
        )

    return server


def create_http_app(settings: Settings | None = None) -> Any:
    config = settings or Settings.from_env()
    server = create_server(config)
    security = TransportSecuritySettings(
        allowed_hosts=list(config.allowed_hosts),
        allowed_origins=[],
    )
    app = server.streamable_http_app(
        streamable_http_path=config.endpoint_path,
        transport_security=security,
    )
    # Health is intentionally public for container/orchestrator probes.
    if config.auth_token:
        app = BearerTokenMiddleware(
            app,
            token=config.auth_token,
            public_paths=(config.health_path,),
        )
    else:
        log.warning(
            "MCP_AUTH_TOKEN is empty: HTTP authentication is disabled. "
            "Set it before exposing this service outside localhost."
        )
    return app


def run_stdio(settings: Settings | None = None) -> None:
    """Run the original local MCP transport for desktop clients."""
    server = create_server(settings)
    server.run(transport="stdio")
