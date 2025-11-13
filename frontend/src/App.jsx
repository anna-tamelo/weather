import React, { useMemo, useState } from "react";
import { API_BASE_URL } from "./config";

export default function App() {
  const [lat, setLat] = useState(52.2297);
  const [lon, setLon] = useState(21.0122);
  const [days, setDays] = useState(3);
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [forecast, setForecast] = useState(null);
  const [forecastHistory, setForecastHistory] = useState([]);
  const [comparison, setComparison] = useState(null);
  const [viewMode, setViewMode] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [expandedHistory, setExpandedHistory] = useState({});

  const CONTROL_WIDTH = 160;
  const CONTROL_HEIGHT = 40;
  const CONTROL_RADIUS = 8;
  const CONTROL_FONT_SIZE = 14;

  const styles = useMemo(() => ({
    page: {
      fontFamily: "Inter, system-ui, Segoe UI, Roboto, Arial, sans-serif",
      minHeight: "100vh",
      display: "flex",
      alignItems: "flex-start",
      justifyContent: "center",
      background: "#f8fafc",
      padding: "24px 12px",
    },
    container: { width: "100%", maxWidth: 960 },
    card: {
      background: "#fff",
      border: "1px solid #e5e7eb",
      borderRadius: 12,
      boxShadow: "0 1px 2px rgba(0,0,0,.04)",
      padding: 16,
    },
    header: { textAlign: "center", color: "#0f172a", margin: "0 0 16px" },
    inputCol: {
      ...this?.card,
    },
    group: {
      display: "flex",
      flexDirection: "column",
      gap: 8,
      marginBottom: 12,
      alignItems: "center",
    },
    row: {
      display: "flex",
      gap: 12,
      flexWrap: "wrap",
      justifyContent: "center",
      alignItems: "flex-end",
    },
    label: { fontSize: 14, color: "#334155" },
    input: {
    width: CONTROL_WIDTH,
    height: CONTROL_HEIGHT,
    boxSizing: "border-box",
    padding: "0 10px",
    border: "1px solid #cbd5e1",
    borderRadius: CONTROL_RADIUS,
    fontSize: CONTROL_FONT_SIZE,
    background: "#fff",
    lineHeight: `${CONTROL_HEIGHT - 2}px`,
  },
  button: (color = "#0ea5e9", disabled = false) => ({
    width: CONTROL_WIDTH,
    height: CONTROL_HEIGHT,
    boxSizing: "border-box",
    padding: "0 10px",
    display: "inline-flex",
    alignItems: "center",
    justifyContent: "center",
    borderRadius: CONTROL_RADIUS,
    border: "1px solid transparent",
    background: disabled ? "#94a3b8" : color,
    color: "#fff",
    cursor: disabled ? "not-allowed" : "pointer",
    fontSize: CONTROL_FONT_SIZE,
    fontWeight: 600,
  }),
    danger: {
      background: "#fee2e2",
      border: "1px solid #fecaca",
      color: "#991b1b",
      padding: 12,
      borderRadius: 8,
      marginTop: 12,
      textAlign: "center",
    },
    sectionTitle: { margin: "14px 0 10px", fontSize: 18, color: "#0f172a", textAlign: "center" },
    tableWrap: { overflowX: "auto" },
    table: {
      width: "100%",
      borderCollapse: "separate",
      borderSpacing: 0,
      border: "1px solid #e5e7eb",
      borderRadius: 8,
      background: "#fff",
    },
    th: {
      textAlign: "left",
      background: "#f1f5f9",
      color: "#0f172a",
      padding: "10px 12px",
      borderBottom: "1px solid #e5e7eb",
      fontWeight: 700,
      whiteSpace: "nowrap",
    },
    td: {
      padding: "10px 12px",
      borderBottom: "1px solid #f1f5f9",
      color: "#0f172a",
      whiteSpace: "nowrap",
    },
    muted: { color: "#64748b", textAlign: "center" },
  }), []);

  async function fetchForecast() {
    setLoading(true); setError(""); setViewMode(null); setForecast(null); setComparison(null);
    try {
      const url = `${API_BASE_URL}/forecast?lat=${lat}&lon=${lon}&days=${days}`;
      const res = await fetch(url);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setForecast(await res.json());
      setViewMode("forecast");
    } catch (e) { setError(`Error fetching forecast: ${e.message}`); }
    finally { setLoading(false); }
  }

  async function fetchHistory() {
    if (!start || !end) return;
    setLoading(true); setError(""); setViewMode(null); setForecast(null); setComparison(null);
    try {
      const url = `${API_BASE_URL}/history?lat=${lat}&lon=${lon}&start=${start}&end=${end}`;
      const res = await fetch(url);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setForecast(await res.json());
      setViewMode("history");
    } catch (e) { setError(`History fetch error: ${e.message}`); }
    finally { setLoading(false); }
  }

  async function loadForecastHistory() {
    setLoading(true); setError(""); setViewMode(null); setComparison(null);
    try {
      const res = await fetch(`${API_BASE_URL}/forecast-history?lat=${lat}&lon=${lon}`);
      const rows = await res.json();
      setForecastHistory(Array.isArray(rows) ? rows : []);
      setExpandedHistory({});
      setViewMode("forecastHistory");
    } catch (e) { setError(`Failed to load forecast history: ${e.message}`); }
    finally { setLoading(false); }
  }

  async function fetchCompare(historyId) {
    setLoading(true); setError(""); setViewMode(null); setComparison(null);
    try {
      const qs = new URLSearchParams({
        lat: String(lat),
        lon: String(lon),
      });
      if (historyId != null) qs.set("history_id", String(historyId));
      if (start) qs.set("start", start);
      if (end) qs.set("end", end);
      const res = await fetch(`${API_BASE_URL}/compare?${qs.toString()}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      setComparison(data);
      setViewMode("compare");
    } catch (e) { setError(`Compare error: ${e.message}`); }
    finally { setLoading(false); }
  }

  function HistorySection({ title, daily, styles, rowKeyPrefix }) {
    if (!Array.isArray(daily) || daily.length === 0) return null;
    return (
      <div style={{ marginTop: 10 }}>
        <div style={{ fontWeight: 700, color: "#0f172a", marginBottom: 6 }}>{title}</div>
        <div style={styles.tableWrap}>
          <table style={styles.table}>
            <thead>
              <tr>
                <th style={styles.th}>Date</th>
                <th style={styles.th}>Avg Tmin</th>
                <th style={styles.th}>Avg Tmax</th>
                <th style={styles.th}>Avg Precip</th>
              </tr>
            </thead>
            <tbody>
              {daily.map((d) => (
                <tr key={`${rowKeyPrefix}-${d.date}`}>
                  <td style={styles.td}>{d.date}</td>
                  <td style={styles.td}>{Number(d.temp_min).toFixed(1)}</td>
                  <td style={styles.td}>{Number(d.temp_max).toFixed(1)}</td>
                  <td style={styles.td}>{Number(d.precipitation_sum).toFixed(1)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  return (
    <div style={styles.page}>
      <div style={styles.container}>
        <h1 style={styles.header}>🌤️ Weather Ensemble</h1>

        <div style={styles.card}>
          <div style={styles.group}>
            <div className="row" style={styles.row}>
              <div>
                <div style={styles.label}>Latitude</div>
                <input
                  style={styles.input}
                  inputMode="decimal"
                  value={lat}
                  onChange={(e) => setLat(parseFloat(e.target.value || "0"))}
                />
              </div>
              <div>
                <div style={styles.label}>Longitude</div>
                <input
                  style={styles.input}
                  inputMode="decimal"
                  value={lon}
                  onChange={(e) => setLon(parseFloat(e.target.value || "0"))}
                />
              </div>
            </div>
          </div>

          <div style={styles.group}>
            <div className="row" style={styles.row}>
              <div>
                <div style={styles.label}>Days (1–7)</div>
                <input
                  style={{ ...styles.input, width: 110 }}
                  type="number"
                  min={1}
                  max={7}
                  value={days}
                  onChange={(e) =>
                    setDays(Math.min(7, Math.max(1, parseInt(e.target.value || "1", 10))))
                  }
                />
              </div>
              <button
                style={styles.button("#0ea5e9", loading)}
                onClick={fetchForecast}
                disabled={loading}
              >
                {loading ? "Loading…" : "Get Forecast"}
              </button>
            </div>
          </div>

          <div style={styles.group}>
            <div className="row" style={styles.row}>
              <div>
                <div style={styles.label}>Start date</div>
                <input
                  style={styles.input}
                  type="date"
                  value={start}
                  onChange={(e) => setStart(e.target.value)}
                />
              </div>
              <div>
                <div style={styles.label}>End date</div>
                <input
                  style={styles.input}
                  type="date"
                  value={end}
                  onChange={(e) => setEnd(e.target.value)}
                />
              </div>
              <button
                style={styles.button("#10b981", loading || !start || !end)}
                onClick={fetchHistory}
                disabled={loading || !start || !end}
              >
                {loading ? "Loading…" : "Get History"}
              </button>
            </div>
          </div>

          <div style={{ ...styles.group, marginBottom: 0 }}>
            <button style={styles.button("#0ea5e9", loading)} onClick={loadForecastHistory} disabled={loading}>
              {loading ? "Loading…" : "View Forecast History"}
            </button>
          </div>

          {error && <div style={styles.danger}>{error}</div>}
        </div>


        {viewMode && (viewMode === "forecast" || viewMode === "history") && forecast && (
          <div style={{ marginTop: 16 }}>
            <div style={styles.card}>
              <h3 style={styles.sectionTitle}>
                {viewMode === "forecast" ? "Ensemble (Forecast)" : "Ensemble (History)"} • (
                {forecast.lat.toFixed(2)}, {forecast.lon.toFixed(2)})
              </h3>
              <div style={styles.tableWrap}>
                <table style={styles.table}>
                  <thead>
                    <tr>
                      <th style={styles.th}>Date</th>
                      <th style={styles.th}>Avg Tmin (°C)</th>
                      <th style={styles.th}>Avg Tmax (°C)</th>
                      <th style={styles.th}>Avg Precip (mm)</th>
                    </tr>
                  </thead>
                  <tbody>
                    {forecast.ensemble.map((d) => (
                      <tr key={d.date}>
                        <td style={styles.td}>{d.date}</td>
                        <td style={styles.td}>{d.temp_min?.toFixed(1)}</td>
                        <td style={styles.td}>{d.temp_max?.toFixed(1)}</td>
                        <td style={styles.td}>{d.precipitation_sum?.toFixed(1)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div style={{ height: 12 }} />

            <div style={styles.card}>
              <h3 style={styles.sectionTitle}>Sources</h3>
              {forecast.sources.map((src) => (
                <div key={src.source} style={{ marginBottom: 12 }}>
                  <div style={{ fontWeight: 700, marginBottom: 6 }}>{src.source}</div>
                  {src.daily.length ? (
                    <div style={styles.tableWrap}>
                      <table style={styles.table}>
                        <thead>
                          <tr>
                            <th style={styles.th}>Date</th>
                            <th style={styles.th}>Tmin</th>
                            <th style={styles.th}>Tmax</th>
                            <th style={styles.th}>Precip</th>
                          </tr>
                        </thead>
                        <tbody>
                          {src.daily.map((d) => (
                            <tr key={d.date}>
                              <td style={styles.td}>{d.date}</td>
                              <td style={styles.td}>{d.temp_min?.toFixed(1)}</td>
                              <td style={styles.td}>{d.temp_max?.toFixed(1)}</td>
                              <td style={styles.td}>{d.precipitation_sum?.toFixed(1)}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ) : (
                    <div style={styles.muted}>No data for this source.</div>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        {viewMode === "forecastHistory" && (
          <div style={{ marginTop: 16 }}>
            <div style={styles.card}>
              <h3 style={styles.sectionTitle}>Forecasts history</h3>
              {forecastHistory.length === 0 ? (
                <div style={styles.muted}>No history rows.</div>
              ) : (
                <div style={styles.tableWrap}>
                  <table style={styles.table}>
                    <thead>
                      <tr>
                        <th style={styles.th}>Timestamp</th>
                        <th style={styles.th}>Days</th>
                        <th style={styles.th}>Actions</th>
                      </tr>
                    </thead>
                    <tbody>
                      {forecastHistory.map((r) => {
                        const open = !!expandedHistory[r.id];
                        const toggle = () =>
                          setExpandedHistory((s) => ({ ...s, [r.id]: !open }));
                        return (
                          <React.Fragment key={r.id}>
                            <tr>
                              <td style={styles.td}>{new Date(r.timestamp).toLocaleString()}</td>
                              <td style={styles.td}>{r.days}</td>
                              <td style={styles.td}>
                                <button
                                  style={{
                                    background: "#f1f5f9",
                                    border: "1px solid #e2e8f0",
                                    padding: "6px 10px",
                                    borderRadius: 6,
                                    cursor: "pointer",
                                    fontSize: 13,
                                  }}
                                  onClick={toggle}
                                >
                                  {open ? "Hide details" : "Show details"}
                                </button>
                                <span style={{ display: "inline-block", width: 8 }} />
                                <button
                                  style={{
                                    background: "#0ea5e9",
                                    border: "1px solid transparent",
                                    color: "#fff",
                                    padding: "6px 10px",
                                    borderRadius: 6,
                                    cursor: "pointer",
                                    fontSize: 13,
                                  }}
                                  onClick={() => fetchCompare(r.id)}
                                  disabled={loading}
                                  title="Compare this saved forecast with actuals (uses optional date range above)"
                                >
                                  {loading ? "…" : "Compare"}
                                </button>
                              </td>
                            </tr>

                            {open && (
                              <tr>
                                <td colSpan={3} style={{ padding: 0 }}>
                                  <div style={{ padding: 12, background: "#fafafa" }}>
                                    {(() => {
                                      const saved = r.raw_response ?? r.forecast ?? {};
                                      const ensemble = saved.ensemble;
                                      const sources = Array.isArray(saved.sources) ? saved.sources : [];

                                      return (
                                        <div>
                                          <HistorySection
                                            title="Ensemble"
                                            daily={ensemble}
                                            styles={styles}
                                            rowKeyPrefix={`${r.id}-ensemble`}
                                          />

                                          {sources.map((src, idx) => (
                                            <HistorySection
                                              key={`${r.id}-src-${idx}`}
                                              title={src.source || `source_${idx + 1}`}
                                              daily={src.daily}
                                              styles={styles}
                                              rowKeyPrefix={`${r.id}-${src.source || idx}`}
                                            />
                                          ))}

                                          {!ensemble && sources.length === 0 && (
                                            <pre
                                              style={{
                                                marginTop: 10,
                                                padding: 12,
                                                background: "#fff",
                                                border: "1px solid #e5e7eb",
                                                borderRadius: 8,
                                                fontFamily:
                                                  "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace",
                                                fontSize: 13,
                                                overflowX: "auto",
                                              }}
                                            >
                                              {JSON.stringify(saved, null, 2)}
                                            </pre>
                                          )}
                                        </div>
                                      );
                                    })()}
                                  </div>
                                </td>
                              </tr>
                            )}
                          </React.Fragment>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        )}

        {viewMode === "compare" && comparison && (
          <div style={{ marginTop: 16 }}>
            <div style={styles.card}>
              <h3 style={styles.sectionTitle}>
                Forecast vs Actuals • ({Number(comparison.lat).toFixed(2)}, {Number(comparison.lon).toFixed(2)})
              </h3>
              {comparison.history_timestamp && (
                <div style={{ color: "#64748b", textAlign: "center", marginBottom: 8 }}>
                  Saved forecast: {new Date(comparison.history_timestamp).toLocaleString()}
                </div>
              )}
              <div style={{ display: "flex", gap: 12, justifyContent: "center", flexWrap: "wrap", marginBottom: 12 }}>
                <div style={{ padding: 10, border: "1px solid #e5e7eb", borderRadius: 8, minWidth: 180, textAlign: "center" }}>
                  <div style={{ fontSize: 12, color: "#64748b" }}>MAE Tmin (°C)</div>
                  <div style={{ fontSize: 18, fontWeight: 700 }}>{Number(comparison.metrics.mae_temp_min || 0).toFixed(2)}</div>
                </div>
                <div style={{ padding: 10, border: "1px solid #e5e7eb", borderRadius: 8, minWidth: 180, textAlign: "center" }}>
                  <div style={{ fontSize: 12, color: "#64748b" }}>MAE Tmax (°C)</div>
                  <div style={{ fontSize: 18, fontWeight: 700 }}>{Number(comparison.metrics.mae_temp_max || 0).toFixed(2)}</div>
                </div>
                <div style={{ padding: 10, border: "1px solid #e5e7eb", borderRadius: 8, minWidth: 180, textAlign: "center" }}>
                  <div style={{ fontSize: 12, color: "#64748b" }}>MAE Precip (mm)</div>
                  <div style={{ fontSize: 18, fontWeight: 700 }}>{Number(comparison.metrics.mae_precipitation_sum || 0).toFixed(2)}</div>
                </div>
                <div style={{ padding: 10, border: "1px solid #e5e7eb", borderRadius: 8, minWidth: 180, textAlign: "center" }}>
                  <div style={{ fontSize: 12, color: "#64748b" }}>Days compared</div>
                  <div style={{ fontSize: 18, fontWeight: 700 }}>{comparison.metrics.count}</div>
                </div>
              </div>

              <div style={styles.tableWrap}>
                <table style={styles.table}>
                  <thead>
                    <tr>
                      <th style={styles.th}>Date</th>
                      <th style={styles.th}>Fc Tmin</th>
                      <th style={styles.th}>Act Tmin</th>
                      <th style={styles.th}>Δ Tmin</th>
                      <th style={styles.th}>Fc Tmax</th>
                      <th style={styles.th}>Act Tmax</th>
                      <th style={styles.th}>Δ Tmax</th>
                      <th style={styles.th}>Fc Precip</th>
                      <th style={styles.th}>Act Precip</th>
                      <th style={styles.th}>Δ Precip</th>
                    </tr>
                  </thead>
                  <tbody>
                    {comparison.items.map((i) => (
                      <tr key={i.date}>
                        <td style={styles.td}>{i.date}</td>
                        <td style={styles.td}>{i.forecast_temp_min != null ? Number(i.forecast_temp_min).toFixed(1) : "-"}</td>
                        <td style={styles.td}>{i.actual_temp_min != null ? Number(i.actual_temp_min).toFixed(1) : "-"}</td>
                        <td style={styles.td}>{i.delta_temp_min != null ? Number(i.delta_temp_min).toFixed(1) : "-"}</td>
                        <td style={styles.td}>{i.forecast_temp_max != null ? Number(i.forecast_temp_max).toFixed(1) : "-"}</td>
                        <td style={styles.td}>{i.actual_temp_max != null ? Number(i.actual_temp_max).toFixed(1) : "-"}</td>
                        <td style={styles.td}>{i.delta_temp_max != null ? Number(i.delta_temp_max).toFixed(1) : "-"}</td>
                        <td style={styles.td}>{i.forecast_precipitation_sum != null ? Number(i.forecast_precipitation_sum).toFixed(1) : "-"}</td>
                        <td style={styles.td}>{i.actual_precipitation_sum != null ? Number(i.actual_precipitation_sum).toFixed(1) : "-"}</td>
                        <td style={styles.td}>{i.delta_precipitation_sum != null ? Number(i.delta_precipitation_sum).toFixed(1) : "-"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
