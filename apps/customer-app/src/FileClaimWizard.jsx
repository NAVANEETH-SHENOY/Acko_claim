// FileClaimWizard: 4 steps — policy → incident → garage → docs & estimate → review.
import { useMemo, useState } from "react";
import { api, formatINR } from "./api.js";
import { ErrorBanner } from "./components.jsx";

const CLAIM_TYPES = [
  { value: "accident", label: "Accident", hint: "Collision or damage while driving/parked" },
  { value: "theft", label: "Theft", hint: "Vehicle stolen" },
  { value: "flood", label: "Flood", hint: "Water damage from flooding or heavy rain" },
  { value: "glass", label: "Glass", hint: "Windshield or window damage" },
  { value: "fire", label: "Fire", hint: "Fire damage to the vehicle" },
  { value: "other_natural_calamity", label: "Natural calamity", hint: "Storm, landslide, falling objects…" },
];

// Claim type implies the cause for M-6; only breakdown/wear-and-tear is asked
// explicitly (see the exclusion question below).
const CLAIM_TYPE_CAUSE = {
  accident: "collision",
  theft: "theft",
  flood: "natural_calamity",
  glass: "collision",
  fire: "fire",
  other_natural_calamity: "natural_calamity",
};

const DOC_LABELS = {
  RC: "Registration certificate (RC)",
  DRIVING_LICENCE: "Driving licence",
  REPAIR_ESTIMATE: "Repair estimate from the garage",
  PHOTOS: "Photos of the damage",
  FIR: "FIR copy (police complaint)",
  BOTH_KEYS: "Both vehicle keys",
};

const STEP_TITLES = ["Your policy", "What happened", "Garage", "Documents", "Review"];

// Documents are now files (decision 22); the estimate is the garage's job.
const PART_TYPES = [];

export default function FileClaimWizard({ onFiled }) {
  const [step, setStep] = useState(0);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  // Step 0 — policy
  const [policyNo, setPolicyNo] = useState("");
  const [regNo, setRegNo] = useState("");
  const [policy, setPolicy] = useState(null);

  // Step 1 — incident
  const [claimType, setClaimType] = useState("");
  const [incidentDate, setIncidentDate] = useState("");
  const [description, setDescription] = useState("");
  const [decl, setDecl] = useState({ driver_had_valid_licence: true, alcohol_involved: false, commercial_use: false });
  // M-6 exclusion question. We infer `cause` from the claim type (collision /
  // theft / natural_calamity / fire) and only ask the one thing we can't infer:
  // whether the real cause is a breakdown or wear-and-tear (both excluded).
  const [notSudden, setNotSudden] = useState("");

  // The cause sent to the backend: an explicit breakdown/wear-and-tear answer
  // wins (it drives the M-6 exclusion, e.g. practice claim PC-6); otherwise the
  // claim type implies the cause.
  const cause = notSudden || CLAIM_TYPE_CAUSE[claimType] || "collision";

  // Step 2 — garage
  const [garages, setGarages] = useState(null);
  const [garageId, setGarageId] = useState("");

  // Step 3 — documents (real file uploads; decision 22)
  const [requirements, setRequirements] = useState(null);
  const [docFiles, setDocFiles] = useState({});

  const requiredDocs = useMemo(() => {
    if (!requirements || !claimType) return [];
    return requirements[claimType] ?? requirements.flood;
  }, [requirements, claimType]);

  async function verifyPolicy(e) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      setPolicy(await api.lookupPolicy(policyNo.trim(), regNo.trim()));
    } catch (err) {
      setPolicy(null);
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  function loadStepData(s) {
    // s = the step being ENTERED (called right after setStep, so we can't
    // rely on the closure's stale `step` value).
    if (s === 2 && !garages) api.listGarages().then(setGarages).catch((e) => setError(e.message));
    if (s === 3 && !requirements) api.docRequirements().then(setRequirements).catch((e) => setError(e.message));
  }

  async function submit() {
    setError(null);
    setBusy(true);
    try {
      const claim_id = "CL-" + Date.now().toString().slice(-6);
      const out = await api.fileClaim({
        claim_id,
        policy_no: policy.policy_no,
        claim_type: claimType,
        incident_date: incidentDate,
        reported_at: new Date().toISOString().slice(0, 19),
        garage_id: garageId,
        description: description.trim(),
        declarations: { ...decl, cause },
        // Decision 22: the customer no longer supplies estimates; documents
        // are uploaded as files right after filing.
        documents_submitted: Object.keys(docFiles).filter((k) => docFiles[k]),
        estimate: [],
      });
      // Upload the actual files (best-effort; metadata already recorded)
      for (const [docType, file] of Object.entries(docFiles)) {
        if (!file) continue;
        const form = new FormData();
        form.append("doc_type", docType);
        form.append("file", file);
        try {
          await fetch(`/api/claims/${claim_id}/documents`, { method: "POST", body: form });
        } catch { /* file upload is polish; metadata stands */ }
      }
      onFiled(out);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const canNext = () => {
    if (step === 0) return !!policy;
    if (step === 1) return claimType && incidentDate && description.trim().length >= 10;
    if (step === 2) return !!garageId;
    if (step === 3) return true;
    return true;
  };

  function next() {
    if (step < 4) {
      const s = step + 1;
      setStep(s);
      loadStepData(s);
    } else {
      submit();
    }
  }

  return (
    <div className="space-y-5">
      {/* Progress */}
      <ol className="flex gap-2 text-xs">
        {STEP_TITLES.map((t, i) => (
          <li key={t} className={`flex-1 rounded-lg px-2 py-1.5 text-center font-medium ${i === step ? "bg-brand-500 text-white" : i < step ? "bg-brand-100 text-brand-700" : "bg-slate-100 text-slate-500"}`}>
            {i + 1}. {t}
          </li>
        ))}
      </ol>

      <ErrorBanner message={error} />

      {step === 0 && (
        <section className="space-y-4">
          <p className="text-sm text-slate-600">Enter the details exactly as they appear on your policy document.</p>
          <form onSubmit={verifyPolicy} className="space-y-3">
            <label className="block">
              <span className="mb-1 block text-sm font-medium">Policy number</span>
              <input value={policyNo} onChange={(e) => setPolicyNo(e.target.value)} placeholder="e.g. MP-1006" className="w-full rounded-lg border border-slate-300 px-3 py-2 focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100" />
            </label>
            <label className="block">
              <span className="mb-1 block text-sm font-medium">Vehicle registration number</span>
              <input value={regNo} onChange={(e) => setRegNo(e.target.value)} placeholder="e.g. KA-03-LM-4321" className="w-full rounded-lg border border-slate-300 px-3 py-2 focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100" />
            </label>
            <button type="submit" disabled={busy || !policyNo.trim() || !regNo.trim()} className="w-full rounded-lg bg-brand-600 px-4 py-2.5 font-semibold text-white disabled:opacity-40">
              {busy ? "Checking…" : "Find my policy"}
            </button>
          </form>
          {policy && (
            <div className="rounded-xl border border-green-200 bg-green-50 p-4">
              <p className="font-semibold text-green-800">Policy found ✓</p>
              <p className="mt-1 text-sm text-slate-700">
                {policy.holder_first_name} · {policy.vehicle_make_model} ({policy.vehicle_reg_no})<br />
                Cover: {formatINR(policy.idv_inr)} {policy.zero_dep_addon && <span className="ml-1 rounded bg-green-200 px-1.5 py-0.5 text-xs font-semibold text-green-900">Zero-dep</span>}
              </p>
            </div>
          )}
        </section>
      )}

      {step === 1 && (
        <section className="space-y-4">
          <div>
            <span className="mb-2 block text-sm font-medium">What kind of event was it?</span>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
              {CLAIM_TYPES.map((t) => (
                <button key={t.value} type="button" onClick={() => setClaimType(t.value)}
                  className={`rounded-xl border p-3 text-left text-sm transition ${claimType === t.value ? "border-brand-500 bg-brand-50 ring-2 ring-brand-100" : "border-slate-200 bg-white hover:border-slate-300"}`}>
                  <span className="font-semibold">{t.label}</span>
                  <span className="mt-0.5 block text-xs text-slate-500">{t.hint}</span>
                </button>
              ))}
            </div>
          </div>
          <label className="block">
            <span className="mb-1 block text-sm font-medium">When did it happen?</span>
            <input type="date" value={incidentDate} onChange={(e) => setIncidentDate(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
          </label>
          <label className="block">
            <span className="mb-1 block text-sm font-medium">Describe what happened</span>
            <textarea rows={3} value={description} onChange={(e) => setDescription(e.target.value)} placeholder="A few lines is fine — where you were, what got damaged." className="w-full rounded-lg border border-slate-300 px-3 py-2" />
          </label>
          <fieldset className="space-y-2">
            <legend className="text-sm font-medium">A few required questions</legend>
            {[
              ["driver_had_valid_licence", "Did the driver hold a valid licence?"],
              ["alcohol_involved", "Was alcohol or any intoxicant involved?"],
              ["commercial_use", "Was the car being used commercially (e.g. as a taxi)?"],
            ].map(([key, label]) => (
              <label key={key} className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-sm">
                <span>{label}</span>
                <select value={decl[key] ? "yes" : "no"} onChange={(e) => setDecl({ ...decl, [key]: e.target.value === "yes" })} className="rounded border border-slate-300 px-2 py-1">
                  <option value="yes">Yes</option>
                  <option value="no">No</option>
                </select>
              </label>
            ))}
            <div className={`rounded-lg border px-3 py-2 text-sm ${notSudden ? "border-amber-300 bg-amber-50" : "border-slate-200"}`}>
              <label className="block">
                <span>Was the damage caused by a sudden event, or a breakdown / wear and tear?</span>
                <select value={notSudden} onChange={(e) => setNotSudden(e.target.value)} className="mt-1 w-full rounded border border-slate-300 px-2 py-1">
                  <option value="">Sudden event (crash, theft, weather, fire…)</option>
                  <option value="mechanical_breakdown">Mechanical or electrical breakdown</option>
                  <option value="wear_and_tear">Normal wear and tear</option>
                </select>
              </label>
              {notSudden && (
                <p className="mt-1.5 text-xs text-amber-800">
                  Breakdown and wear-and-tear damage usually isn't covered by car insurance — our team will verify this when they review your claim.
                </p>
              )}
            </div>
          </fieldset>
        </section>
      )}

      {step === 2 && (
        <section className="space-y-3">
          <p className="text-sm text-slate-600">Pick where the car will be repaired. Network garages mean <strong>cashless</strong> repair for you.</p>
          {!garages && <p className="animate-pulse text-sm text-slate-500">Loading garages…</p>}
          {garages && garages.map((g) => (
            <button key={g.garage_id} type="button" onClick={() => setGarageId(g.garage_id)}
              className={`flex w-full items-center justify-between rounded-xl border p-3 text-left transition ${garageId === g.garage_id ? "border-brand-500 bg-brand-50 ring-2 ring-brand-100" : "border-slate-200 bg-white hover:border-slate-300"}`}>
              <span>
                <span className="font-semibold">{g.name}</span>
                <span className="block text-xs text-slate-500">{g.city}</span>
              </span>
              {g.network
                ? <span className="rounded-full bg-green-100 px-2.5 py-1 text-xs font-semibold text-green-800">Cashless ✓</span>
                : <span className="rounded-full bg-amber-100 px-2.5 py-1 text-xs font-semibold text-amber-800">You pay, we reimburse</span>}
            </button>
          ))}
        </section>
      )}

      {step === 3 && (
        <section className="space-y-5">
          <div>
            <p className="text-sm font-medium">Upload your documents</p>
            <p className="mb-2 text-xs text-slate-500">
              Photos or scans are fine. Anything you can't upload now, our team will help you submit later —
              but missing documents delay your claim.
            </p>
            <div className="space-y-2">
              {(requirements ? Object.values(requirements).flat().filter((v, i, a) => a.indexOf(v) === i) : Object.keys(DOC_LABELS)).map((doc) => {
                const required = requiredDocs.includes(doc);
                const file = docFiles[doc];
                return (
                  <div key={doc} className={`rounded-lg border px-3 py-2 text-sm ${file ? "border-green-300 bg-green-50" : "border-slate-200"}`}>
                    <div className="flex items-center gap-3">
                      <span className="flex-1">{DOC_LABELS[doc] ?? doc}</span>
                      {required && <span className="rounded bg-brand-100 px-1.5 py-0.5 text-xs font-medium text-brand-700">Required</span>}
                      <label className="cursor-pointer rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-600 hover:border-brand-400">
                        {file ? "Replace" : "Upload"}
                        <input type="file" className="hidden" accept="image/*,.pdf"
                          onChange={(e) => setDocFiles({ ...docFiles, [doc]: e.target.files[0] ?? null })} />
                      </label>
                    </div>
                    {file && <p className="mt-1 pl-1 text-xs text-green-700">✓ {file.name}</p>}
                  </div>
                );
              })}
            </div>
          </div>
          <div className="rounded-xl bg-brand-50 p-4 text-sm text-brand-700">
            <strong>No repair estimate needed from you.</strong> Once you submit, we send the claim to your
            chosen garage — they inspect the car and price the repair directly with our claims team.
          </div>
        </section>
      )}

      {step === 4 && (
        <section className="space-y-4 text-sm">
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <p className="font-semibold">Policy</p>
            <p className="text-slate-600">{policy?.policy_no} — {policy?.vehicle_make_model} ({policy?.vehicle_reg_no})</p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <p className="font-semibold">Incident</p>
            <p className="text-slate-600">{CLAIM_TYPES.find((t) => t.value === claimType)?.label} on {incidentDate}</p>
            <p className="mt-1 text-slate-600">{description}</p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <p className="font-semibold">Garage</p>
            <p className="text-slate-600">{garages?.find((g) => g.garage_id === garageId)?.name ?? garageId}</p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <p className="font-semibold">Documents</p>
            <p className="text-slate-600">
              {Object.entries(docFiles).filter(([, f]) => f).map(([k, f]) => `${DOC_LABELS[k] ?? k} (${f.name})`).join(", ") || "None selected"}
            </p>
          </div>
        </section>
      )}

      {/* Nav */}
      <div className="flex items-center justify-between pt-2">
        <button type="button" onClick={() => setStep(Math.max(0, step - 1))} disabled={step === 0 || busy} className="rounded-lg px-4 py-2 text-sm font-medium text-slate-600 disabled:opacity-30">
          Back
        </button>
        <button type="button" onClick={next} disabled={!canNext() || busy}
          className={`rounded-lg px-6 py-2.5 font-semibold text-white disabled:opacity-40 ${step === 4 ? "bg-green-600" : "bg-brand-600"}`}>
          {step === 4 ? (busy ? "Submitting…" : "Submit claim") : "Continue"}
        </button>
      </div>
    </div>
  );
}
