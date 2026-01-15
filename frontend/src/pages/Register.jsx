import React, { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { UI } from "../lib/ui";
import { useAuth } from "../context/AuthContext";

export default function RegisterPage() {
  const { register } = useAuth();
  const nav = useNavigate();
  const [params] = useSearchParams();

  const [loginStr, setLoginStr] = useState("");
  const [email, setEmail] = useState("");
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  async function onSubmit() {
    setBusy(true);
    setErr("");
    try {
      await register({ login: loginStr, email, name, password });
      const from = params.get("from") || "/";
      nav(from, { replace: true });
    } catch (e) {
      setErr(String(e?.message || e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div style={UI.card}>
      <h3 style={{ ...UI.sectionTitle, marginTop: 0 }}>Register</h3>

      <div style={UI.group}>
        <div>
          <div style={UI.label}>Login</div>
          <input style={UI.input} value={loginStr} onChange={(e) => setLoginStr(e.target.value)} autoComplete="username" />
        </div>

        <div>
          <div style={UI.label}>Email</div>
          <input style={UI.input} value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" />
        </div>

        <div>
          <div style={UI.label}>Name (optional)</div>
          <input style={UI.input} value={name} onChange={(e) => setName(e.target.value)} />
        </div>

        <div>
          <div style={UI.label}>Password</div>
          <input style={UI.input} type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="new-password" />
        </div>

        <button style={UI.button(busy)} onClick={onSubmit} disabled={busy}>
          {busy ? "Working…" : "Register"}
        </button>

        {err && <div style={UI.danger}>{err}</div>}
      </div>
    </div>
  );
}