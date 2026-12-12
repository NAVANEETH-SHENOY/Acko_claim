// Shared presentational bits for the ops app.
const TONES = {
  SUBMITTED: "bg-slate-100 text-slate-700",
  DOCS_PENDING: "bg-amber-100 text-amber-800",
  MANUAL_REVIEW: "bg-blue-100 text-blue-800",
  SENIOR_REVIEW: "bg-purple-100 text-purple-800",
  CUSTOMER_CONFIRMATION_PENDING: "bg-yellow-100 text-yellow-800",
  FAST_TRACK_APPROVED: "bg-green-100 text-green-800",
  APPROVED: "bg-green-100 text-green-800",
  REJECT_RECOMMENDED: "bg-red-100 text-red-700",
  REJECTED: "bg-red-100 text-red-700",
  SETTLED: "bg-emerald-100 text-emerald-800",
  AUTO_CLOSED: "bg-slate-200 text-slate-600",
};

export function StatusPill({ status }) {
  return (
    <span className={`inline-block whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-semibold ${TONES[status] ?? "bg-slate-100 text-slate-700"}`}>
      {status.replaceAll("_", " ")}
    </span>
  );
}

export function FlagPill({ flag }) {
  const attention = ["EARLY_CLAIM", "LATE_INTIMATION", "DUPLICATE_SUSPECTED", "TOTAL_LOSS_CANDIDATE", "HIGH_VALUE", "ZERO_DEP_EXHAUSTED", "NCB_ADVISORY", "POLICY_INACTIVE", "EXCLUSION"];
  return (
    <span className={`inline-block whitespace-nowrap rounded px-1.5 py-0.5 text-[11px] font-medium ${attention.includes(flag) ? "bg-orange-100 text-orange-800" : "bg-slate-100 text-slate-600"}`}>
      {flag}
    </span>
  );
}

export function ErrorBanner({ message }) {
  if (!message) return null;
  return <div className="rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700">{message}</div>;
}
