// ClaimDesk Garage Desk: pick garage -> assigned claims -> estimate form.
import { useEffect, useState } from "react";
import EstimateForm from "./EstimateForm.jsx";
import { api, formatINR } from "./api.js";

export default function App() {
  const [garages, setGarages] = useState(null);
  const [garageId, setGarageId] = useState(localStorage.getItem("garagedesk:id") ?? "");
  const [claims, setClaims] = useState(null);
  const [openClaim, setOpenClaim] = useState(null);
  const [claimDetail, setClaimDetail] = useState(null);
  const [submitted, setSubmitted] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.listGarages().then(setGarages).catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    if (!garageId) return;
    localStorage.setItem("garagedesk:id", garageId);
    setOpenClaim(null);
    setSubmitted(null);
    api.garageClaims(garageId).then(setClaims).catch((e) => setError(e.message));
  }, [garageId]);

  async function openClaimDetail(id) {
    setSubmitted(null);
    setClaimDetail(null);
    setOpenClaim(id);
    try {
      setClaimDetail(await api.getClaim(id));
    } catch (e) {
      setError(e.message);
    }
  }

  const garage = garages?.find((g) => g.garage_id === garageId);

  return (
    <div className="mx-auto min-h-screen max-w-3xl px-4 pb-16">
      <header className="py-5">
        <h1 className="text-xl font-bold tracking-tight">ClaimDesk <span className="text-garage-600">Garage</span></h1>
        <p className="text-xs text-slate-500">Inspect the damage, price the repair, send it to the claims team.</p>
      </header>

      {error && <div className="mb-4 rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}

      {/* Garage picker */}
      <div className="mb-5">
        <label className="mb-1 block text-sm font-medium">Your workshop</label>
        <select value={garageId} onChange={(e) => setGarageId(e.target.value)}
          className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm">
          <option value="">Select your garage…</option>
          {garages?.map((g) => (
            <option key={g.garage_id} value={g.garage_id}>{g.name} — {g.city} {g.network ? "(network)" : ""}</option>
          ))}
        </select>
      </div>

      {garageId && submitted && (
        <div className="mb-5 rounded-xl border border-green-200 bg-green-50 p-5 text-center">
          <p className="text-3xl">✅</p>
          <h2 className="mt-1 font-bold text-green-900">Estimate sent to the claims team</h2>
          <p className="mt-1 text-sm text-green-800">
            Claim {submitted.claim_id} is now <strong>{submitted.status.replaceAll("_", " ")}</strong>
            {submitted.estimated_payable_inr !== null && <> · estimated payout {formatINR(submitted.estimated_payable_inr)}</>}
          </p>
          <button onClick={() => { setSubmitted(null); setOpenClaim(null); api.garageClaims(garageId).then(setClaims); }}
            className="mt-3 rounded-lg border border-green-300 px-4 py-2 text-sm font-medium text-green-800">
            Back to my claims
          </button>
        </div>
      )}

      {garageId && !openClaim && claims && (
        <div className="space-y-2">
          <h2 className="text-sm font-bold uppercase tracking-wide text-slate-500">
            Claims at {garage?.name} ({claims.length})
          </h2>
          {claims.length === 0 && (
            <p className="rounded-xl border border-slate-200 bg-white p-6 text-center text-sm text-slate-400">
              No claims assigned to this garage yet.
            </p>
          )}
          {claims.map((c) => (
            <button key={c.claim_id} onClick={() => openClaimDetail(c.claim_id)}
              className="flex w-full items-center justify-between rounded-xl border border-slate-200 bg-white p-4 text-left hover:border-garage-500">
              <div>
                <p className="font-semibold">{c.claim_id} <span className="ml-1 text-xs font-normal text-slate-400">{c.claim_type.replaceAll("_", " ")}</span></p>
                <p className="text-xs text-slate-500">policy {c.policy_no} · incident {c.incident_date}</p>
              </div>
              <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${c.estimated_payable_inr !== null ? "bg-green-100 text-green-800" : "bg-amber-100 text-amber-800"}`}>
                {c.estimated_payable_inr !== null ? `Priced ${formatINR(c.estimated_payable_inr)}` : "Needs estimate"}
              </span>
            </button>
          ))}
        </div>
      )}

      {garageId && openClaim && claimDetail && !submitted && (
        <div className="space-y-4">
          <button onClick={() => setOpenClaim(null)} className="text-sm font-medium text-garage-600">← All claims</button>
          <div className="rounded-xl border border-slate-200 bg-white p-5">
            <h2 className="font-bold">{claimDetail.claim_id} · {claimDetail.claim_type.replaceAll("_", " ")}</h2>
            <p className="mt-1 text-sm text-slate-600">{claimDetail.description}</p>
            <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-1 text-xs text-slate-600">
              <dt>Incident</dt><dd>{claimDetail.incident_date}</dd>
              <dt>Vehicle</dt><dd>{claimDetail.policy_no}</dd>
              <dt>Documents received</dt><dd>{claimDetail.documents_submitted.join(", ") || "none yet"}</dd>
              <dt>Licence valid</dt><dd>{claimDetail.declarations.driver_had_valid_licence ? "yes" : "NO"}</dd>
            </dl>
          </div>
          <div className="rounded-xl border border-garage-100 bg-white p-5">
            <h3 className="mb-3 text-sm font-bold uppercase tracking-wide text-garage-700">Repair estimate</h3>
            <EstimateForm claim={claimDetail} onSubmitted={setSubmitted} />
          </div>
        </div>
      )}
    </div>
  );
}
