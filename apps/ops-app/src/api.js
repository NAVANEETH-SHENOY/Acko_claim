// API client for the ops app (its own copy — shared contract, not shared code).
async function request(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body.detail === "string" ? body.detail : detail;
    } catch { /* non-JSON error body */ }
    throw new Error(detail);
  }
  return res.json();
}

export const api = {
  listClaims: (params = {}) => {
    const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v)).toString();
    return request(`/api/claims${qs ? `?${qs}` : ""}`);
  },
  getClaim: (id) => request(`/api/claims/${encodeURIComponent(id)}`),
  updateStatus: (id, to_status, note) =>
    request(`/api/claims/${encodeURIComponent(id)}/status`, {
      method: "POST",
      body: JSON.stringify({ to_status, note: note || null }),
    }),
  addNote: (id, note) =>
    request(`/api/claims/${encodeURIComponent(id)}/notes`, {
      method: "POST",
      body: JSON.stringify({ note }),
    }),
  aiSummary: (id) =>
    request(`/api/claims/${encodeURIComponent(id)}/ai-summary`, { method: "POST" }),
  docRequirements: () => request("/api/documents/requirements"),
};

export function formatINR(n) {
  if (n === null || n === undefined) return "—";
  return "₹" + Number(n).toLocaleString("en-IN");
}

export function formatDateTime(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  return d.toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}

// Days since the status last changed — the ops person's "what's been sitting" signal.
export function daysInStatus(iso) {
  const then = new Date(iso).getTime();
  return Math.max(0, Math.floor((Date.now() - then) / 86400000));
}
