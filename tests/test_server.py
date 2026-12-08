from starlette.testclient import TestClient

from weather.config import Settings
from weather.server import create_http_app


def _settings() -> Settings:
    return Settings(
        nws_api_base="https://api.weather.gov",
        nws_contact_email="test@example.com",
        host="127.0.0.1",
        port=8000,
        endpoint_path="/mcp",
        health_path="/healthz",
        auth_token="unit-test-token",
        allowed_hosts=("testserver", "testserver:80", "localhost:8000"),
        server_url="http://localhost:8000/mcp",
        openai_api_key="",
        openai_model="gpt-4o-mini",
    )


def test_health_endpoint_is_public():
    app = create_http_app(_settings())
    with TestClient(app) as client:
        response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_mcp_endpoint_rejects_missing_bearer_token():
    app = create_http_app(_settings())
    with TestClient(app) as client:
        response = client.post("/mcp", json={})
    assert response.status_code == 401


def test_mcp_endpoint_passes_valid_bearer_token_to_mcp_layer():
    app = create_http_app(_settings())
    with TestClient(app) as client:
        response = client.post(
            "/mcp",
            json={},
            headers={"Authorization": "Bearer unit-test-token"},
        )
    # Authentication middleware accepted the request; the MCP protocol layer
    # may return a protocol-level error for the intentionally empty JSON body.
    assert response.status_code != 401
