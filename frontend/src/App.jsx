import React, { useState } from "react";
import { API_BASE_URL } from "./config";


/**
 * Weather Ensemble Frontend
 * --------------------------
 * Fetches weather forecasts from the backend (WeatherAPI + Open-Meteo)
 * and displays both source forecasts and the averaged ensemble.
 */

export default function App() {
  // === State variables ===
  const [lat, setLat] = useState(52.2297);   // Default: Warsaw latitude
  const [lon, setLon] = useState(21.0122);   // Default: Warsaw longitude
  const [days, setDays] = useState(3);       // Forecast horizon (1–7 days)
  const [data, setData] = useState(null);    // Response from backend
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");

  // === Fetch forecast from backend ===
  async function fetchForecast() {
    setLoading(true);
    setError(null);
    setData(null);

    try {
      const res = await fetch(
        `${API_BASE_URL}/forecast?lat=${lat}&lon=${lon}&days=${days}`
      );

      if (!res.ok) {
        throw new Error(`Server returned ${res.status}`);
      }

      const json = await res.json();
      setData(json);
    } catch (err) {
      setError(`Error fetching forecast: ${err.message}`);
    } finally {
      setLoading(false);
    }
  }

  async function fetchHistory() {
    setLoading(true);
    setError(null);
    setData(null);

    try {
      const res = await fetch(
        `${API_BASE_URL}/history?lat=${lat}&lon=${lon}&start=${start}&end=${end}`
      );
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }
      
      const json = await res.json();
      setData(json);
    } catch (err) {
      setError("History fetch error: " + err.message);
    } finally {
      setLoading(false);
    }
  }

  // === Render section ===
  return (
    <div
      style={{
        fontFamily: "Inter, sans-serif",
        maxWidth: 900,
        margin: "40px auto",
        padding: "0 20px",
      }}
    >
      <h1 style={{ textAlign: "center", color: "#0366d6" }}>
        🌤️ Weather Ensemble Prototype
      </h1>

      {/* ---- Input Form ---- */}
      <div
        style={{
          display: "flex",
          flexDirection: "column",
          flexWrap: "wrap",
          gap: 12,
          alignItems: "center",
          marginBottom: 20,
        }}
      >
        <div style={{
          display: "flex",
          gap: 12,
          alignItems: "center"
        }}>
          <label>
            Lat:{" "}
            <input
              value={lat}
              onChange={(e) => setLat(e.target.value)}
              style={{ width: 90 }}
            />
          </label>

          <label>
            Lon:{" "}
            <input
              value={lon}
              onChange={(e) => setLon(e.target.value)}
              style={{ width: 90 }}
            />
          </label>
        </div>

        <div style={{
          display: "flex",
          gap: 12,
          alignItems: "center"
        }}>
          <label>
            Days:{" "}
            <input
              type="number"
              min={1}
              max={7}
              value={days}
              onChange={(e) => setDays(e.target.value)}
              style={{ width: 60 }}
            />
          </label>

          <button
            onClick={fetchForecast}
            disabled={loading}
            style={{
              backgroundColor: (loading) ? "gray" : "#0366d6",
              color: "white",
              padding: "6px 14px",
              border: "none",
              borderRadius: 6,
              cursor: "pointer",
            }}
          >
            {loading ? "Loading..." : "Get Forecast"}
          </button>
        </div>

        <div style={{
          display: "flex",
          gap: 12,
          alignItems: "center"
        }}>
          <label>
            Start: <input type="date" value={start} onChange={e => setStart(e.target.value)} />
          </label>
          <label>
            End: <input type="date" value={end} onChange={e => setEnd(e.target.value)} />
          </label>

          <button
            onClick={fetchHistory}
            disabled={loading || !start || !end}
            style={{
              backgroundColor: (loading || !start || !end) ? "gray" : "#0366d6",
              color: "white",
              padding: "6px 14px",
              border: "none",
              borderRadius: 6,
              cursor: "pointer",
            }}
          >
            {loading ? "Loading..." : "Get History"}
          </button>
        </div>
        
      </div>

      {/* ---- Error message ---- */}
      {error && (
        <div style={{ color: "red", textAlign: "center", marginBottom: 20 }}>
          {error}
        </div>
      )}

      {/* ---- Data display ---- */}
      {data && (
        <div>
          <h2 style={{ textAlign: "center" }}>
            Ensemble Forecast ({data.lat.toFixed(2)}, {data.lon.toFixed(2)})
          </h2>

          {/* === Ensemble Table === */}
          <table
            border="1"
            cellPadding="8"
            style={{
              width: "100%",
              borderCollapse: "collapse",
              marginTop: 12,
              marginBottom: 30,
            }}
          >
            <thead style={{ backgroundColor: "#f0f0f0" }}>
              <tr>
                <th>Date</th>
                <th>Avg Tmin (°C)</th>
                <th>Avg Tmax (°C)</th>
                <th>Avg Precip (mm)</th>
              </tr>
            </thead>
            <tbody>
              {data.ensemble.map((day) => (
                <tr key={day.date}>
                  <td>{day.date}</td>
                  <td>{day.temp_min.toFixed(1)}</td>
                  <td>{day.temp_max.toFixed(1)}</td>
                  <td>{day.precipitation_sum.toFixed(1)}</td>
                </tr>
              ))}
            </tbody>
          </table>

          {/* === Source Forecasts === */}
          <h3 style={{ textAlign: "center" }}>Source Forecasts</h3>

          {data.sources.map((src) => (
            <div key={src.source} style={{ marginBottom: 24 }}>
              <h4 style={{ color: "#333" }}>{src.source}</h4>

              {src.daily.length > 0 ? (
                <table
                  border="1"
                  cellPadding="8"
                  style={{ width: "100%", borderCollapse: "collapse" }}
                >
                  <thead style={{ backgroundColor: "#fafafa" }}>
                    <tr>
                      <th>Date</th>
                      <th>Tmin</th>
                      <th>Tmax</th>
                      <th>Precip</th>
                    </tr>
                  </thead>
                  <tbody>
                    {src.daily.map((d) => (
                      <tr key={d.date}>
                        <td>{d.date}</td>
                        <td>{d.temp_min.toFixed(1)}</td>
                        <td>{d.temp_max.toFixed(1)}</td>
                        <td>{d.precipitation_sum.toFixed(1)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <div style={{ color: "gray" }}>
                  No data available for this source.
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}