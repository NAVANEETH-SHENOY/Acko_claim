// Claim detail: everything on one claim + ops actions, all audited server-side.
import { useEffect, useState } from "react";
import { api, daysInStatus, formatDateTime, formatINR } from "./api.js";
import { ErrorBanner, FlagPill, StatusPill } from "./components.jsx";

const OPS_STATUSES = [
  "DOCS_PENDING", "MANUAL_REVIEW", "SENIOR_REVIEW", "CUSTOMER_CONFIRMATION_PENDING",
  "FAST_TRACK_APPROVED", "REJECT_RECOMMENDED", "APPROVED", "REJECTED", "SETTLED", "AUTO_CLOSED",
];

const RISK_STYLES = {
  LOW: "bg-green-100 text-green-800",
  MEDIUM: "bg-amber-100 text-amber-800",
  HIGH: "bg-red-100 text-red-800",
};

// Level 3 (PO-approved): AI reads the case file and briefs the reviewer.
// Advisory only — the human still decides. Fails soft when no key is set.
function AiSummaryCard({ claimId }) {
  const [state, setState] = useState("idle"); // idle | busy | done | error
  const [result, setResult] = useState(null);
  const [errMsg, setErrMsg] = useState(null);
  const [showCaseFile, setShowCaseFile] = useState(false);

  async function brief() {
    setState("busy");
    setErrMsg(null);
    try {
      const out = await api.aiSummary(claimId);
      if (out.source === "gemini") {
        setResult(out);
        setState("done");
      } else {
        setErrMsg(out.reason || "AI unavailable");
        setState("error");
      }
    } catch (e) {
      setErrMsg(e.message);
      setState("error");
    }
  }

  return (
    <section className="rounded-xl border border-violet-200 bg-violet-50 p-4">
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-sm font-bold uppercase tracking-wide text-violet-700">AI case summary</h3>
        <span className="rounded bg-violet-100 px-1.5 py-0.5 text-[10px] font-semibold text-violet-600">ADVISORY</span>
      </div>

      {state === "idle" && (
        <>
          <p className="mt-1 text-xs text-violet-700/70">
            The agent reads the case file — status, flags, engine trace, history — and briefs you. It never decides.
          </p>
          <button onClick={brief}
            className="mt-2 rounded-lg bg-violet-600 px-4 py-2 text-sm font-semibold text-white hover:bg-violet-700">
            ✦ Brief me
          </button>
        </>
      )}

      {state === "busy" && <p className="mt-2 animate-pulse text-sm text-violet-600">Reading the case file…</p>}

      {state === "error" && (
        <div className="mt-2">
          <p className="rounded-lg bg-white px-3 py-2 text-xs text-slate-500">AI unavailable — {errMsg}</p>
          <button onClick={brief} className="mt-2 text-xs font-medium text-violet-600 hover:text-violet-700">Try again</button>
        </div>
      )}

      {state === "done" && result && (
        <div className="mt-2 space-y-2">
          <div className="flex items-center gap-2">
            <span className={`rounded px-2 py-0.5 text-xs font-bold ${RISK_STYLES[result.risk] ?? "bg-slate-100 text-slate-600"}`}>
              {result.risk} RISK
            </span>
            <span className="text-[10px] text-slate-400">{result.model}</span>
          </div>
          <p className="text-sm leading-relaxed text-slate-700">{result.summary}</p>
          {result.recommended_action && (
            <p className="text-sm text-slate-600"><strong>Suggested:</strong> {result.recommended_action}</p>
          )}
          <p className="text-[10px] text-slate-400">Advisory only — you decide and every action stays in the audit trail.</p>
          <div className="flex gap-3 text-xs">
            <button onClick={brief} className="font-medium text-violet-600 hover:text-violet-700">↻ Re-brief</button>
            <button onClick={() => setShowCaseFile(!showCaseFile)} className="font-medium text-slate-400 hover:text-slate-600">
              {showCaseFile ? "Hide what the AI saw" : "What did the AI see?"}
            </button>
          </div>
          {showCaseFile && (
            <pre className="max-h-48 overflow-auto rounded-lg bg-white p-2 text-[10px] leading-snug text-slate-500">
              {JSON.stringify(result.case_file, null, 2)}
            </pre>
          )}
        </div>
      )}
    </section>
  );
}

export default function ClaimDetail({ claimId, onBack, onChanged }) {
  const [claim, setClaim] = useState(null);
  const [error, setError] = useState(null);
  const [actionError, setActionError] = useState(null);
  const [note, setNote] = useState("");
  const [newStatus, setNewStatus] = useState("");
  const [statusNote, setStatusNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [confirmReject, setConfirmReject] = useState(false);

  async function load() {
    try {
      setClaim(await api.getClaim(claimId));
      setError(null);
    } catch (e) {
      setError(e.message);
    }
  }

  useEffect(() => { load(); /* eslint-disable-next-line */ }, [claimId]);

  async function submitStatus() {
    setActionError(null);
    if (!newStatus) return;
    // Two-step human confirmation for rejections (B4: humans confirm rejections).
    if (newStatus === "REJECT_RECOMMENDED" && !confirmReject) {
      setConfirmReject(true);
      return;
    }
    setBusy(true);
    try {
      await api.updateStatus(claimId, newStatus, statusNote);
      setNewStatus(""); setStatusNote(""); setConfirmReject(false);
      await load();
      onChanged?.();
    } catch (e) {
      setActionError(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function submitNote() {
    if (!note.trim()) return;
    setActionError(null);
    setBusy(true);
    try {
      await api.addNote(claimId, note.trim());
      setNote("");
      await load();
    } catch (e) {
      setActionError(e.message);
    } finally {
      setBusy(false);
    }
  }

  if (error) return <ErrorBanner message={error} />;
  if (!claim) return <p className="animate-pulse text-sm text-slate-500">Loading claim…</p>;

  return (
    <div className="space-y-4">
      <button onClick={onBack} className="text-sm font-medium text-ops-600 hover:text-ops-700">← Back to queue</button>

      <header className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-xl font-bold">{claim.claim_id}</h2>
          <p className="text-sm text-slate-500">
            {claim.claim_type.replaceAll("_", " ")} · incident {claim.incident_date} · reported {formatDateTime(claim.reported_at)}
          </p>
        </div>
        <div className="text-right">
          <StatusPill status={claim.status} />
          <p className="mt-1 text-xs text-slate-500">{daysInStatus(claim.status_updated_at)}d in this status</p>
        </div>
      </header>

      <ErrorBanner message={actionError} />

      <div className="grid gap-4 lg:grid-cols-2">
        {/* Left column: facts */}
        <div className="space-y-4">
          <section className="rounded-xl border border-slate-200 bg-white p-4">
            <h3 className="mb-2 text-sm font-bold uppercase tracking-wide text-slate-500">Policy & vehicle</h3>
            <p className="text-sm"><strong>{claim.policy_no}</strong></p>
            <p className="mt-1 text-sm text-slate-600">
              {claim.garage_name} · {claim.garage_network ? "network (cashless)" : "out of network (reimbursement)"}
            </p>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-4">
            <h3 className="mb-2 text-sm font-bold uppercase tracking-wide text-slate-500">Description</h3>
            <p className="text-sm text-slate-700">{claim.description || "—"}</p>
            <dl className="mt-2 grid grid-cols-2 gap-x-4 gap-y-1 text-xs text-slate-600">
              <dt>Licence</dt><dd>{claim.declarations.driver_had_valid_licence ? "Valid ✓" : "NOT valid"}</dd>
              <dt>Alcohol</dt><dd>{claim.declarations.alcohol_involved ? "Involved" : "No"}</dd>
              <dt>Commercial use</dt><dd>{claim.declarations.commercial_use ? "Yes" : "No"}</dd>
              <dt>Cause</dt><dd className="capitalize">{claim.declarations.cause?.replaceAll("_", " ")}</dd>
            </dl>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-4">
            <h3 className="mb-2 text-sm font-bold uppercase tracking-wide text-slate-500">Documents</h3>
            <div className="flex flex-wrap gap-1.5">
              {claim.documents_submitted.length
                ? claim.documents_submitted.map((d) => (
                    <a key={d} href={`/api/claims/${claim.claim_id}/documents/${d}/file`} target="_blank" rel="noreferrer"
                       className="rounded bg-green-50 px-2 py-1 text-xs font-medium text-green-800 underline decoration-green-300 hover:bg-green-100">
                      {d} ↗
                    </a>
                  ))
                : <span className="text-sm text-slate-400">None submitted</span>}
            </div>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-4">
            <h3 className="mb-2 text-sm font-bold uppercase tracking-wide text-slate-500">Estimate</h3>
            {claim.estimate_lines.length === 0 ? (
              <p className="rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-800">
                Awaiting repair estimate from {claim.garage_name} — they inspect the vehicle and submit it through their garage desk.
              </p>
            ) : (
              <>
                <table className="w-full text-sm">
                  <tbody>
                    {claim.estimate_lines.map((l, i) => (
                      <tr key={i} className="border-b border-slate-100 last:border-0">
                        <td className="py-1.5">{l.item}</td>
                        <td className="py-1.5 capitalize text-slate-500">{l.part_type}</td>
                        <td className="py-1.5 text-right font-medium">{formatINR(l.amount_inr)}</td>
                        {l.depreciated_inr !== null && (
                          <td className="py-1.5 text-right text-xs text-slate-400">→ {formatINR(l.depreciated_inr)}</td>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
                <div className="mt-2 flex justify-between border-t border-slate-200 pt-2 text-sm font-bold">
                  <span>Estimated payable</span>
                  <span>{formatINR(claim.estimated_payable_inr)}</span>
                </div>
              </>
            )}
          </section>
        </div>

        {/* Right column: AI brief, flags, actions, audit */}
        <div className="space-y-4">
          <AiSummaryCard claimId={claim.claim_id} />

          <section className="rounded-xl border border-slate-200 bg-white p-4">
            <h3 className="mb-2 text-sm font-bold uppercase tracking-wide text-slate-500">Flags & engine notes</h3>
            <div className="flex flex-wrap gap-1.5">
              {claim.flags.length ? claim.flags.map((f) => <FlagPill key={f} flag={f} />) : <span className="text-sm text-slate-400">No flags</span>}
            </div>
            {claim.engine_trace.length > 0 && (
              <ul className="mt-2 space-y-1 text-xs text-slate-600">
                {claim.engine_trace.map((t, i) => <li key={i}>• {t}</li>)}
              </ul>
            )}
          </section>

          <section className="rounded-xl border border-ops-100 bg-ops-50 p-4">
            <h3 className="mb-2 text-sm font-bold uppercase tracking-wide text-ops-700">Actions</h3>
            <div className="space-y-2">
              <select value={newStatus} onChange={(e) => { setNewStatus(e.target.value); setConfirmReject(false); }}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm">
                <option value="">Change status to…</option>
                {OPS_STATUSES.filter((s) => s !== claim.status).map((s) => (
                  <option key={s} value={s}>{s.replaceAll("_", " ")}</option>
                ))}
              </select>
              <input value={statusNote} onChange={(e) => setStatusNote(e.target.value)} placeholder="Reason (recommended)"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              {confirmReject && (
                <p className="rounded-lg bg-red-50 px-3 py-2 text-xs font-medium text-red-700">
                  Confirm: you're recommending rejection. The customer is NOT notified automatically — a human must finalise it.
                </p>
              )}
              <button onClick={submitStatus} disabled={!newStatus || busy}
                className={`w-full rounded-lg px-4 py-2 text-sm font-semibold text-white disabled:opacity-40 ${confirmReject ? "bg-red-600" : "bg-ops-600"}`}>
                {confirmReject ? "Confirm rejection recommendation" : "Apply status change"}
              </button>
              <div className="flex gap-2 border-t border-ops-100 pt-2">
                <input value={note} onChange={(e) => setNote(e.target.value)} placeholder="Add a note to the audit trail…"
                  className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                <button onClick={submitNote} disabled={!note.trim() || busy}
                  className="rounded-lg border border-ops-500 px-3 py-2 text-sm font-semibold text-ops-600 disabled:opacity-40">
                  Note
                </button>
              </div>
            </div>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-4">
            <h3 className="mb-2 text-sm font-bold uppercase tracking-wide text-slate-500">Audit trail</h3>
            <ol className="space-y-3">
              {claim.status_history.map((h, i) => (
                <li key={i} className="flex gap-3 text-sm">
                  <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-slate-300" />
                  <div>
                    <p className="font-medium">
                      {h.from_status && h.from_status !== h.to_status ? `${h.from_status} → ${h.to_status}` : h.to_status}
                      <span className={`ml-2 rounded px-1.5 py-0.5 text-[10px] font-bold ${h.actor === "OPS" ? "bg-ops-100 text-ops-700" : "bg-slate-100 text-slate-500"}`}>{h.actor}</span>
                    </p>
                    {h.note && <p className="text-slate-600">{h.note}</p>}
                    <p className="text-xs text-slate-400">{formatDateTime(h.created_at)}</p>
                  </div>
                </li>
              ))}
            </ol>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-4">
            <h3 className="mb-2 text-sm font-bold uppercase tracking-wide text-slate-500">Notifications sent</h3>
            {claim.notifications.length ? (
              <ul className="space-y-1 text-sm">
                {claim.notifications.map((n, i) => (
                  <li key={i} className="flex justify-between gap-2">
                    <span><strong>{n.template}</strong> → {n.recipient.replaceAll("_", " ")}</span>
                    <span className="text-xs text-slate-400">{formatDateTime(n.created_at)}</span>
                  </li>
                ))}
              </ul>
            ) : <p className="text-sm text-slate-400">None yet</p>}
          </section>
        </div>
      </div>
    </div>
  );
}
