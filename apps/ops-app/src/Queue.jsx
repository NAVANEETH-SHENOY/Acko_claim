// Ops queue: the working table — filters, sorting, quick status chips.
import { useEffect, useMemo, useState } from "react";
import { api, daysInStatus, formatDateTime, formatINR } from "./api.js";
import { ErrorBanner, FlagPill, StatusPill } from "./components.jsx";

const ALL_STATUSES = [
  "SUBMITTED", "DOCS_PENDING", "MANUAL_REVIEW", "SENIOR_REVIEW",
  "CUSTOMER_CONFIRMATION_PENDING", "FAST_TRACK_APPROVED", "APPROVED",
  "REJECT_RECOMMENDED", "REJECTED", "SETTLED", "AUTO_CLOSED",
];

export default function Queue({ onSelect, selectedId }) {
  const [claims, setClaims] = useState(null);
  const [error, setError] = useState(null);
  const [statusFilter, setStatusFilter] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [search, setSearch] = useState("");
  const [sort, setSort] = useState("recent");

  useEffect(() => {
    api.listClaims().then(setClaims).catch((e) => setError(e.message));
  }, []);

  const counts = useMemo(() => {
    const c = {};
    for (const claim of claims ?? []) c[claim.status] = (c[claim.status] ?? 0) + 1;
    return c;
  }, [claims]);

  const visible = useMemo(() => {
    let list = claims ?? [];
    if (statusFilter) list = list.filter((c) => c.status === statusFilter);
    if (typeFilter) list = list.filter((c) => c.claim_type === typeFilter);
    if (search.trim()) {
      const q = search.trim().toLowerCase();
      list = list.filter((c) => c.claim_id.toLowerCase().includes(q) || c.policy_no.toLowerCase().includes(q));
    }
    const sorted = [...list];
    if (sort === "recent") sorted.sort((a, b) => new Date(b.status_updated_at) - new Date(a.status_updated_at));
    if (sort === "oldest") sorted.sort((a, b) => new Date(a.status_updated_at) - new Date(b.status_updated_at));
    if (sort === "amount") sorted.sort((a, b) => (b.estimated_payable_inr ?? 0) - (a.estimated_payable_inr ?? 0));
    return sorted;
  }, [claims, statusFilter, typeFilter, search, sort]);

  const types = [...new Set((claims ?? []).map((c) => c.claim_type))];

  return (
    <div className="space-y-3">
      <ErrorBanner message={error} />

      {/* Quick status chips */}
      <div className="flex flex-wrap gap-1.5">
        <button onClick={() => setStatusFilter("")}
          className={`rounded-full px-3 py-1 text-xs font-semibold ${!statusFilter ? "bg-ops-600 text-white" : "bg-slate-100 text-slate-600 hover:bg-slate-200"}`}>
          All ({claims?.length ?? 0})
        </button>
        {ALL_STATUSES.filter((s) => counts[s]).map((s) => (
          <button key={s} onClick={() => setStatusFilter(statusFilter === s ? "" : s)}
            className={`rounded-full px-3 py-1 text-xs font-semibold ${statusFilter === s ? "bg-ops-600 text-white" : "bg-slate-100 text-slate-600 hover:bg-slate-200"}`}>
            {s.replaceAll("_", " ")} ({counts[s]})
          </button>
        ))}
      </div>

      {/* Filter row */}
      <div className="flex flex-wrap gap-2">
        <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search claim ID or policy…"
          className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
        <select value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)} className="rounded-lg border border-slate-300 px-2 py-1.5 text-sm">
          <option value="">All types</option>
          {types.map((t) => <option key={t} value={t}>{t.replaceAll("_", " ")}</option>)}
        </select>
        <select value={sort} onChange={(e) => setSort(e.target.value)} className="rounded-lg border border-slate-300 px-2 py-1.5 text-sm">
          <option value="recent">Recently updated</option>
          <option value="oldest">Waiting longest</option>
          <option value="amount">Highest amount</option>
        </select>
      </div>

      {/* Table */}
      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-500">
              <th className="px-3 py-2">Claim</th>
              <th className="px-3 py-2">Policy</th>
              <th className="px-3 py-2">Type</th>
              <th className="px-3 py-2">Status</th>
              <th className="px-3 py-2 text-right">Payout</th>
              <th className="px-3 py-2">Flags</th>
              <th className="px-3 py-2 text-right">Waiting</th>
            </tr>
          </thead>
          <tbody>
            {!claims && (
              <tr><td colSpan={7} className="px-3 py-8 text-center text-slate-400">Loading queue…</td></tr>
            )}
            {claims && visible.length === 0 && (
              <tr><td colSpan={7} className="px-3 py-8 text-center text-slate-400">No claims match these filters.</td></tr>
            )}
            {visible.map((c) => (
              <tr key={c.claim_id} onClick={() => onSelect(c.claim_id)}
                className={`cursor-pointer border-b border-slate-100 last:border-0 hover:bg-ops-50 ${selectedId === c.claim_id ? "bg-ops-50" : ""}`}>
                <td className="px-3 py-2 font-semibold">{c.claim_id}</td>
                <td className="px-3 py-2">{c.policy_no}</td>
                <td className="px-3 py-2 capitalize">{c.claim_type.replaceAll("_", " ")}</td>
                <td className="px-3 py-2"><StatusPill status={c.status} /></td>
                <td className="px-3 py-2 text-right font-medium">{formatINR(c.estimated_payable_inr)}</td>
                <td className="px-3 py-2">
                  <div className="flex flex-wrap gap-1">
                    {c.flags.length ? c.flags.map((f) => <FlagPill key={f} flag={f} />) : <span className="text-slate-300">—</span>}
                  </div>
                </td>
                <td className={`px-3 py-2 text-right ${daysInStatus(c.status_updated_at) >= 2 ? "font-semibold text-red-600" : "text-slate-500"}`}>
                  {daysInStatus(c.status_updated_at)}d
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="text-xs text-slate-400">Showing {visible.length} of {claims?.length ?? 0} claims · updated {claims ? "live" : "…"} · {formatDateTime(new Date().toISOString())}</p>
    </div>
  );
}
