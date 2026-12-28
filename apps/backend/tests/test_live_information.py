import pytest

from jarvis.live_information import _clean_city, get_weather


def test_city_input_is_normalized_and_bounded():
    assert _clean_city("  New   Delhi ") == "New Delhi"
    with pytest.raises(ValueError):
        _clean_city(" ")


@pytest.mark.asyncio
async def test_open_meteo_weather_adapter_uses_fixed_endpoints_and_normalizes_payload(monkeypatch):
    import jarvis.live_information as live

    class Response:
        def __init__(self, payload):
            self.status_code = 200
            self._payload = payload

        def json(self):
            return self._payload

    class FakeClient:
        def __init__(self, **kwargs):
            assert kwargs["trust_env"] is False
            assert kwargs["follow_redirects"] is False

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def get(self, url, params):
            if url == live.GEOCODING_URL:
                assert params["name"] == "Rohtak"
                return Response({"results": [{
                    "name": "Rohtak", "admin1": "Haryana", "country": "India",
                    "latitude": 28.8955, "longitude": 76.6066,
                }]})
            assert url == live.FORECAST_URL
            assert params["forecast_days"] == 3
            return Response({
                "timezone": "Asia/Kolkata",
                "current": {
                    "time": "2026-12-28T12:00",
                    "temperature_2m": 27.5,
                    "apparent_temperature": 28.0,
                    "relative_humidity_2m": 42,
                    "precipitation": 0.0,
                    "weather_code": 1,
                    "wind_speed_10m": 8.0,
                },
                "daily": {
                    "time": ["2026-12-28", "2026-12-29", "2026-12-30"],
                    "temperature_2m_max": [29, 28, 27],
                    "temperature_2m_min": [15, 14, 13],
                    "precipitation_probability_max": [0, 5, 10],
                },
            })

    monkeypatch.setattr(live.httpx, "AsyncClient", FakeClient)
    result = await get_weather("Rohtak")
    assert result["location"]["country"] == "India"
    assert result["current"]["temperature_c"] == 27.5
    assert len(result["forecast"]) == 3
    assert result["provider"] == "Open-Meteo"
