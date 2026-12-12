# ClaimDesk

Car-insurance claims, decided in seconds — a deterministic rules engine that triages, prices and explains every claim, with AI assistants (parse the garage's damage description, brief the ops reviewer) that *never* decide anything themselves.

## Run it (3 commands or fewer)

```
cd backend && pip install -r requirements.txt
python -m uvicorn app.main:app --port 8000        # backend (seeds SQLite on first start)
.\scripts\run_all.ps1                              # or: starts backend + all 3 frontends in separate windows
```

Then open: customer **http://localhost:3000** · ops **http://localhost:3001** · garage **http://localhost:3002**
Optional: put a Gemini API key in `backend/.env` (`GEMINI_API_KEY=AIza...`) to light up the Level 3 AI features.

## Architecture

```
┌──────────────────┐   ┌──────────────────┐   ┌──────────────────┐
│  Customer app    │   │    Ops app       │   │   Garage Desk    │
│  file + track    │   │  queue + decide  │   │ price the repair │
│  localhost:3000  │   │  localhost:3001  │   │  localhost:3002  │
└────────┬─────────┘   └────────┬─────────┘   └────────┬─────────┘
         │  /api proxy (vite)   │                      │
         └──────────────┬───────┴──────────────────────┘
                        ▼
        ┌───────────────────────────────────┐
        │  FastAPI backend  localhost:8000  │
        │  ┌─────────────────────────────┐  │
        │  │ engine/  (pure python)      │  │
        │  │  payout.py    money only    │  │
        │  │  triage.py    R1–R8 status  │  │
        │  │  decision.py  orchestrator  │  │
        │  └─────────────────────────────┘  │
        │  services/  sla_service (S1–S3)   │
        │             price_index, ai      │
        │  SQLite  (7 tables + uploads/)   │
        └───────────────────────────────────┘
```

| Part | Port |
|---|---|
| Customer app (file a claim, upload documents, track it) | 3000 |
| Ops app (queue, claim detail, status actions, AI brief) | 3001 |
| Garage Desk (assigned claims, estimate submission) | 3002 |
| Backend API | 8000 |

## API documentation

Base URL: `http://localhost:8000` (interactive docs at `/docs`)

### POST /api/claims
- **What it does:** files a claim and runs the full rules engine — returns the decision (status, flags, payout, missing documents, notifications) computed from the estimate lines. The customer app files with an empty estimate; the garage adds it later via the estimate endpoint.
- **Request body:** `{claim_id, policy_no, claim_type, incident_date, reported_at, garage_id, description, declarations{driver_had_valid_licence, alcohol_involved, commercial_use, cause}, documents_submitted[], estimate[{item, part_type, amount_inr}]}`
- **Response:** `{claim_id, status, flags[], estimated_payable_inr, missing_documents[], notifications[]}`
- **Example:** PC-1 from the practice kit → `{status: "FAST_TRACK_APPROVED", estimated_payable_inr: 6750, notifications: ["ACK", "APPROVED"]}`

### POST /api/claims/{id}/estimate
- **What it does:** the selected garage submits the repair estimate; the backend re-runs the engine and re-triages the claim instantly (audit actor `GARAGE`). Also auto-satisfies the REPAIR_ESTIMATE document requirement.
- **Request body:** `{lines: [{item, part_type, amount_inr}], assisted_by_ai: bool}`
- **Response:** full claim detail with the new status, payout and engine trace

### POST /api/claims/{id}/documents
- **What it does:** customer uploads a document file (multipart: `doc_type` + `file`). On an AUTO_CLOSED claim it stays closed and sends a REOPEN_REQUEST to the ops lead (no auto-reopen).
- **Request body:** multipart form (`doc_type`, `file`)
- **Response:** claim detail with the document recorded

### POST /api/claims/{id}/status · POST /api/claims/{id}/notes
- **What it does:** ops actions — status change (two-step confirm for rejections; never auto-notifies the customer of a rejection) and audit-trail notes. Every action is recorded with actor `OPS`.

### POST /api/admin/run-sla
- **What it does:** runs the SLA job as of a caller-provided `now` (S1 reminders ≥72h, S2 auto-close after 3 reminders + 15 days, S3 breach >48h in review — repeating, no ladder). A background scheduler does the same job with wall-clock time when `SLA_SCHEDULER_ENABLED=True`.
- **Request body:** `{"now": "2026-12-12T18:00:00"}`
- **Response:** `{"actions": [{"claim_id": "CL-0111", "action": "REMINDER_SENT"}, {"claim_id": "CL-0113", "action": "AUTO_CLOSED"}, {"claim_id": "CL-0115", "action": "SLA_BREACH"}]}`
- **Example:** at seed state, `now = 2026-12-12T18:00:00` yields exactly the 3 actions above.

### POST /api/claims/{id}/ai-summary · POST /api/estimate-assist/parse
- **What it does (Level 3, PO-approved):** (1) an AI copilot reads the case file and writes an advisory brief with a LOW/MEDIUM/HIGH risk read for the ops reviewer — it never changes state; (2) the garage's free-text damage description is parsed into structured estimate lines — items and part types only, prices come from a price index derived from historical seed claims and are always edited/owned by the garage. Both fail soft to non-AI fallbacks.

### GET /api/garages/{id}/claims · GET /api/policies/lookup · GET /api/documents/requirements · POST /api/admin/reset
- Garage queue, policy lookup, document checklist per claim type, and a transactional seed reset.

## Level 3 option chosen: 3B (ops reviewer copilot) + AI estimate parsing

- **3B — AI case summary (done):** the agent reads status, flags, engine trace, estimate vs depreciation, prior claims and notifications; returns a 2–4 sentence brief + risk level + suggested action in the ops UI, visibly labelled ADVISORY. Full "what did the AI see?" payload transparency. Human decides everything.
- **Garage parse assist (done):** free text → structured line items via LLM; prices from a deterministic price index over the kit's historical claims; garage owns every amount; template fallback when the AI is unavailable.
- **Not done:** photo/vision damage assessment (text-only models available), and the LLM never sets prices or changes claim state by design.

## What's done, what isn't

- [x] Level 1 — customer wizard (policy → incident → garage → document uploads → review), track-claim timeline; ops queue with filters/sort, claim detail, status actions, notes, two-step rejection, audit trail, notifications
- [x] Level 2 — `python 2-student-kit/check_practice.py http://localhost:8000` → **7/7**; SLA job → exactly 3 actions at `2026-12-12T18:00`; 88 backend tests passing
- [x] Level 3 — AI case summary (ops) + AI estimate-line parsing (garage), PO go-ahead received; graceful fallbacks, key in `.env` only
- [ ] Not done — vehicle-photo damage assessment (needs vision models); real authentication (buildathon scope is single-user surfaces)
