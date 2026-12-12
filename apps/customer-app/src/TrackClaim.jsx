// TrackClaim: claim ID lookup + status timeline + "what we need from you".
import { useEffect, useState } from "react";
import { api, formatINR, formatDateTime } from "./api.js";
import { ErrorBanner, Spinner, StatusBadge, StatusTimeline, statusNext } from "./components.jsx";

export default function TrackClaim() {
  const [claimId, setClaimId] = useState(localStorage.getItem("claimdesk:lastClaim") ?? "");
  const [claim, setClaim] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  async function load(id) {
    setError(null);
    setBusy(true);
    try {
      const c = await api.getClaim(id.trim());
      setClaim(c);
      localStorage.setItem("claimdesk:lastClaim", id.trim());
    } catch (err) {
      setClaim(null);
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    if (claimId.trim()) load(claimId);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div className="space-y-5">
      <form
        onSubmit={(e) => { e.preventDefault(); load(claimId); }}
        className="flex gap-2"
      >
        <input
          value={claimId}
          onChange={(e) => setClaimId(e.target.value)}
          placeholder="Your claim ID, e.g. CL-0111"
          className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-2 focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100"
        />
        <button type="submit" disabled={busy || !claimId.trim()} className="rounded-lg bg-brand-600 px-4 py-2 font-semibold text-white disabled:opacity-40">
          Track
        </button>
      </form>

      <ErrorBanner message={error} />
      {busy && <Spinner />}

      {claim && (
        <article className="space-y-5">
          <header className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-lg font-bold">{claim.claim_id}</h2>
              <p className="text-sm text-slate-500">
                {claim.claim_type} · incident {claim.incident_date} · {claim.garage_name}
              </p>
            </div>
            <StatusBadge status={claim.status} />
          </header>

          <StatusTimeline status={claim.status} />

          <p className="rounded-xl bg-brand-50 px-4 py-3 text-sm text-brand-700">
            <strong>What happens next:</strong> {statusNext(claim.status)}
          </p>

          {claim.status === "DOCS_PENDING" && (
            <section className="rounded-xl border border-amber-200 bg-amber-50 p-4">
              <p className="font-semibold text-amber-900">We're waiting on documents</p>
              <p className="mt-1 text-sm text-amber-800">
                Please share the pending documents with our team or your garage as soon as you can —
                reminders go out every few days, and claims with no activity for 15 days are auto-closed.
              </p>
            </section>
          )}

          {claim.estimated_payable_inr !== null && (
            <section className="rounded-xl border border-green-200 bg-green-50 p-4">
              <p className="font-semibold text-green-900">Estimated payout</p>
              <p className="text-2xl font-bold text-green-800">{formatINR(claim.estimated_payable_inr)}</p>
              <p className="mt-1 text-xs text-green-700">After depreciation and the ₹1,000 deductible, capped by your policy's IDV.</p>
            </section>
          )}

          <section className="rounded-xl border border-slate-200 bg-white p-4">
            <p className="font-semibold">History</p>
            <ol className="mt-2 space-y-3">
              {claim.status_history.map((h, i) => (
                <li key={i} className="flex gap-3 text-sm">
                  <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-brand-400" />
                  <div>
                    <p className="font-medium">
                      {h.from_status && h.from_status !== h.to_status ? `${h.from_status} → ${h.to_status}` : h.to_status}
                    </p>
                    {h.note && <p className="text-slate-600">{h.note}</p>}
                    <p className="text-xs text-slate-400">{formatDateTime(h.created_at)} · {h.actor}</p>
                  </div>
                </li>
              ))}
            </ol>
          </section>
        </article>
      )}
    </div>
  );
}
