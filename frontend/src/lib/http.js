export async function readErrorMessage(res) {
  const contentType = (res.headers.get("content-type") || "").toLowerCase();
  let data = null;
  let text = "";

  try {
    if (contentType.includes("application/json")) data = await res.json();
    else text = await res.text();
  } catch {
    // ignore
  }

  // FastAPI 422: detail is array
  if (data && Array.isArray(data.detail)) {
    const items = data.detail;

    const prettyField = (locArr) => {
      if (!Array.isArray(locArr)) return "field";
      const parts = locArr.filter((p) => !["body", "query", "path", "header"].includes(p));
      return parts.join(".") || "field";
    };

    for (const it of items) {
      const field = prettyField(it.loc);
      if (field.toLowerCase().includes("password") && it.type === "value_error.any_str.min_length") {
        const min = it?.ctx?.limit_value ?? 6;
        return `Password must be at least ${min} characters.`;
      }
    }

    const lines = items
      .map((it) => `${prettyField(it.loc)}: ${it.msg}`)
      .slice(0, 8);

    return lines.join(" | ");
  }

  if (data && typeof data.detail === "string") return data.detail;
  if (data && typeof data.message === "string") return data.message;
  if (text) return text;

  return `HTTP ${res.status}`;
}

export async function apiFetch(baseUrl, path, opts = {}, token = "") {
  const headers = { ...(opts.headers || {}) };
  if (token) headers.Authorization = `Bearer ${token}`;
  if (opts.body && !headers["Content-Type"]) headers["Content-Type"] = "application/json";

  return fetch(`${baseUrl}${path}`, { ...opts, headers });
}