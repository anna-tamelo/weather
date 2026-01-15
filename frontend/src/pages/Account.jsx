import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { UI } from "../lib/ui";
import { useAuth } from "../context/AuthContext";

export default function AccountPage() {
  const { me, loadingMe, updateProfile } = useAuth();
  const nav = useNavigate();

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");

  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");

  useEffect(() => {
    if (!loadingMe && !me) nav("/login?from=/account", { replace: true });
  }, [loadingMe, me, nav]);

  useEffect(() => {
    if (me) {
      setName(me.name || "");
      setEmail(me.email || "");
    }
  }, [me]);

  async function onSave() {
    setBusy(true);
    setErr("");
    setOk("");
    try {
      await updateProfile({
        name,
        email,
        current_password: currentPassword,
        new_password: newPassword,
      });
      setOk("Saved.");
      setCurrentPassword("");
      setNewPassword("");
    } catch (e) {
      setErr(String(e?.message || e));
    } finally {
      setBusy(false);
    }
  }

  if (!me) return null;

  return (
    <div style={UI.card}>
      <h3 style={{ ...UI.sectionTitle, marginTop: 0 }}>Account</h3>

      <div style={UI.group}>
        <div>
          <div style={UI.label}>Login</div>
          <input style={{ ...UI.input, background: "#f8fafc" }} value={me.login || ""} readOnly />
        </div>

        <div>
          <div style={UI.label}>Name</div>
          <input style={UI.input} value={name} onChange={(e) => setName(e.target.value)} />
        </div>

        <div>
          <div style={UI.label}>Email</div>
          <input style={UI.input} value={email} onChange={(e) => setEmail(e.target.value)} />
        </div>

        <div style={{ height: 1, background: "#e5e7eb", width: "100%", margin: "8px 0" }} />

        <div style={UI.smallText}>Password change (optional)</div>

        <div>
          <div style={UI.label}>Current password</div>
          <input style={UI.input} type="password" value={currentPassword} onChange={(e) => setCurrentPassword(e.target.value)} autoComplete="current-password" />
        </div>

        <div>
          <div style={UI.label}>New password</div>
          <input style={UI.input} type="password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} autoComplete="new-password" />
        </div>

        <button style={UI.button(busy)} onClick={onSave} disabled={busy}>
          {busy ? "Saving…" : "Save changes"}
        </button>

        {ok && <div style={{ ...UI.smallText, color: "#166534" }}>{ok}</div>}
        {err && <div style={UI.danger}>{err}</div>}
      </div>
    </div>
  );
}