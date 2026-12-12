// API client for the customer app. /api is proxied to the shared backend :8000.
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
  lookupPolicy: (policyNo, regNo) =>
    request(`/api/policies/lookup?policy_no=${encodeURIComponent(policyNo)}&vehicle_reg_no=${encodeURIComponent(regNo)}`),
  listGarages: () => request("/api/garages"),
  docRequirements: () => request("/api/documents/requirements"),
  fileClaim: (claim) => request("/api/claims", { method: "POST", body: JSON.stringify(claim) }),
  getClaim: (id) => request(`/api/claims/${encodeURIComponent(id)}`),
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
