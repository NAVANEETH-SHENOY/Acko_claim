// API client for the Garage Desk.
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
    } catch { /* non-JSON */ }
    throw new Error(detail);
  }
  return res.json();
}

export const api = {
  listGarages: () => request("/api/garages"),
  garageClaims: (gid) => request(`/api/garages/${encodeURIComponent(gid)}/claims`),
  getClaim: (id) => request(`/api/claims/${encodeURIComponent(id)}`),
  parseText: (text, claimType) =>
    request("/api/estimate-assist/parse", { method: "POST", body: JSON.stringify({ text, claim_type: claimType }) }),
  submitEstimate: (id, lines, assistedByAi) =>
    request(`/api/claims/${encodeURIComponent(id)}/estimate`, {
      method: "POST",
      body: JSON.stringify({ lines, assisted_by_ai: assistedByAi }),
    }),
};

export function formatINR(n) {
  if (n === null || n === undefined) return "—";
  return "₹" + Number(n).toLocaleString("en-IN");
}
