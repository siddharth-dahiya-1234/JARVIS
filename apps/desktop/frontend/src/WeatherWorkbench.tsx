import { useState, type FormEvent } from "react";

const API = "http://127.0.0.1:8765/api/v1";

type Weather = {
  location: { name: string; admin1?: string; country: string; timezone: string };
  current: {
    time: string | null;
    temperature_c: number | null;
    feels_like_c: number | null;
    humidity_percent: number | null;
    precipitation_mm: number | null;
    weather_code: number | null;
    wind_speed_kmh: number | null;
  };
  forecast: Array<{ date: string; high_c: number | null; low_c: number | null; precipitation_probability_percent: number | null }>;
  provider: string;
  source: string;
  retrieved_at: string | null;
};

export default function WeatherWorkbench({ sessionToken }: { sessionToken: string | null }) {
  const [city, setCity] = useState("");
  const [weather, setWeather] = useState<Weather | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function lookup(event: FormEvent) {
    event.preventDefault();
    if (!sessionToken || !city.trim() || busy) return;
    setBusy(true);
    setError("");
    try {
      const response = await fetch(`${API}/live/weather?city=${encodeURIComponent(city.trim())}`, {
        headers: { "X-Jarvis-Session": sessionToken },
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Weather lookup failed.");
      setWeather(data as Weather);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Weather lookup failed.");
      setWeather(null);
    } finally {
      setBusy(false);
    }
  }

  return <section className="panel weather-workbench" id="weather-workbench">
    <div className="panel-head">
      <div><div className="eyebrow">LIVE INFORMATION</div><h3>Weather</h3></div>
      <span className="tag ready">Open-Meteo</span>
    </div>
    {!sessionToken ? <div className="empty">Unlock the Security Console to query live weather.</div> : <>
      <form className="weather-search" onSubmit={lookup}>
        <input aria-label="City for weather" value={city} onChange={event => setCity(event.target.value)} placeholder="Enter a city, e.g. Rohtak" maxLength={100} required />
        <button type="submit" disabled={busy || !city.trim()}>{busy ? "Checking…" : "Get weather"}</button>
      </form>
      {error && <p className="reminder-error" role="alert">{error}</p>}
      {weather && <>
        <div className="weather-current">
          <div><b>{weather.location.name}{weather.location.admin1 ? `, ${weather.location.admin1}` : ""}</b><small>{weather.location.country} · {weather.location.timezone}</small></div>
          <strong>{weather.current.temperature_c ?? "—"}°C</strong>
          <span>Feels like {weather.current.feels_like_c ?? "—"}°C</span>
        </div>
        <div className="weather-stats">
          <span>Humidity <b>{weather.current.humidity_percent ?? "—"}%</b></span>
          <span>Wind <b>{weather.current.wind_speed_kmh ?? "—"} km/h</b></span>
          <span>Rain <b>{weather.current.precipitation_mm ?? "—"} mm</b></span>
        </div>
        <div className="weather-days">
          {weather.forecast.map(day => <div key={day.date}><b>{new Date(day.date + "T12:00:00").toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" })}</b><span>{day.high_c ?? "—"}° / {day.low_c ?? "—"}°C</span><small>Rain chance {day.precipitation_probability_percent ?? "—"}%</small></div>)}
        </div>
        <small className="chat-note">Retrieved {weather.retrieved_at || "recently"} · Source: Open-Meteo</small>
      </>}
    </>}
  </section>;
}
