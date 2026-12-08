from unittest.mock import AsyncMock

import pytest

from weather import tools
from weather.config import Settings


@pytest.fixture
def settings():
    return Settings(
        nws_api_base="https://api.weather.gov",
        nws_contact_email="test@example.com",
        host="127.0.0.1",
        port=8000,
        endpoint_path="/mcp",
        health_path="/healthz",
        auth_token="test-token",
        allowed_hosts=("localhost:8000",),
        server_url="http://localhost:8000/mcp",
        openai_api_key="",
        openai_model="gpt-4o-mini",
    )


@pytest.mark.asyncio
async def test_get_alerts_returns_empty_state_message(monkeypatch, settings):
    monkeypatch.setattr(
        tools,
        "make_nws_request",
        AsyncMock(return_value={"features": []}),
    )
    assert await tools.get_alerts("ca", settings=settings) == "No active alerts for CA."


@pytest.mark.asyncio
async def test_get_alerts_rejects_invalid_state(settings):
    assert "Invalid state code" in await tools.get_alerts("California", settings=settings)


@pytest.mark.asyncio
async def test_get_alerts_formats_features(monkeypatch, settings):
    monkeypatch.setattr(
        tools,
        "make_nws_request",
        AsyncMock(
            return_value={
                "features": [
                    {
                        "properties": {
                            "event": "Flood Watch",
                            "areaDesc": "Example County",
                            "severity": "Moderate",
                            "description": "Heavy rain expected",
                            "instruction": "Monitor conditions",
                        }
                    }
                ]
            }
        ),
    )
    result = await tools.get_alerts("CA", settings=settings)
    assert "Flood Watch" in result
    assert "Example County" in result


@pytest.mark.asyncio
async def test_get_forecast_rejects_invalid_coordinates(settings):
    assert "Invalid coordinates" in await tools.get_forecast(120, 200, settings=settings)


@pytest.mark.asyncio
async def test_get_forecast_makes_two_requests(monkeypatch, settings):
    mocked = AsyncMock(
        side_effect=[
            {"properties": {"forecast": "https://api.weather.gov/forecast/example"}},
            {
                "properties": {
                    "periods": [
                        {
                            "name": "Today",
                            "temperature": 72,
                            "temperatureUnit": "F",
                            "windSpeed": "5 mph",
                            "windDirection": "NW",
                            "detailedForecast": "Sunny",
                        }
                    ]
                }
            },
        ]
    )
    monkeypatch.setattr(tools, "make_nws_request", mocked)
    result = await tools.get_forecast(38.9, -77.0, settings=settings)
    assert "Today" in result
    assert "Sunny" in result
    assert mocked.await_count == 2
