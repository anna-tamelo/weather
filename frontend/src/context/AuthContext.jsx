import React, { createContext, useContext, useEffect, useMemo, useState } from "react";
import { API_BASE_URL } from "../config";
import { apiFetch, readErrorMessage } from "../lib/http";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem("auth_token") || "");
  const [me, setMe] = useState(null);
  const [loadingMe, setLoadingMe] = useState(false);

  useEffect(() => {
    let ignore = false;

    async function loadMe() {
      if (!token) {
        setMe(null);
        return;
      }

      setLoadingMe(true);
      try {
        const res = await apiFetch(API_BASE_URL, "/auth/me", {}, token);
        if (!res.ok) {
          localStorage.removeItem("auth_token");
          if (!ignore) {
            setToken("");
            setMe(null);
          }
          return;
        }
        const data = await res.json();
        if (!ignore) setMe(data);
      } catch {
        // ignore
      } finally {
        if (!ignore) setLoadingMe(false);
      }
    }

    loadMe();
    return () => {
      ignore = true;
    };
  }, [token]);

  async function login({ login, password }) {
    const res = await apiFetch(
      API_BASE_URL,
      "/auth/login",
      { method: "POST", body: JSON.stringify({ login, password }) },
      ""
    );

    if (!res.ok) throw new Error(await readErrorMessage(res));
    const data = await res.json();
    if (!data?.access_token) throw new Error("No access_token in response");

    localStorage.setItem("auth_token", data.access_token);
    setToken(data.access_token);
    return data;
  }

  async function register({ login, email, name, password }) {
    const res = await apiFetch(
      API_BASE_URL,
      "/auth/register",
      { method: "POST", body: JSON.stringify({ login, email, name: name || null, password }) },
      ""
    );

    if (!res.ok) throw new Error(await readErrorMessage(res));
    const data = await res.json();
    if (!data?.access_token) throw new Error("No access_token in response");

    localStorage.setItem("auth_token", data.access_token);
    setToken(data.access_token);
    return data;
  }

  async function updateProfile({ name, email, current_password, new_password }) {
    if (!token) throw new Error("Not authenticated");

    const payload = {};
    if (name != null) payload.name = name;
    if (email != null) payload.email = email;
    if (new_password) {
      payload.current_password = current_password;
      payload.new_password = new_password;
    }

    const res = await apiFetch(
      API_BASE_URL,
      "/auth/me",
      { method: "PATCH", body: JSON.stringify(payload) },
      token
    );

    if (!res.ok) throw new Error(await readErrorMessage(res));
    const updated = await res.json();
    setMe(updated);
    return updated;
  }

  function logout() {
    localStorage.removeItem("auth_token");
    setToken("");
    setMe(null);
  }

  async function fetchWithAuth(path, opts = {}) {
    return apiFetch(API_BASE_URL, path, opts, token);
  }

  const value = useMemo(
    () => ({
      token,
      me,
      loadingMe,
      login,
      register,
      updateProfile,
      logout,
      fetchWithAuth,
    }),
    [token, me, loadingMe]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}