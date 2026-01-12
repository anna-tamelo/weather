import React from "react";
import { Link, Outlet, useLocation, useNavigate } from "react-router-dom";
import { UI } from "../lib/ui";
import { useAuth } from "../context/AuthContext";

export default function Layout() {
  const { me, logout } = useAuth();
  const loc = useLocation();
  const nav = useNavigate();

  function go(to) {
    nav(to);
  }

  const linkStyle = (active) => ({
    padding: "8px 10px",
    borderRadius: 8,
    textDecoration: "none",
    border: `1px solid ${active ? "#0ea5e9" : "#e2e8f0"}`,
    background: active ? "#e0f2fe" : "#fff",
    color: "#0f172a",
    fontSize: 13,
    fontWeight: 800,
  });

  return (
    <div style={UI.page}>
      <div style={UI.container}>
        <h1 style={UI.header}>🌤️ Weather Forecast</h1>

        <div style={{ ...UI.card, marginBottom: 16 }}>
          <div style={{ display: "flex", justifyContent: "center", gap: 10, flexWrap: "wrap", alignItems: "center" }}>
            <Link to="/" style={linkStyle(loc.pathname === "/")}>Forecast</Link>

            {me ? (
              <>
                <Link to="/account" style={linkStyle(loc.pathname === "/account")}>Account</Link>
                <Link to="/settings" style={linkStyle(loc.pathname === "/settings")}>Settings</Link>
                <button
                  type="button"
                  onClick={() => logout()}
                  style={{
                    height: 34,
                    padding: "0 12px",
                    borderRadius: 8,
                    border: "1px solid #ef4444",
                    background: "#fee2e2",
                    cursor: "pointer",
                    fontSize: 13,
                    fontWeight: 800,
                    color: "#991b1b",
                  }}
                >
                  Logout
                </button>
              </>
            ) : (
              <>
                <button type="button" onClick={() => go(`/login?from=${encodeURIComponent(loc.pathname)}`)} style={linkStyle(loc.pathname === "/login")}>
                  Login
                </button>
                <button type="button" onClick={() => go(`/register?from=${encodeURIComponent(loc.pathname)}`)} style={linkStyle(loc.pathname === "/register")}>
                  Register
                </button>
              </>
            )}
          </div>

          <div style={{ marginTop: 10, textAlign: "center", color: "#475569", fontSize: 13 }}>
            {me ? `Logged in as ${me.login} (${me.email})` : "Anonymous mode is supported. Login is for per-user history and email notifications."}
          </div>
        </div>

        <Outlet />
      </div>
    </div>
  );
}