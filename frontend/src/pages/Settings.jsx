import React, { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { UI } from "../lib/ui";
import { useAuth } from "../context/AuthContext";
import { readErrorMessage } from "../lib/http";

const PRESETS = [
  { label: "Warsaw", lat: 52.2297, lon: 21.0122 },
  { label: "Singapore", lat: 1.3521, lon: 103.8198 },
  { label: "Riyadh", lat: 24.7136, lon: 46.6753 },
  { label: "Longyearbyen", lat: 78.2233, lon: 15.6469 },
  { label: "Ushuaia", lat: -54.8019, lon: -68.3030 },
];

export default function SettingsPage() {
  const { me, loadingMe, fetchWithAuth } = useAuth();
  const nav = useNavigate();

  const [emailEnabled, setEmailEnabled] = useState(true);
  const [cadence, setCadence] = useState("daily");
  const [locLabel, setLocLabel] = useState("Warsaw");
  const [lat, setLat] = useState(52.2297);
  const [lon, setLon] = useState(21.0122);

  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");

  useEffect(() => {
    if (!loadingMe && !me) nav("/login?from=/settings", { replace: true });
  }, [loadingMe, me, nav]);

  const presetIndex = useMemo(() => {
    const idx = PRESETS.findIndex(
      (p) =>
        String(p.label).toLowerCase() === String(locLabel).toLowerCase() &&
        Math.abs(p.lat - Number(lat)) < 1e-6 &&
        Math.abs(p.lon - Number(lon)) < 1e-6
    );
    return idx;
  }, [locLabel, lat, lon]);

  async function load() {
    if (!me) return;
    setLoading(true);
    setErr("");
    setOk("");
    try {
      const res = await fetchWithAuth("/settings/notifications");
      if (!res.ok) throw new Error(await readErrorMessage(res));
      const data = await res.json();
      setEmailEnabled(Boolean(data?.email_enabled));
      setCadence(data?.cadence || "daily");
      setLocLabel(data?.location?.label || "Warsaw");
      setLat(Number(data?.location?.lat ?? 52.2297));
      setLon(Number(data?.location?.lon ?? 21.0122));
    } catch (e) {
      setErr(String(e?.message || e));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, [me]);

  function applyPreset(p) {
    setLocLabel(p.label);
    setLat(p.lat);
    setLon(p.lon);
  }

  async function onSave() {
    setBusy(true);
    setErr("");
    setOk("");
    try {
      const payload = {
        email_enabled: emailEnabled,
        cadence,
        location: { label: String(locLabel || "").trim(), lat: Number(lat), lon: Number(lon) },
      };

      const res = await fetchWithAuth("/settings/notifications", {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      if (!res.ok) throw new Error(await readErrorMessage(res));
      const data = await res.json();
      setOk("Saved.");
      setEmailEnabled(Boolean(data?.email_enabled));
      setCadence(data?.cadence || "daily");
      setLocLabel(data?.location?.label || locLabel);
      setLat(Number(data?.location?.lat ?? lat));
      setLon(Number(data?.location?.lon ?? lon));
    } catch (e) {
      setErr(String(e?.message || e));
    } finally {
      setBusy(false);
    }
  }

  if (!me) return null;

  return (
    <div style={UI.card}>
      <h3 style={{ ...UI.sectionTitle, marginTop: 0 }}>Notification settings</h3>

      <div style={UI.group}>
        <label style={{ display: "inline-flex", gap: 10, alignItems: "center", fontSize: 14, color: "#0f172a" }}>
          <input type="checkbox" checked={emailEnabled} onChange={(e) => setEmailEnabled(e.target.checked)} />
          Enable email notifications
        </label>

        <div>
          <div style={UI.label}>How often?</div>
          <select style={UI.input} value={cadence} onChange={(e) => setCadence(e.target.value)}>
            <option value="hourly">Hourly</option>
            <option value="daily">Daily</option>
            <option value="weekly">Weekly</option>
          </select>
          <div style={UI.smallText}>This only saves the preference; sending cadence is handled by the backend scheduler.</div>
        </div>

        <div style={{ height: 1, background: "#e5e7eb", width: "100%", margin: "8px 0" }} />

        <div>
          <div style={UI.label}>Location</div>
          <div style={UI.smallText}>Pick a preset or type your own city label and coordinates.</div>

          <div style={{ display: "flex", gap: 10, flexWrap: "wrap", marginTop: 8 }}>
            {PRESETS.map((p, i) => (
              <button
                key={p.label}
                type="button"
                onClick={() => applyPreset(p)}
                style={{
                  height: 34,
                  padding: "0 12px",
                  borderRadius: 8,
                  border: `1px solid ${i === presetIndex ? "#0ea5e9" : "#e2e8f0"}`,
                  background: i === presetIndex ? "#e0f2fe" : "#fff",
                  cursor: "pointer",
                  fontSize: 13,
                  fontWeight: 800,
                  color: "#0f172a",
                }}
              >
                {p.label}
              </button>
            ))}
          </div>

          <div style={{ ...UI.row, marginTop: 12, justifyContent: "flex-start" }}>
            <div>
              <div style={UI.label}>Label</div>
              <input style={{ ...UI.input, width: 220 }} value={locLabel} onChange={(e) => setLocLabel(e.target.value)} />
            </div>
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
        </div>

        <div style={{ height: 1, background: "#e5e7eb", width: "100%", margin: "8px 0" }} />

        <button style={UI.button(busy || loading)} onClick={onSave} disabled={busy || loading}>
          {busy ? "Saving…" : loading ? "Loading…" : "Save changes"}
        </button>

        {ok && <div style={{ ...UI.smallText, color: "#166534" }}>{ok}</div>}
        {err && <div style={UI.danger}>{err}</div>}
      </div>
    </div>
  );
}