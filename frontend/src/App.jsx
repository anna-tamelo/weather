import React, { useEffect, useMemo, useState } from "react";
import { API_BASE_URL } from "./config";

export default function App() {
  const [lat, setLat] = useState(52.2297);
  const [lon, setLon] = useState(21.0122);
  const [days, setDays] = useState(3);
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");

  // unified: can hold either old EnsembleForecast or new { base, calibrated }
  const [forecast, setForecast] = useState(null);

  const [forecastHistory, setForecastHistory] = useState([]);
  const [comparison, setComparison] = useState(null);
  const [viewMode, setViewMode] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [expandedHistory, setExpandedHistory] = useState({});

  // --- Optional auth state ---
  const [token, setToken] = useState(() => localStorage.getItem("auth_token") || "");
  const [me, setMe] = useState(null);

  const [authMode, setAuthMode] = useState("login"); // "login" | "register"
  const [authLogin, setAuthLogin] = useState("");
  const [authEmail, setAuthEmail] = useState("");
  const [authName, setAuthName] = useState("");
  const [authPassword, setAuthPassword] = useState("");
  const [authLoading, setAuthLoading] = useState(false);
  const [authError, setAuthError] = useState("");

  // profile update
  const [profileName, setProfileName] = useState("");
  const [profileEmail, setProfileEmail] = useState("");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [profileLoading, setProfileLoading] = useState(false);

  // feature toggles
  const [myHistoryOnly, setMyHistoryOnly] = useState(false);

  const CONTROL_WIDTH = 160;
  const CONTROL_HEIGHT = 40;
  const CONTROL_RADIUS = 8;
  const CONTROL_FONT_SIZE = 14;

  // --- helpers: tolerate different calibrated field names ---
  function getTmin(d) {
    const v =
      d?.temp_min ??
      d?.tmin ??
      d?.tmin_calibrated ??
      d?.temp_min_calibrated ??
      d?.tempMin ??
      null;
    return v == null ? null : Number(v);
  }
  function getTmax(d) {
    const v =
      d?.temp_max ??
      d?.tmax ??
      d?.tmax_calibrated ??
      d?.temp_max_calibrated ??
      d?.tempMax ??
      null;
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

  // normalize API responses (new + old)
  function normalizeForecastPayload(raw) {
    if (!raw) return null;

    // NEW: { lat, lon, days, base: { ensemble, sources }, calibrated: [...] }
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

    // OLD: { lat, lon, days, ensemble: [...], sources: [...] }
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

  async function readErrorMessage(res) {
    // Prefer JSON error bodies, but support plain text too.
    const contentType = (res.headers.get("content-type") || "").toLowerCase();

    let data = null;
    let text = "";

    try {
      if (contentType.includes("application/json")) {
        data = await res.json();
      } else {
        text = await res.text();
      }
    } catch {
      // ignore parsing errors
    }

    // FastAPI validation error: { detail: [ { loc: [...], msg: "...", type: "..." }, ... ] }
    if (data && Array.isArray(data.detail)) {
      const items = data.detail;

      const prettyField = (locArr) => {
        if (!Array.isArray(locArr)) return "field";
        // usually: ["body","password"] or ["query","lat"]
        const parts = locArr.filter((p) => p !== "body" && p !== "query" && p !== "path" && p !== "header");
        return parts.join(".") || "field";
      };

      // Special-case: password min length
      for (const it of items) {
        const field = prettyField(it.loc);
        if (field.toLowerCase().includes("password") && it.type === "value_error.any_str.min_length") {
          const min = it?.ctx?.limit_value ?? 6;
          return `Password must be at least ${min} characters.`;
        }
      }

      // Generic readable list
      const lines = items.map((it) => `${prettyField(it.loc)}: ${it.msg}`).slice(0, 5);
      return lines.join(" | ");
    }

    // FastAPI normal error: { detail: "..." }
    if (data && typeof data.detail === "string") {
      return data.detail;
    }

    // Some handlers return { message: "..." }
    if (data && typeof data.message === "string") {
      return data.message;
    }

    // If backend returns raw JSON as text (your screenshot shows a JSON string inside the message)
    if (text) {
      // Try parse JSON string
      try {
        const parsed = JSON.parse(text);
        if (parsed && Array.isArray(parsed.detail)) {
          // recurse-like handling
          const lines = parsed.detail.map((it) => {
            const loc = Array.isArray(it.loc) ? it.loc.filter((p) => p !== "body").join(".") : "field";
            return `${loc}: ${it.msg}`;
          });
          return lines.join(" | ");
        }
        if (parsed && typeof parsed.detail === "string") return parsed.detail;
      } catch {
        // ignore
      }
      return text;
    }

    return `HTTP ${res.status}`;
  }

  const styles = useMemo(
    () => ({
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
      inputWide: {
        width: 220,
        height: CONTROL_HEIGHT,
        boxSizing: "border-box",
        padding: "0 10px",
        border: "1px solid #cbd5e1",
        borderRadius: CONTROL_RADIUS,
        fontSize: CONTROL_FONT_SIZE,
        background: "#fff",
        lineHeight: `${CONTROL_HEIGHT - 2}px`,
      },
      button: (color = "#0ea5e9", disabled = false, width = CONTROL_WIDTH) => ({
        width,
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
      tinyButton: (active = false) => ({
        height: 34,
        padding: "0 12px",
        borderRadius: 8,
        border: `1px solid ${active ? "#0ea5e9" : "#e2e8f0"}`,
        background: active ? "#e0f2fe" : "#fff",
        cursor: "pointer",
        fontSize: 13,
        fontWeight: 700,
        color: "#0f172a",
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
      sectionTitle: {
        margin: "14px 0 10px",
        fontSize: 18,
        color: "#0f172a",
        textAlign: "center",
      },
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
      checkboxRow: {
        display: "flex",
        gap: 10,
        alignItems: "center",
        justifyContent: "center",
        flexWrap: "wrap",
        marginTop: 8,
      },
      checkboxLabel: { display: "inline-flex", gap: 8, alignItems: "center", color: "#0f172a", fontSize: 14 },
      divider: { height: 1, background: "#e5e7eb", margin: "12px 0" },
      smallText: { fontSize: 13, color: "#475569", textAlign: "center" },
    }),
    []
  );

  // --- API wrapper with optional Authorization header ---
  async function apiFetch(path, opts = {}) {
    const headers = { ...(opts.headers || {}) };
    if (token) headers.Authorization = `Bearer ${token}`;
    // default content-type for json body
    if (opts.body && !headers["Content-Type"]) headers["Content-Type"] = "application/json";
    const res = await fetch(`${API_BASE_URL}${path}`, { ...opts, headers });
    return res;
  }

  // --- load current user when token exists ---
  useEffect(() => {
    let ignore = false;

    async function loadMe() {
      if (!token) {
        setMe(null);
        setAuthError("");
        return;
      }
      try {
        const res = await apiFetch("/auth/me");
        if (!res.ok) {
          // token invalid/expired -> clear
          localStorage.removeItem("auth_token");
          if (!ignore) {
            setToken("");
            setMe(null);
            setMyHistoryOnly(false);
            setEmailMe(false);
          }
          return;
        }
        const data = await res.json();
        if (!ignore) {
          setMe(data);
          setProfileName(data?.name || "");
          setProfileEmail(data?.email || "");
        }
      } catch {
        // ignore
      }
    }

    loadMe();
    return () => {
      ignore = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  async function submitAuth() {
    setAuthLoading(true);
    setAuthError("");
    try {
      const path = authMode === "login" ? "/auth/login" : "/auth/register";
      const payload =
        authMode === "login"
          ? { login: authLogin, password: authPassword }
          : { login: authLogin, email: authEmail, name: authName || null, password: authPassword };

      const res = await apiFetch(path, {
        method: "POST",
        body: JSON.stringify(payload),
      });

      if (!res.ok) {
        const msg = await readErrorMessage(res);
        throw new Error(msg);
      }

      const data = await res.json();
      const t = data?.access_token;
      if (!t) throw new Error("No access_token in response");

      localStorage.setItem("auth_token", t);
      setToken(t);
      setAuthPassword("");
      setAuthError("");
    } catch (e) {
      setAuthError(`Auth error: ${e.message}`);
    } finally {
      setAuthLoading(false);
    }
  }

  function logout() {
    localStorage.removeItem("auth_token");
    setToken("");
    setMe(null);
    setMyHistoryOnly(false);
    setEmailMe(false);
    setAuthError("");
  }

  async function updateProfile() {
    if (!me) return;
    setProfileLoading(true);
    setAuthError("");
    try {
      const payload = {};
      if (profileName !== (me?.name || "")) payload.name = profileName;
      if (profileEmail && profileEmail !== (me?.email || "")) payload.email = profileEmail;

      // change password only if newPassword filled
      if (newPassword) {
        payload.current_password = currentPassword;
        payload.new_password = newPassword;
      }

      const res = await apiFetch("/auth/me", {
        method: "PATCH",
        body: JSON.stringify(payload),
      });

      if (!res.ok) {
        const msg = await readErrorMessage(res);
        throw new Error(msg);
      }

      const updated = await res.json();
      setMe(updated);
      setProfileName(updated?.name || "");
      setProfileEmail(updated?.email || "");
      setCurrentPassword("");
      setNewPassword("");
    } catch (e) {
      setAuthError(`Profile update error: ${e.message}`);
    } finally {
      setProfileLoading(false);
    }
  }

  async function fetchForecast() {
    setLoading(true);
    setError("");
    setViewMode(null);
    setForecast(null);
    setComparison(null);
    try {
      const qs = new URLSearchParams({
        lat: String(lat),
        lon: String(lon),
        days: String(days),
      });

      const res = await apiFetch(`/forecast?${qs.toString()}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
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
    setLoading(true);
    setError("");
    setViewMode(null);
    setForecast(null);
    setComparison(null);
    try {
      const url = `${API_BASE_URL}/history?lat=${lat}&lon=${lon}&start=${start}&end=${end}`;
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
      if (myHistoryOnly && !me) {
        throw new Error("Login required for 'Only my history'");
      }

      const qs = new URLSearchParams({ lat: String(lat), lon: String(lon) });
      if (myHistoryOnly) qs.set("mine", "true");

      const res = await apiFetch(`/forecast-history?${qs.toString()}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);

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
        <div style={{ fontWeight: 700, color: "#0f172a", marginBottom: 6 }}>{title}</div>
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
              {daily.map((d) => (
                <tr key={`${rowKeyPrefix}-${d.date}`}>
                  <td style={styles.td}>{d.date}</td>
                  <td style={styles.td}>{getTmin(d) != null ? getTmin(d).toFixed(1) : "-"}</td>
                  <td style={styles.td}>{getTmax(d) != null ? getTmax(d).toFixed(1) : "-"}</td>
                  <td style={styles.td}>{getPrec(d) != null ? getPrec(d).toFixed(1) : "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  const normalized = normalizeForecastPayload(forecast);

  return (
    <div style={styles.page}>
      <div style={styles.container}>
        <h1 style={styles.header}>🌤️ Weather Forecast</h1>

        {/* Auth card (optional) */}
        <div style={{ ...styles.card, marginBottom: 16 }}>
          <h3 style={{ ...styles.sectionTitle, marginTop: 0 }}>Account (optional)</h3>

          {!me ? (
            <>
              <div style={styles.checkboxRow}>
                <button
                  style={styles.tinyButton(authMode === "login")}
                  onClick={() => setAuthMode("login")}
                  type="button"
                >
                  Login
                </button>
                <button
                  style={styles.tinyButton(authMode === "register")}
                  onClick={() => setAuthMode("register")}
                  type="button"
                >
                  Register
                </button>
              </div>

              <div style={{ ...styles.group, marginTop: 12 }}>
                <div style={styles.row}>
                  <div>
                    <div style={styles.label}>Login</div>
                    <input
                      style={styles.inputWide}
                      value={authLogin}
                      onChange={(e) => setAuthLogin(e.target.value)}
                      autoComplete="username"
                    />
                  </div>

                  {authMode === "register" && (
                    <div>
                      <div style={styles.label}>Email</div>
                      <input
                        style={styles.inputWide}
                        value={authEmail}
                        onChange={(e) => setAuthEmail(e.target.value)}
                        autoComplete="email"
                      />
                    </div>
                  )}

                  {authMode === "register" && (
                    <div>
                      <div style={styles.label}>Name (optional)</div>
                      <input
                        style={styles.inputWide}
                        value={authName}
                        onChange={(e) => setAuthName(e.target.value)}
                      />
                    </div>
                  )}

                  <div>
                    <div style={styles.label}>Password</div>
                    <input
                      style={styles.inputWide}
                      type="password"
                      value={authPassword}
                      onChange={(e) => setAuthPassword(e.target.value)}
                      autoComplete={authMode === "login" ? "current-password" : "new-password"}
                    />
                  </div>
                </div>

                <button
                  style={styles.button("#0ea5e9", authLoading, 220)}
                  onClick={submitAuth}
                  disabled={authLoading}
                >
                  {authLoading ? "Working…" : authMode === "login" ? "Login" : "Register"}
                </button>

                <div style={styles.smallText}>
                  If you stay anonymous: the app works as before, but you cannot filter history by user or email forecasts.
                </div>
              </div>
            </>
          ) : (
            <>
              <div style={styles.smallText}>
                Logged in as {me.login} • {me.email}
              </div>

              <div style={styles.divider} />

              <div style={styles.group}>
                <div style={styles.row}>
                  <div>
                    <div style={styles.label}>Name</div>
                    <input
                      style={styles.inputWide}
                      value={profileName}
                      onChange={(e) => setProfileName(e.target.value)}
                    />
                  </div>
                  <div>
                    <div style={styles.label}>Email</div>
                    <input
                      style={styles.inputWide}
                      value={profileEmail}
                      onChange={(e) => setProfileEmail(e.target.value)}
                    />
                  </div>
                </div>

                <div style={styles.row}>
                  <div>
                    <div style={styles.label}>Current password (only if changing password)</div>
                    <input
                      style={styles.inputWide}
                      type="password"
                      value={currentPassword}
                      onChange={(e) => setCurrentPassword(e.target.value)}
                      autoComplete="current-password"
                    />
                  </div>
                  <div>
                    <div style={styles.label}>New password</div>
                    <input
                      style={styles.inputWide}
                      type="password"
                      value={newPassword}
                      onChange={(e) => setNewPassword(e.target.value)}
                      autoComplete="new-password"
                    />
                  </div>
                </div>

                <div style={styles.row}>
                  <button
                    style={styles.button("#10b981", profileLoading, 220)}
                    onClick={updateProfile}
                    disabled={profileLoading}
                  >
                    {profileLoading ? "Saving…" : "Save changes"}
                  </button>

                  <button
                    style={styles.button("#ef4444", false, 220)}
                    onClick={logout}
                    type="button"
                  >
                    Logout
                  </button>
                </div>
              </div>
            </>
          )}

          {authError && <div style={styles.danger}>{authError}</div>}
        </div>

        {/* Controls */}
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
                  style={styles.input}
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
            <button
              style={styles.button("#0ea5e9", loading)}
              onClick={loadForecastHistory}
              disabled={loading}
            >
              {loading ? "Loading…" : "View Forecast History"}
            </button>

            <div style={styles.checkboxRow}>
              <label style={styles.checkboxLabel}>
                <input
                  type="checkbox"
                  checked={myHistoryOnly}
                  onChange={(e) => setMyHistoryOnly(e.target.checked)}
                  disabled={!me}
                />
                Only my history
              </label>
              {!me && <div style={styles.smallText}>Login required to enable this filter.</div>}
            </div>
          </div>

          {error && <div style={styles.danger}>{error}</div>}
        </div>

        {/* Forecast / History view */}
        {viewMode && (viewMode === "forecast" || viewMode === "history") && normalized && (
          <div style={{ marginTop: 16 }}>
            <div style={styles.card}>
              <h3 style={styles.sectionTitle}>
                {viewMode === "forecast" ? "Forecast" : "History"} • ({Number(normalized.lat).toFixed(2)},{" "}
                {Number(normalized.lon).toFixed(2)})
              </h3>

              {/* Calibrated first (if present) */}
              {normalized.hasCalibrated && (
                <ForecastSection
                  title="calibrated"
                  daily={normalized.calibrated}
                  rowKeyPrefix={`${viewMode}-calibrated`}
                />
              )}

              {/* Base ensemble (always show if present) */}
              <ForecastSection
                title={normalized.hasCalibrated ? "ensemble (base)" : "ensemble"}
                daily={normalized.ensemble}
                rowKeyPrefix={`${viewMode}-ensemble`}
              />

              {/* Sources */}
              {Array.isArray(normalized.sources) && normalized.sources.length > 0 && (
                <div style={{ marginTop: 14 }}>
                  <div style={{ fontWeight: 800, color: "#0f172a", marginBottom: 6, textAlign: "center" }}>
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

        {/* Forecast history view */}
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
                        const toggle = () => setExpandedHistory((s) => ({ ...s, [r.id]: !open }));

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

                                          {!saved.hasCalibrated &&
                                            (!saved.ensemble || saved.ensemble.length === 0) &&
                                            (!saved.sources || saved.sources.length === 0) && (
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
                                                {JSON.stringify(savedRaw, null, 2)}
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

        {/* Compare view unchanged */}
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