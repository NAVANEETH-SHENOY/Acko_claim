"""AI case summary (Level 3, PO-approved) — the ops reviewer copilot.

The agent READS the case file (status, flags, engine trace, audit data,
estimate vs depreciation, prior claims, notifications) and writes a short
brief for the human reviewer. It never decides: ops still changes every
status by hand, and the summary is advisory text shown in the UI, never
persisted as a decision.

Safety rails:
- Key from env GEMINI_API_KEY (backend/.env), never in code.
- Strict JSON output (responseMimeType application/json); any failure ->
  {"source": "unavailable", ...} and the UI shows a graceful notice.
- One cheap call per click, input capped, temperature 0.
- The payload contains only internal case facts from the kit's data.
"""
import json
import os
import re

import httpx

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models"
MAX_CHARS = 8000

_SYSTEM = (
    "You are an insurance claims reviewer's assistant. You are given the case "
    "file of a motor claim as JSON. Write a briefing for a human claims "
    "reviewer. Output ONLY JSON: {\"summary\": string (2-4 sentences: what "
    "happened, where the claim stands and why, per the engine trace), "
    "\"risk\": string (one of LOW, MEDIUM, HIGH — based on flags like "
    "LATE_INTIMATION, DUPLICATE_SUSPECTED, EXCLUSION, TOTAL_LOSS_CANDIDATE, "
    "HIGH_VALUE and the claim's age), \"recommended_action\": string (one "
    "short sentence, advisory only)}. Be factual: use only the data given, "
    "quote exact rule names and amounts from the trace. Never invent facts."
)


def build_case_file(claim, lines, docs, history, notifications) -> dict:
    """Compact case file from the service layer's rows / namespaces."""
    declarations = getattr(claim, "declarations", None)
    if isinstance(declarations, str):
        try:
            declarations = json.loads(declarations)
        except (ValueError, json.JSONDecodeError):
            declarations = {}
    return {
        "claim": {
            "claim_id": claim.claim_id, "policy_no": claim.policy_no,
            "claim_type": claim.claim_type,
            "incident_date": str(claim.incident_date),
            "status": claim.status,
            "estimated_payable_inr": claim.estimated_payable_inr,
            "declarations": declarations,
            "documents_submitted": docs,
        },
        "estimate_lines": [
            {"item": l.item, "part_type": l.part_type, "amount_inr": l.amount_inr,
             "depreciated_inr": getattr(l, "depreciated_inr", None)}
            for l in lines
        ],
        "flags": json.loads(claim.flags_json or "[]"),
        "engine_trace": json.loads(claim.engine_trace_json or "[]"),
        "prior_claims_on_policy": [
            {"claim_id": h.claim_id, "status": h.status, "incident_date": str(h.incident_date)}
            for h in history
        ],
        "notifications": [
            {"template": n.template, "recipient": n.recipient} for n in notifications
        ],
    }


def _extract_json(text: str) -> dict:
    """Parse the model reply defensively: strips code fences, finds the JSON object."""
    text = (text or "").strip()
    if not text:
        raise ValueError("empty reply")
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.MULTILINE).strip()
    match = re.search(r"\{.*\}", text, re.DOTALL)
    return json.loads(match.group(0) if match else text)


def summarize(case_file: dict) -> dict:
    """Returns {source: 'gemini'|'unavailable', summary?, risk?, recommended_action?, reason?}."""
    key = (os.environ.get("GEMINI_API_KEY") or "").strip()
    if not key or "PASTE_YOUR" in key:
        return {"source": "unavailable", "reason": "GEMINI_API_KEY not set in backend/.env"}

    model = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
    prompt = json.dumps(case_file)[:MAX_CHARS]
    last_reason = "unknown error"
    for attempt in range(2):  # one retry — free tier throws transient 503s
        try:
            resp = httpx.post(
                f"{GEMINI_URL}/{model}:generateContent",
                params={"key": key},
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "systemInstruction": {"parts": [{"text": _SYSTEM}]},
                    "generationConfig": {
                        "temperature": 0,
                        "responseMimeType": "application/json",
                        "maxOutputTokens": 2000,  # thinking models spend tokens on reasoning first
                        # 3.x thinking models: keep the brief fast/cheap by skipping thoughts
                        "thinkingConfig": {"thinkingBudget": 0},
                    },
                },
                timeout=60,  # free tier can be slow (observed ~25s for a trivial call)
            )
            resp.raise_for_status()
            payload = resp.json()
            parts = payload["candidates"][0]["content"].get("parts", [])
            text = "".join(p.get("text", "") for p in parts)
            out = _extract_json(text)
            summary = str(out.get("summary", "")).strip()
            risk = str(out.get("risk", "")).strip().upper()
            action = str(out.get("recommended_action", "")).strip()
            if not summary or risk not in {"LOW", "MEDIUM", "HIGH"}:
                return {"source": "unavailable", "reason": "AI reply failed validation"}
            return {
                "source": "gemini",
                "summary": summary,
                "risk": risk,
                "recommended_action": action,
                "model": model,
            }
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code if exc.response is not None else "?"
            detail = exc.response.text[:150] if exc.response is not None else ""
            last_reason = f"AI HTTP {status}: {detail}"
            if status not in {503, 429}:
                break  # not transient — don't retry
        except (httpx.HTTPError, KeyError, IndexError, ValueError, json.JSONDecodeError) as exc:
            last_reason = f"AI unavailable: {type(exc).__name__}"
            break
    return {"source": "unavailable", "reason": last_reason}
