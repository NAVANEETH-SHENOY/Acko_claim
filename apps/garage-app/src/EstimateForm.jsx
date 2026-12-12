// EstimateForm: the expert grid first (garage knows parts and prices);
// free-text AI parsing is an optional assist, never the default (user direction).
import { useEffect, useState } from "react";
import { api, formatINR } from "./api.js";

const PART_TYPES = ["plastic", "rubber", "fibreglass", "glass", "paint", "labour", "metal", "total"];

export default function EstimateForm({ claim, onSubmitted }) {
  const [lines, setLines] = useState(null); // null = still loading the checklist
  const [showText, setShowText] = useState(false); // AI assist is opt-in
  const [text, setText] = useState("");
  const [parsing, setParsing] = useState(false);
  const [source, setSource] = useState(null); // 'ai' | 'template' | null
  const [notice, setNotice] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  // Default path: pre-fill the checklist with price-index suggestions so the
  // garage can go straight to typing amounts. No prose required.
  useEffect(() => {
    api
      .parseText("", claim.claim_type)
      .then((out) => setLines(out.lines))
      .catch((e) => setError(e.message));
  }, [claim.claim_type]);

  async function parse() {
    setParsing(true);
    setError(null);
    try {
      const out = await api.parseText(text, claim.claim_type);
      setLines(out.lines);
      if (out.source === "ai") {
        setSource("ai");
        setNotice("Parsed by AI from your description — please verify every line and fill in the amounts.");
      } else {
        setSource("template");
        setNotice(`AI parsing unavailable (${out.reason ?? "no key"}) — showing the standard checklist instead.`);
      }
    } catch (e) {
      setError(e.message);
    } finally {
      setParsing(false);
    }
  }

  async function submit() {
    const complete = (lines ?? []).filter((l) => l.item.trim() && Number(l.amount_inr) > 0);
    if (!complete.length) {
      setError("Add at least one line with an amount.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const detail = await api.submitEstimate(
        claim.claim_id,
        complete.map((l) => ({ item: l.item.trim(), part_type: l.part_type, amount_inr: Number(l.amount_inr) })),
        source === "ai"
      );
      onSubmitted(detail);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  function updateLine(i, patch) {
    setLines(lines.map((l, j) => (j === i ? { ...l, ...patch } : l)));
  }

  if (lines === null) {
    return <p className="text-sm text-slate-400">Loading estimate checklist…</p>;
  }

  return (
    <div className="space-y-4">
      {error && <div className="rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}

      {/* Expert grid — the default. Item · part type · amount, suggestions included. */}
      <div className="space-y-2">
        {notice && (
          <div className={`rounded-lg px-4 py-3 text-sm ${source === "ai" ? "bg-garage-50 text-garage-700" : "bg-amber-50 text-amber-800"}`}>
            {notice}
          </div>
        )}
        {lines.map((line, i) => (
          <div key={i} className="flex flex-wrap items-center gap-2">
            <input value={line.item} onChange={(e) => updateLine(i, { item: e.target.value })}
              placeholder="Item" className="min-w-0 flex-1 rounded-lg border border-slate-300 px-2 py-2 text-sm" />
            <select value={line.part_type} onChange={(e) => updateLine(i, { part_type: e.target.value })}
              className="rounded-lg border border-slate-300 px-2 py-2 text-sm">
              {PART_TYPES.map((p) => <option key={p} value={p}>{p}</option>)}
            </select>
            <div className="relative">
              <input type="number" min="0" value={line.amount_inr ?? ""}
                onChange={(e) => updateLine(i, { amount_inr: e.target.value })}
                placeholder="₹ amount"
                className="w-36 rounded-lg border border-slate-300 px-2 py-2 text-sm" />
              {line.suggested_amount_inr !== null && line.amount_inr == null && (
                <span className="pointer-events-none absolute -top-4 right-0 text-[10px] text-slate-400">
                  suggested {formatINR(line.suggested_amount_inr)}
                </span>
              )}
            </div>
            <button onClick={() => setLines(lines.filter((_, j) => j !== i))}
              className="px-1 text-slate-400 hover:text-red-500" aria-label="Remove">✕</button>
          </div>
        ))}
        <button onClick={() => setLines([...lines, { item: "", part_type: "plastic", suggested_amount_inr: null, amount_inr: "" }])}
          className="text-sm font-medium text-garage-600 hover:text-garage-700">+ Add line</button>
      </div>

      <div className="flex justify-between border-t border-slate-200 pt-2 text-sm font-bold">
        <span>Gross estimate</span>
        <span>{formatINR(lines.reduce((s, l) => s + (Number(l.amount_inr) || 0), 0))}</span>
      </div>

      <button onClick={submit} disabled={busy}
        className="rounded-lg bg-garage-600 px-5 py-2.5 text-sm font-semibold text-white disabled:opacity-40">
        {busy ? "Submitting…" : "Submit estimate to ops"}
      </button>

      {/* Optional assist: messy damage that's awkward to itemise upfront. */}
      <div className="border-t border-slate-100 pt-3">
        <button onClick={() => setShowText(!showText)} className="text-xs font-medium text-slate-400 hover:text-garage-600">
          {showText ? "− Hide description box" : "Prefer describing the damage in words? (AI structures it into lines)"}
        </button>
        {showText && (
          <div className="mt-2 space-y-2">
            <textarea rows={3} value={text} onChange={(e) => setText(e.target.value)}
              placeholder="e.g. whole front end smashed — bumper cracked, headlight broken, not sure what else is bent"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
            <div className="flex flex-wrap items-center gap-2">
              <button onClick={parse} disabled={parsing || !text.trim()}
                className="rounded-lg border border-garage-500 px-4 py-2 text-sm font-semibold text-garage-700 disabled:opacity-40">
                {parsing ? "Parsing…" : "Parse into lines with AI ✨"}
              </button>
              <span className="text-xs text-slate-400">
                Replaces the lines above. The AI only structures words — it never sets prices.
              </span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
