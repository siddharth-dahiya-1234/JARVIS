"""Keyless live weather adapter backed by the fixed Open-Meteo public API."""

from typing import Any

import httpx


GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"


class LiveInformationUnavailable(RuntimeError):
    """Raised when the upstream live-information provider cannot serve a request."""


def _clean_city(city: str) -> str:
    cleaned = " ".join(city.split())
    if not cleaned or len(cleaned) > 100:
        raise ValueError("City must contain between 1 and 100 characters.")
    if any(ord(char) < 32 for char in cleaned):
        raise ValueError("City contains unsupported control characters.")
    return cleaned


async def get_weather(city: str) -> dict[str, Any]:
    """Resolve a city and return a compact current/three-day weather snapshot."""
    query = _clean_city(city)
    timeout = httpx.Timeout(10.0, connect=4.0)
    try:
        async with httpx.AsyncClient(
            timeout=timeout,
            follow_redirects=False,
            trust_env=False,
            headers={"Accept": "application/json", "User-Agent": "JARVIS/0.1"},
        ) as client:
            geo_response = await client.get(
                GEOCODING_URL,
                params={"name": query, "count": 1, "language": "en", "format": "json"},
            )
            if geo_response.status_code != 200:
                raise LiveInformationUnavailable("The location service is temporarily unavailable.")
            geo = geo_response.json()
            locations = geo.get("results") if isinstance(geo, dict) else None
            if not isinstance(locations, list) or not locations:
                raise ValueError("No matching city was found.")
            location = locations[0]
            if not isinstance(location, dict):
                raise LiveInformationUnavailable("The location service returned invalid data.")
            latitude = location.get("latitude")
            longitude = location.get("longitude")
            if not isinstance(latitude, (int, float)) or not isinstance(longitude, (int, float)):
                raise LiveInformationUnavailable("The location service returned invalid coordinates.")
            weather_response = await client.get(
                FORECAST_URL,
                params={
                    "latitude": latitude,
                    "longitude": longitude,
                    "current": "temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m",
                    "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
                    "forecast_days": 3,
                    "timezone": "auto",
                },
            )
            if weather_response.status_code != 200:
                raise LiveInformationUnavailable("The weather service is temporarily unavailable.")
            payload = weather_response.json()
    except httpx.TimeoutException as exc:
        raise LiveInformationUnavailable("The live-information provider timed out.") from exc
    except httpx.HTTPError as exc:
        raise LiveInformationUnavailable("The live-information provider could not be reached.") from exc
    except (ValueError, TypeError) as exc:
        if isinstance(exc, ValueError) and str(exc) == "No matching city was found.":
            raise
        raise LiveInformationUnavailable("The live-information provider returned invalid data.") from exc

    current = payload.get("current") if isinstance(payload, dict) else None
    daily = payload.get("daily") if isinstance(payload, dict) else None
    if not isinstance(current, dict) or not isinstance(daily, dict):
        raise LiveInformationUnavailable("The weather service returned an incomplete forecast.")
    daily_times = daily.get("time", [])
    highs = daily.get("temperature_2m_max", [])
    lows = daily.get("temperature_2m_min", [])
    rain = daily.get("precipitation_probability_max", [])
    if not all(isinstance(values, list) for values in (daily_times, highs, lows, rain)):
        raise LiveInformationUnavailable("The weather service returned invalid forecast data.")
    forecast = []
    for index, day in enumerate(daily_times[:3]):
        forecast.append({
            "date": day,
            "high_c": highs[index] if index < len(highs) else None,
            "low_c": lows[index] if index < len(lows) else None,
            "precipitation_probability_percent": rain[index] if index < len(rain) else None,
        })
    return {
        "location": {
            "name": str(location.get("name") or query)[:100],
            "admin1": str(location.get("admin1") or "")[:100],
            "country": str(location.get("country") or "")[:100],
            "timezone": str(payload.get("timezone") or "")[:80],
        },
        "current": {
            "time": current.get("time"),
            "temperature_c": current.get("temperature_2m"),
            "feels_like_c": current.get("apparent_temperature"),
            "humidity_percent": current.get("relative_humidity_2m"),
            "precipitation_mm": current.get("precipitation"),
            "weather_code": current.get("weather_code"),
            "wind_speed_kmh": current.get("wind_speed_10m"),
        },
        "forecast": forecast,
        "provider": "Open-Meteo",
        "source": "https://open-meteo.com/",
        "retrieved_at": current.get("time"),
    }
