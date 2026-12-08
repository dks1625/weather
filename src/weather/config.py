from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True, slots=True)
class Settings:
    nws_api_base: str
    nws_contact_email: str
    host: str
    port: int
    endpoint_path: str
    health_path: str
    auth_token: str
    allowed_hosts: tuple[str, ...]
    server_url: str
    openai_api_key: str
    openai_model: str

    @classmethod
    def from_env(cls) -> Settings:
        # Load a local .env if present. In Azure, values should be injected as app settings/secrets.
        load_dotenv(Path.cwd() / ".env", override=False)

        allowed_hosts = tuple(
            value.strip()
            for value in os.getenv(
                "MCP_ALLOWED_HOSTS",
                "localhost:8000,127.0.0.1:8000,localhost,127.0.0.1",
            ).split(",")
            if value.strip()
        )
        return cls(
            nws_api_base=os.getenv("NWS_API_BASE", "https://api.weather.gov").rstrip("/"),
            nws_contact_email=os.getenv("NWS_CONTACT_EMAIL", "configure-contact-email@example.com"),
            host=os.getenv("MCP_HOST", "127.0.0.1"),
            port=int(os.getenv("MCP_PORT", "8000")),
            endpoint_path=_normalise_path(os.getenv("MCP_ENDPOINT_PATH", "/mcp")),
            health_path=_normalise_path(os.getenv("MCP_HEALTH_PATH", "/healthz")),
            auth_token=os.getenv("MCP_AUTH_TOKEN", ""),
            allowed_hosts=allowed_hosts,
            server_url=os.getenv("MCP_SERVER_URL", "http://localhost:8000/mcp"),
            openai_api_key=os.getenv("OPENAI_API_KEY", ""),
            openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        )


def _normalise_path(value: str) -> str:
    value = value.strip()
    if not value:
        return "/mcp"
    return value if value.startswith("/") else f"/{value}"
