// ClaimDesk Ops: queue + claim detail. Separate app from the customer site.
import { useState } from "react";
import ClaimDetail from "./ClaimDetail.jsx";
import Queue from "./Queue.jsx";

export default function App() {
  const [selectedId, setSelectedId] = useState(null);

  return (
    <div className="mx-auto min-h-screen max-w-6xl px-4 pb-16">
      <header className="flex items-center justify-between py-5">
        <div>
          <h1 className="text-xl font-bold tracking-tight">ClaimDesk <span className="text-ops-600">Ops</span></h1>
          <p className="text-xs text-slate-500">Claims team desk · every action is audited</p>
        </div>
        <p className="rounded-full bg-ops-100 px-3 py-1 text-xs font-semibold text-ops-700">Ops user</p>
      </header>

      {selectedId
        ? <ClaimDetail claimId={selectedId} onBack={() => setSelectedId(null)} onChanged={() => {}} />
        : <Queue onSelect={setSelectedId} selectedId={selectedId} />}
    </div>
  );
}
