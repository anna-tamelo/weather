import React, { useMemo, useState } from "react";
import { API_BASE_URL } from "../config";
import { useAuth } from "../context/AuthContext";
import { apiFetch, readErrorMessage } from "../lib/http";
import { UI } from "../lib/ui";

export default function ForecastPage() {
  const { me, token, fetchWithAuth } = useAuth();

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

  const [myHistoryOnly, setMyHistoryOnly] = useState(false);
  const [notifyEmail, setNotifyEmail] = useState(false);

  function getTmin(d) {
    const v = d?.temp_min ?? d?.tmin ?? d?.tmin_calibrated ?? d?.temp_min_calibrated ?? null;
    return v == null ? null : Number(v);
  }
  function getTmax(d) {
    const v = d?.temp_max ?? d?.tmax ?? d?.tmax_calibrated ?? d?.temp_max_calibrated ?? null;
    return v == null ? null : Number(v);
  }
  function getPrec(d) {
    const v =
      d?.precipitation_sum ??
      d?.prec ??
      d?.prec_calibrated ??
      d?.precip_calibrated ??
      d?.precipitation_sum_calibrated ??
      null;
    return v == null ? null : Number(v);
  }

  function normalizeForecastPayload(raw) {
    if (!raw) return null;

    if (raw.base && (raw.calibrated || raw.base.ensemble || raw.base.sources)) {
      const base = raw.base || {};
      return {
        lat: raw.lat,
        lon: raw.lon,
        days: raw.days ?? base.days ?? (base.ensemble?.length ?? raw.calibrated?.length ?? 0),
        calibrated: Array.isArray(raw.calibrated) ? raw.calibrated : [],
        ensemble: Array.isArray(base.ensemble) ? base.ensemble : [],
        sources: Array.isArray(base.sources) ? base.sources : [],
        hasCalibrated: Array.isArray(raw.calibrated) && raw.calibrated.length > 0,
      };
    }

    return {
      lat: raw.lat,
      lon: raw.lon,
      days: raw.days ?? (raw.ensemble?.length ?? 0),
      calibrated: [],
      ensemble: Array.isArray(raw.ensemble) ? raw.ensemble : [],
      sources: Array.isArray(raw.sources) ? raw.sources : [],
      hasCalibrated: false,
    };
  }

  // Open-Meteo archive has a delay; clamp end date to today-5 to prevent 400
  function toYmd(d) {
    const yyyy = d.getFullYear();
    const mm = String(d.getMonth() + 1).padStart(2, "0");
    const dd = String(d.getDate()).padStart(2, "0");
    return `${yyyy}-${mm}-${dd}`;
  }
  const maxArchiveEnd = useMemo(() => {
    const d = new Date();
    d.setDate(d.getDate() - 5);
    return toYmd(d);
  }, []);

  async function fetchForecast() {
    setLoading(true);
    setError("");
    setViewMode(null);
    setForecast(null);
    setComparison(null);
    try {
      const qs = new URLSearchParams({ lat: String(lat), lon: String(lon), days: String(days) });
      if (notifyEmail) qs.set("notify_email", "true");

      const res = await fetchWithAuth(`/forecast?${qs.toString()}`);
      if (!res.ok) throw new Error(await readErrorMessage(res));

      setForecast(await res.json());
      setViewMode("forecast");
    } catch (e) {
      setError(`Error fetching forecast: ${e.message}`);
    } finally {
      setLoading(false);
    }
  }

  async function fetchHistory() {
    if (!start || !end) return;

    const safeStart = start;
    const safeEnd = end > maxArchiveEnd ? maxArchiveEnd : end;

    setLoading(true);
    setError("");
    setViewMode(null);
    setForecast(null);
    setComparison(null);

    try {
      const url = `${API_BASE_URL}/history?lat=${lat}&lon=${lon}&start=${safeStart}&end=${safeEnd}`;
      const res = await fetch(url);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);

      setForecast(await res.json());
      setViewMode("history");
    } catch (e) {
      setError(`History fetch error: ${e.message}`);
    } finally {
      setLoading(false);
    }
  }

  async function loadForecastHistory() {
    setLoading(true);
    setError("");
    setViewMode(null);
    setComparison(null);

    try {
      if (myHistoryOnly && !me) throw new Error("Login required for 'Only my history'");

      const qs = new URLSearchParams({ lat: String(lat), lon: String(lon) });
      if (myHistoryOnly) qs.set("mine", "true");

      const res = await fetchWithAuth(`/forecast-history?${qs.toString()}`);
      if (!res.ok) throw new Error(await readErrorMessage(res));

      const rows = await res.json();
      setForecastHistory(Array.isArray(rows) ? rows : []);
      setExpandedHistory({});
      setViewMode("forecastHistory");
    } catch (e) {
      setError(`Failed to load forecast history: ${e.message}`);
    } finally {
      setLoading(false);
    }
  }

  async function fetchCompare(historyId) {
    setLoading(true);
    setError("");
    setViewMode(null);
    setComparison(null);
    try {
      const qs = new URLSearchParams({ lat: String(lat), lon: String(lon) });
      if (historyId != null) qs.set("history_id", String(historyId));
      if (start) qs.set("start", start);
      if (end) qs.set("end", end);

      const res = await fetch(`${API_BASE_URL}/compare?${qs.toString()}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setComparison(await res.json());
      setViewMode("compare");
    } catch (e) {
      setError(`Compare error: ${e.message}`);
    } finally {
      setLoading(false);
    }
  }

  function ForecastSection({ title, daily, rowKeyPrefix }) {
    if (!Array.isArray(daily) || daily.length === 0) return null;
    return (
      <div style={{ marginTop: 10 }}>
        <div style={{ fontWeight: 800, color: "#0f172a", marginBottom: 6 }}>{title}</div>
        <div style={{ overflowX: "auto" }}>
          <table
            style={{
              width: "100%",
              borderCollapse: "separate",
              borderSpacing: 0,
              border: "1px solid #e5e7eb",
              borderRadius: 8,
              background: "#fff",
            }}
          >
            <thead>
              <tr>
                <th style={{ textAlign: "left", background: "#f1f5f9", padding: "10px 12px", borderBottom: "1px solid #e5e7eb" }}>Date</th>
                <th style={{ textAlign: "left", background: "#f1f5f9", padding: "10px 12px", borderBottom: "1px solid #e5e7eb" }}>Tmin</th>
                <th style={{ textAlign: "left", background: "#f1f5f9", padding: "10px 12px", borderBottom: "1px solid #e5e7eb" }}>Tmax</th>
                <th style={{ textAlign: "left", background: "#f1f5f9", padding: "10px 12px", borderBottom: "1px solid #e5e7eb" }}>Precip</th>
              </tr>
            </thead>
            <tbody>
              {daily.map((d) => (
                <tr key={`${rowKeyPrefix}-${d.date}`}>
                  <td style={{ padding: "10px 12px", borderBottom: "1px solid #f1f5f9" }}>{d.date}</td>
                  <td style={{ padding: "10px 12px", borderBottom: "1px solid #f1f5f9" }}>{getTmin(d) != null ? getTmin(d).toFixed(1) : "-"}</td>
                  <td style={{ padding: "10px 12px", borderBottom: "1px solid #f1f5f9" }}>{getTmax(d) != null ? getTmax(d).toFixed(1) : "-"}</td>
                  <td style={{ padding: "10px 12px", borderBottom: "1px solid #f1f5f9" }}>{getPrec(d) != null ? getPrec(d).toFixed(1) : "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  const normalized = normalizeForecastPayload(forecast);

  const expectedProviders = ["openmeteo", "weatherapi", "metno", "7timer"];
  const missingProviders = useMemo(() => {
    if (!normalized) return [];
    const present = new Map(
      (normalized.sources || []).map((s) => [
        String(s.source || "").toLowerCase(),
        Array.isArray(s.daily) && s.daily.length > 0,
      ])
    );
    return expectedProviders.filter((p) => !present.get(p));
  }, [normalized]);

  return (
    <div style={UI.card}>
      <h3 style={{ ...UI.sectionTitle, marginTop: 0 }}>Forecast</h3>

      <div style={UI.group}>
        <div style={UI.row}>
          <div>
            <div style={UI.label}>Latitude</div>
            <input
              style={{ ...UI.input, width: 160 }}
              inputMode="decimal"
              value={lat}
              onChange={(e) => setLat(parseFloat(e.target.value || "0"))}
            />
          </div>

          <div>
            <div style={UI.label}>Longitude</div>
            <input
              style={{ ...UI.input, width: 160 }}
              inputMode="decimal"
              value={lon}
              onChange={(e) => setLon(parseFloat(e.target.value || "0"))}
            />
          </div>
        </div>

        <div style={UI.row}>
          <div>
            <div style={UI.label}>Days (1–7)</div>
            <input
              style={{ ...UI.input, width: 160 }}
              type="number"
              min={1}
              max={7}
              value={days}
              onChange={(e) => setDays(Math.min(7, Math.max(1, parseInt(e.target.value || "1", 10))))}
            />
          </div>

          <button style={UI.button(loading, 160)} onClick={fetchForecast} disabled={loading}>
            {loading ? "Loading…" : "Get Forecast"}
          </button>
        </div>

        <div style={{ display: "flex", gap: 12, alignItems: "center", justifyContent: "center", flexWrap: "wrap" }}>
          <label style={{ display: "inline-flex", gap: 8, alignItems: "center", color: "#0f172a", fontSize: 14 }}>
            <input
              type="checkbox"
              checked={notifyEmail}
              onChange={(e) => setNotifyEmail(e.target.checked)}
              disabled={!me}
            />
            Email this forecast
          </label>
          {!me && <div style={{ fontSize: 12, color: "#64748b" }}>Login required.</div>}
        </div>

        <div style={{ height: 1, background: "#e5e7eb", width: "100%" }} />

        <div style={UI.row}>
          <div>
            <div style={UI.label}>Start date</div>
            <input
              style={{ ...UI.input, width: 160 }}
              type="date"
              value={start}
              max={maxArchiveEnd}
              onChange={(e) => setStart(e.target.value)}
            />
          </div>

          <div>
            <div style={UI.label}>End date</div>
            <input
              style={{ ...UI.input, width: 160 }}
              type="date"
              value={end}
              max={maxArchiveEnd}
              onChange={(e) => setEnd(e.target.value)}
            />
          </div>

          <button style={UI.button(loading || !start || !end, 160)} onClick={fetchHistory} disabled={loading || !start || !end}>
            {loading ? "Loading…" : "Get History"}
          </button>
        </div>

        <div style={UI.smallText}>History uses Open-Meteo Archive (5-day delay). Max end date: {maxArchiveEnd}</div>

        <div style={{ height: 1, background: "#e5e7eb", width: "100%" }} />

        <button style={UI.button(loading, 220)} onClick={loadForecastHistory} disabled={loading}>
          {loading ? "Loading…" : "View Forecast History"}
        </button>

        <div style={{ display: "flex", gap: 12, alignItems: "center", justifyContent: "center", flexWrap: "wrap" }}>
          <label style={{ display: "inline-flex", gap: 8, alignItems: "center", color: "#0f172a", fontSize: 14 }}>
            <input type="checkbox" checked={myHistoryOnly} onChange={(e) => setMyHistoryOnly(e.target.checked)} disabled={!me} />
            Only my history
          </label>
          {!me && <div style={{ fontSize: 12, color: "#64748b" }}>Login required.</div>}
        </div>

        {error && <div style={UI.danger}>{error}</div>}
      </div>

      {/* Forecast/History result */}
      {viewMode && (viewMode === "forecast" || viewMode === "history") && normalized && (
        <div style={{ marginTop: 16 }}>
          <div style={{ ...UI.card, padding: 12 }}>
            <div style={{ ...UI.sectionTitle, marginTop: 0 }}>
              {viewMode === "forecast" ? "Forecast" : "History"} • ({Number(normalized.lat).toFixed(2)},{" "}
              {Number(normalized.lon).toFixed(2)})
            </div>

            {missingProviders.length > 0 && (
              <div
                style={{
                  background: "#fffbeb",
                  border: "1px solid #f59e0b",
                  color: "#92400e",
                  padding: 10,
                  borderRadius: 8,
                  textAlign: "center",
                  fontSize: 13,
                  marginBottom: 10,
                }}
              >
                Some providers returned no data: {missingProviders.join(", ")}.
              </div>
            )}

            {normalized.hasCalibrated && (
              <ForecastSection title="calibrated" daily={normalized.calibrated} rowKeyPrefix={`${viewMode}-calibrated`} />
            )}

            <ForecastSection
              title={normalized.hasCalibrated ? "ensemble (base)" : "ensemble"}
              daily={normalized.ensemble}
              rowKeyPrefix={`${viewMode}-ensemble`}
            />

            {Array.isArray(normalized.sources) && normalized.sources.length > 0 && (
              <div style={{ marginTop: 14 }}>
                <div style={{ fontWeight: 900, color: "#0f172a", marginBottom: 6, textAlign: "center" }}>
                  Sources
                </div>
                {normalized.sources.map((src, idx) => (
                  <ForecastSection
                    key={`${src.source || idx}`}
                    title={src.source || `source_${idx + 1}`}
                    daily={src.daily}
                    rowKeyPrefix={`${viewMode}-src-${src.source || idx}`}
                  />
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Forecast history table */}
      {viewMode === "forecastHistory" && (
        <div style={{ marginTop: 16 }}>
          <div style={{ ...UI.card, padding: 12 }}>
            <div style={{ ...UI.sectionTitle, marginTop: 0 }}>Forecasts history</div>

            {forecastHistory.length === 0 ? (
              <div style={{ color: "#64748b", textAlign: "center" }}>No history rows.</div>
            ) : (
              <div style={{ overflowX: "auto" }}>
                <table
                  style={{
                    width: "100%",
                    borderCollapse: "separate",
                    borderSpacing: 0,
                    border: "1px solid #e5e7eb",
                    borderRadius: 8,
                    background: "#fff",
                  }}
                >
                  <thead>
                    <tr>
                      <th style={{ textAlign: "left", background: "#f1f5f9", padding: "10px 12px", borderBottom: "1px solid #e5e7eb" }}>Timestamp</th>
                      <th style={{ textAlign: "left", background: "#f1f5f9", padding: "10px 12px", borderBottom: "1px solid #e5e7eb" }}>Days</th>
                      <th style={{ textAlign: "left", background: "#f1f5f9", padding: "10px 12px", borderBottom: "1px solid #e5e7eb" }}>Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {forecastHistory.map((r) => {
                      const open = !!expandedHistory[r.id];
                      const toggle = () => setExpandedHistory((s) => ({ ...s, [r.id]: !open }));

                      return (
                        <React.Fragment key={r.id}>
                          <tr>
                            <td style={{ padding: "10px 12px", borderBottom: "1px solid #f1f5f9" }}>
                              {new Date(r.timestamp).toLocaleString()}
                            </td>
                            <td style={{ padding: "10px 12px", borderBottom: "1px solid #f1f5f9" }}>{r.days}</td>
                            <td style={{ padding: "10px 12px", borderBottom: "1px solid #f1f5f9" }}>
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
                                    const savedRaw = r.raw_response ?? r.forecast ?? {};
                                    const saved = normalizeForecastPayload(savedRaw);

                                    if (!saved) {
                                      return (
                                        <pre
                                          style={{
                                            margin: 0,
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
                                          {JSON.stringify(savedRaw, null, 2)}
                                        </pre>
                                      );
                                    }

                                    return (
                                      <div>
                                        {saved.hasCalibrated && (
                                          <ForecastSection
                                            title="calibrated"
                                            daily={saved.calibrated}
                                            rowKeyPrefix={`${r.id}-calibrated`}
                                          />
                                        )}

                                        <ForecastSection
                                          title={saved.hasCalibrated ? "ensemble (base)" : "ensemble"}
                                          daily={saved.ensemble}
                                          rowKeyPrefix={`${r.id}-ensemble`}
                                        />

                                        {Array.isArray(saved.sources) &&
                                          saved.sources.map((src, idx) => (
                                            <ForecastSection
                                              key={`${r.id}-src-${idx}`}
                                              title={src.source || `source_${idx + 1}`}
                                              daily={src.daily}
                                              rowKeyPrefix={`${r.id}-${src.source || idx}`}
                                            />
                                          ))}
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

      {/* Compare view */}
      {viewMode === "compare" && comparison && (
        <div style={{ marginTop: 16 }}>
          <div style={{ ...UI.card, padding: 12 }}>
            <div style={{ ...UI.sectionTitle, marginTop: 0 }}>
              Forecast vs Actuals • ({Number(comparison.lat).toFixed(2)}, {Number(comparison.lon).toFixed(2)})
            </div>

            {comparison.history_timestamp && (
              <div style={{ color: "#64748b", textAlign: "center", marginBottom: 8 }}>
                Saved forecast: {new Date(comparison.history_timestamp).toLocaleString()}
              </div>
            )}

            <div style={{ overflowX: "auto" }}>
              <table
                style={{
                  width: "100%",
                  borderCollapse: "separate",
                  borderSpacing: 0,
                  border: "1px solid #e5e7eb",
                  borderRadius: 8,
                  background: "#fff",
                }}
              >
                <thead>
                  <tr>
                    <th style={{ textAlign: "left", background: "#f1f5f9", padding: "10px 12px", borderBottom: "1px solid #e5e7eb" }}>Date</th>
                    <th style={{ textAlign: "left", background: "#f1f5f9", padding: "10px 12px", borderBottom: "1px solid #e5e7eb" }}>Fc Tmin</th>
                    <th style={{ textAlign: "left", background: "#f1f5f9", padding: "10px 12px", borderBottom: "1px solid #e5e7eb" }}>Act Tmin</th>
                    <th style={{ textAlign: "left", background: "#f1f5f9", padding: "10px 12px", borderBottom: "1px solid #e5e7eb" }}>Δ Tmin</th>
                    <th style={{ textAlign: "left", background: "#f1f5f9", padding: "10px 12px", borderBottom: "1px solid #e5e7eb" }}>Fc Tmax</th>
                    <th style={{ textAlign: "left", background: "#f1f5f9", padding: "10px 12px", borderBottom: "1px solid #e5e7eb" }}>Act Tmax</th>
                    <th style={{ textAlign: "left", background: "#f1f5f9", padding: "10px 12px", borderBottom: "1px solid #e5e7eb" }}>Δ Tmax</th>
                    <th style={{ textAlign: "left", background: "#f1f5f9", padding: "10px 12px", borderBottom: "1px solid #e5e7eb" }}>Fc Precip</th>
                    <th style={{ textAlign: "left", background: "#f1f5f9", padding: "10px 12px", borderBottom: "1px solid #e5e7eb" }}>Act Precip</th>
                    <th style={{ textAlign: "left", background: "#f1f5f9", padding: "10px 12px", borderBottom: "1px solid #e5e7eb" }}>Δ Precip</th>
                  </tr>
                </thead>
                <tbody>
                  {comparison.items.map((i) => (
                    <tr key={i.date}>
                      <td style={{ padding: "10px 12px", borderBottom: "1px solid #f1f5f9" }}>{i.date}</td>
                      <td style={{ padding: "10px 12px", borderBottom: "1px solid #f1f5f9" }}>{i.forecast_temp_min != null ? Number(i.forecast_temp_min).toFixed(1) : "-"}</td>
                      <td style={{ padding: "10px 12px", borderBottom: "1px solid #f1f5f9" }}>{i.actual_temp_min != null ? Number(i.actual_temp_min).toFixed(1) : "-"}</td>
                      <td style={{ padding: "10px 12px", borderBottom: "1px solid #f1f5f9" }}>{i.delta_temp_min != null ? Number(i.delta_temp_min).toFixed(1) : "-"}</td>
                      <td style={{ padding: "10px 12px", borderBottom: "1px solid #f1f5f9" }}>{i.forecast_temp_max != null ? Number(i.forecast_temp_max).toFixed(1) : "-"}</td>
                      <td style={{ padding: "10px 12px", borderBottom: "1px solid #f1f5f9" }}>{i.actual_temp_max != null ? Number(i.actual_temp_max).toFixed(1) : "-"}</td>
                      <td style={{ padding: "10px 12px", borderBottom: "1px solid #f1f5f9" }}>{i.delta_temp_max != null ? Number(i.delta_temp_max).toFixed(1) : "-"}</td>
                      <td style={{ padding: "10px 12px", borderBottom: "1px solid #f1f5f9" }}>{i.forecast_precipitation_sum != null ? Number(i.forecast_precipitation_sum).toFixed(1) : "-"}</td>
                      <td style={{ padding: "10px 12px", borderBottom: "1px solid #f1f5f9" }}>{i.actual_precipitation_sum != null ? Number(i.actual_precipitation_sum).toFixed(1) : "-"}</td>
                      <td style={{ padding: "10px 12px", borderBottom: "1px solid #f1f5f9" }}>{i.delta_precipitation_sum != null ? Number(i.delta_precipitation_sum).toFixed(1) : "-"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

          </div>
        </div>
      )}

      <div style={{ marginTop: 16, color: "#64748b", textAlign: "center", fontSize: 12 }}>
        Data sources: Open-Meteo, WeatherAPI.com, MET Norway (api.met.no), 7Timer!.
      </div>
    </div>
  );
}