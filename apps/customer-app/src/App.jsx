// ClaimDesk customer app: file a claim, track a claim.
import { useState } from "react";
import FileClaimWizard from "./FileClaimWizard.jsx";
import TrackClaim from "./TrackClaim.jsx";
import { StatusBadge } from "./components.jsx";

export default function App() {
  const [tab, setTab] = useState("file");
  const [filed, setFiled] = useState(null);
  const [garageStepText] = useState("your chosen garage");

  function handleFiled(out) {
    setFiled(out);
    localStorage.setItem("claimdesk:lastClaim", out.claim_id);
  }

  return (
    <div className="mx-auto min-h-screen max-w-2xl px-4 pb-16">
      <header className="py-6">
        <h1 className="text-2xl font-bold tracking-tight">ClaimDesk</h1>
        <p className="text-sm text-slate-500">Car insurance claims — file it once, follow it to the end.</p>
      </header>

      {filed ? (
        <section className="space-y-5 rounded-2xl border border-green-200 bg-white p-6 shadow-sm">
          <div className="text-center">
            <p className="text-4xl">✅</p>
            <h2 className="mt-2 text-xl font-bold">Your claim is in</h2>
            <p className="mt-1 text-sm text-slate-600">
              Reference <strong>{filed.claim_id}</strong> — save this to track your claim.
            </p>
          </div>
          <div className="rounded-xl bg-slate-50 p-4 text-sm">
            <div className="flex items-center justify-between">
              <span className="font-medium">Current status</span>
              <StatusBadge status={filed.status} />
            </div>
            {filed.missing_documents.length > 0 && (
              <p className="mt-3 rounded-lg bg-amber-50 px-3 py-2 text-amber-800">
                Still needed from you: {filed.missing_documents.join(", ")}
              </p>
            )}
            <p className="mt-3 text-slate-600">
              Next: <strong>{garageStepText ?? "your chosen garage"}</strong> inspects the car and sends us the repair
              estimate — you don't need to arrange anything. We'll keep you updated here.
            </p>
          </div>
          <div className="flex gap-2">
            <button onClick={() => { setTab("track"); setFiled(null); }}
              className="flex-1 rounded-lg bg-brand-600 px-4 py-2.5 font-semibold text-white">
              Track this claim
            </button>
            <button onClick={() => setFiled(null)}
              className="rounded-lg border border-slate-300 px-4 py-2.5 font-medium text-slate-600">
              File another
            </button>
          </div>
        </section>
      ) : (
        <>
          <nav className="mb-6 grid grid-cols-2 gap-1 rounded-xl bg-slate-200/70 p-1" role="tablist">
            {[
              ["file", "File a claim"],
              ["track", "Track a claim"],
            ].map(([key, label]) => (
              <button key={key} role="tab" aria-selected={tab === key} onClick={() => setTab(key)}
                className={`rounded-lg px-4 py-2 text-sm font-semibold transition ${tab === key ? "bg-white text-slate-900 shadow-sm" : "text-slate-500"}`}>
                {label}
              </button>
            ))}
          </nav>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
            {tab === "file" ? <FileClaimWizard onFiled={handleFiled} /> : <TrackClaim />}
          </div>
        </>
      )}
    </div>
  );
}
