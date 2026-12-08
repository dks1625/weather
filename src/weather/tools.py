from __future__ import annotations

import logging
from typing import Any

import httpx2

from weather.config import Settings

log = logging.getLogger(__name__)


async def make_nws_request(
    url: str,
    *,
    settings: Settings,
) -> dict[str, Any] | None:
    headers = {
        "User-Agent": f"weather-mcp/0.2 ({settings.nws_contact_email})",
        "Accept": "application/geo+json",
    }
    try:
        async with httpx2.AsyncClient(follow_redirects=True, timeout=30.0) as client:
            response = await client.get(url, headers=headers)
            response.raise_for_status()
            payload = response.json()
            return payload if isinstance(payload, dict) else None
    except (httpx2.HTTPError, ValueError) as exc:
        log.warning("NWS request failed for %s: %s", url, exc)
        return None


def format_alert(feature: dict[str, Any]) -> str:
    props = feature.get("properties") or {}
    return (
        f"Event: {props.get('event', 'Unknown')}\n"
        f"Area: {props.get('areaDesc', 'Unknown')}\n"
        f"Severity: {props.get('severity', 'Unknown')}\n"
        f"Description: {props.get('description', 'No description available')}\n"
        f"Instructions: {props.get('instruction', 'No specific instructions provided')}"
    )


async def get_alerts(state: str, *, settings: Settings) -> str:
    state_code = state.strip().upper()
    if len(state_code) != 2 or not state_code.isalpha():
        return "Invalid state code. Provide a two-letter US state or territory code."

    data = await make_nws_request(
        f"{settings.nws_api_base}/alerts/active/area/{state_code}",
        settings=settings,
    )
    if not data or not isinstance(data.get("features"), list):
        return "Unable to fetch alerts from the National Weather Service."

    features = data["features"]
    if not features:
        return f"No active alerts for {state_code}."

    return "\n\n---\n\n".join(format_alert(feature) for feature in features)


async def get_forecast(latitude: float, longitude: float, *, settings: Settings) -> str:
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        return "Invalid coordinates. Latitude must be -90..90 and longitude -180..180."

    points = await make_nws_request(
        f"{settings.nws_api_base}/points/{latitude},{longitude}",
        settings=settings,
    )
    if not points:
        return "Unable to fetch forecast data. The NWS API covers US locations only."

    properties = points.get("properties") or {}
    forecast_url = properties.get("forecast")
    if not forecast_url:
        return "The NWS API did not return a forecast URL for these coordinates."

    forecast = await make_nws_request(forecast_url, settings=settings)
    periods = (forecast or {}).get("properties", {}).get("periods")
    if not isinstance(periods, list):
        return "Unable to fetch detailed forecast data."

    output = []
    for period in periods[:5]:
        output.append(
            "\n".join(
                [
                    str(period.get("name", "Forecast")),
                    f"Temperature: {period.get('temperature', 'N/A')}°{period.get('temperatureUnit', '')}",
                    f"Wind: {period.get('windSpeed', 'N/A')} {period.get('windDirection', '')}",
                    f"Forecast: {period.get('detailedForecast', 'No details available')}",
                ]
            )
        )
    return "\n\n---\n\n".join(output) if output else "No forecast periods were returned."
