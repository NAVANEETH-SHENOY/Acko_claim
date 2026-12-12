// Shared presentational bits for the customer app.

const STATUS_COPY = {
  SUBMITTED: { label: "Submitted", tone: "bg-slate-100 text-slate-700", next: "We've received your claim and it's entering our checks." },
  DOCS_PENDING: { label: "Documents needed", tone: "bg-amber-100 text-amber-800", next: "We need a few documents from you before we can proceed." },
  MANUAL_REVIEW: { label: "Under review", tone: "bg-blue-100 text-blue-800", next: "Our claims officer is reviewing the details." },
  SENIOR_REVIEW: { label: "Senior review", tone: "bg-purple-100 text-purple-800", next: "A senior officer is looking at this claim personally." },
  CUSTOMER_CONFIRMATION_PENDING: { label: "Your decision needed", tone: "bg-yellow-100 text-yellow-800", next: "Please confirm below whether you'd like to go ahead." },
  FAST_TRACK_APPROVED: { label: "Approved — fast track", tone: "bg-green-100 text-green-800", next: "Good news — your claim was approved and repair can begin." },
  APPROVED: { label: "Approved", tone: "bg-green-100 text-green-800", next: "Your claim is approved. The garage can proceed with repairs." },
  REJECT_RECOMMENDED: { label: "Action needed by our team", tone: "bg-red-100 text-red-700", next: "Our team is finalising a decision on this claim." },
  REJECTED: { label: "Not payable", tone: "bg-red-100 text-red-700", next: "Unfortunately this claim isn't covered. Our team will explain why." },
  SETTLED: { label: "Settled", tone: "bg-emerald-100 text-emerald-800", next: "All done — payment has been completed." },
  AUTO_CLOSED: { label: "Closed", tone: "bg-slate-200 text-slate-600", next: "This claim was closed for inactivity. You can still upload the pending documents below." },
};

export function StatusBadge({ status }) {
  const copy = STATUS_COPY[status] ?? { label: status, tone: "bg-slate-100 text-slate-700" };
  return <span className={`inline-block rounded-full px-3 py-1 text-xs font-semibold ${copy.tone}`}>{copy.label}</span>;
}

export function statusNext(status) {
  return STATUS_COPY[status]?.next ?? "Our team is on it.";
}

// Ordered steps of the claim lifecycle for the timeline.
const STEPS = [
  { key: "filed", label: "Claim filed" },
  { key: "documents", label: "Documents" },
  { key: "review", label: "Review" },
  { key: "decision", label: "Decision" },
  { key: "payment", label: "Payment" },
];

function stepIndexFor(status) {
  if (status === "SUBMITTED") return 0;
  if (status === "DOCS_PENDING") return 1;
  if (["MANUAL_REVIEW", "SENIOR_REVIEW", "CUSTOMER_CONFIRMATION_PENDING"].includes(status)) return 2;
  if (["FAST_TRACK_APPROVED", "APPROVED", "REJECT_RECOMMENDED", "REJECTED"].includes(status)) return 3;
  if (["SETTLED", "AUTO_CLOSED"].includes(status)) return 4;
  return 0;
}

export function StatusTimeline({ status }) {
  const current = stepIndexFor(status);
  return (
    <ol className="flex items-start gap-0">
      {STEPS.map((step, i) => {
        const done = i < current;
        const active = i === current;
        return (
          <li key={step.key} className="flex-1">
            <div className="flex items-center">
              <span
                className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-bold ${
                  done ? "bg-green-500 text-white" : active ? "bg-brand-500 text-white ring-4 ring-brand-100" : "bg-slate-200 text-slate-500"
                }`}
              >
                {done ? "✓" : i + 1}
              </span>
              {i < STEPS.length - 1 && <span className={`h-1 flex-1 ${done ? "bg-green-400" : "bg-slate-200"}`} />}
            </div>
            <p className={`mt-1 text-xs ${active ? "font-semibold text-slate-900" : "text-slate-500"}`}>{step.label}</p>
          </li>
        );
      })}
    </ol>
  );
}

export function ErrorBanner({ message }) {
  if (!message) return null;
  return <div className="rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700">{message}</div>;
}

export function Spinner({ label = "Loading…" }) {
  return <p className="animate-pulse text-sm text-slate-500">{label}</p>;
}
