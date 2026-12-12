"""Contract endpoints (Part C) + app-facing claims/reference endpoints.

Milestone 1–2 scope:
- /api/admin/reset: fully working (seed loader).
- /api/claims: accepts and persists a claim, returns the exact contract shape.
  Triage status/flags/payout are Milestone 5–6 — placeholder for now.
- /api/admin/run-sla: stub returning {"actions": []} — Milestone 7.
"""
import json
from datetime import datetime
from types import SimpleNamespace

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app import config
from app.db import get_db
from app.engine import decide
from app.engine.triage import ncb_at_stake_inr
from app.models import Claim, ClaimDocument, ClaimEstimateLine, ClaimStatusHistory, Garage, Notification, Policy
from app.schemas import (
    ClaimDetailOut, ClaimFileIn, ClaimFileOut, ClaimSummaryOut, EstimateIn, GarageOut, NoteIn,
    ParseIn, PolicyLookupOut, SlaOut, StatusUpdateIn, as_json_dict,
)
from app.services.estimate_assist import parse_damage_description
from app.services.case_summary import build_case_file, summarize

router = APIRouter()
reference_router = APIRouter()


def _now_str() -> datetime:
    return datetime.now()


# --- Contract: POST /api/admin/reset ----------------------------------------------------
@router.post("/api/admin/reset")
def admin_reset(db: Session = Depends(get_db)):
    from app.seed import reset_database
    reset_database()
    return {"ok": True}


# --- Contract: POST /api/claims ---------------------------------------------------------
@router.post("/api/claims", response_model=ClaimFileOut)
def file_claim(body: ClaimFileIn, db: Session = Depends(get_db)):
    policy = db.get(Policy, body.policy_no)
    if policy is None:
        raise HTTPException(status_code=422, detail=f"Unknown policy_no {body.policy_no}")
    garage = db.get(Garage, body.garage_id)
    if garage is None:
        raise HTTPException(status_code=422, detail=f"Unknown garage_id {body.garage_id}")
    if db.get(Claim, body.claim_id) is not None:
        raise HTTPException(status_code=409, detail=f"Claim {body.claim_id} already exists")

    # PRIOR claims on this policy only (never the claim being decided)
    history = db.scalars(
        select(Claim).where(Claim.policy_no == body.policy_no)
    ).all()
    history_data = [
        SimpleNamespace(claim_id=h.claim_id, status=h.status, incident_date=h.incident_date)
        for h in history
    ]

    claim_data = SimpleNamespace(
        claim_id=body.claim_id, policy_no=body.policy_no, claim_type=body.claim_type,
        incident_date=body.incident_date, reported_at=body.reported_at,
        declarations=body.declarations, documents_submitted=body.documents_submitted,
        estimate=[SimpleNamespace(item=l.item, part_type=l.part_type, amount_inr=l.amount_inr)
                  for l in body.estimate],
    )

    # The pure engine decides everything (Level 2 core)
    decision = decide(
        claim_data, policy, garage, history_data,
        enforce_pending_gate=config.ENFORCE_PENDING_CLAIM_GATE,
    )

    now = _now_str()
    claim = Claim(
        claim_id=body.claim_id,
        policy_no=body.policy_no,
        garage_id=body.garage_id,
        claim_type=body.claim_type,
        incident_date=body.incident_date,
        reported_at=body.reported_at,
        description=body.description,
        declarations_json=json.dumps(body.declarations),
        status=decision.status,
        status_updated_at=now,
        flags_json=json.dumps(decision.flags),
        estimated_payable_inr=decision.estimated_payable_inr,
        # Decision 9: fast-track approval amount equals the estimate
        approved_amount_inr=(
            decision.estimated_payable_inr if decision.status == config.STATUS_FAST_TRACK else None
        ),
        engine_trace_json=json.dumps(decision.trace),
        created_at=now,
    )
    db.add(claim)
    for doc in dict.fromkeys(body.documents_submitted):  # dedupe, keep order
        db.add(ClaimDocument(claim_id=body.claim_id, doc_type=doc, uploaded_at=now))
    for line, result in zip(body.estimate, decision.line_results):
        db.add(ClaimEstimateLine(
            claim_id=body.claim_id, item=line.item,
            part_type=line.part_type, amount_inr=line.amount_inr,
            depreciated_inr=result.depreciated_inr,
        ))
    # B4: outbox rows for every notification the engine emitted
    for template in decision.notifications:
        payload = None
        if template == "DOCS_MISSING":
            payload = json.dumps({"missing_documents": decision.missing_documents})
        elif template == "APPROVED":
            payload = json.dumps({"amount_inr": decision.estimated_payable_inr})
        elif template == "NCB_ADVISORY":
            payload = json.dumps({
                "payout_inr": decision.estimated_payable_inr,
                "ncb_at_stake_inr": ncb_at_stake_inr(policy),
            })
        db.add(Notification(
            claim_id=body.claim_id, recipient="customer", template=template,
            payload_json=payload, created_at=now,
        ))
    db.add(ClaimStatusHistory(
        claim_id=body.claim_id, from_status=None, to_status=decision.status,
        actor="ENGINE", note="; ".join(decision.trace) if decision.trace else "Auto-triaged",
        created_at=now,
    ))
    db.commit()

    return ClaimFileOut(
        claim_id=claim.claim_id,
        status=claim.status,
        flags=decision.flags,
        estimated_payable_inr=decision.estimated_payable_inr,
        missing_documents=decision.missing_documents,
        notifications=decision.notifications,
    )


# --- Contract: POST /api/admin/run-sla --------------------------------------------------
@router.post("/api/admin/run-sla", response_model=SlaOut)
def run_sla_endpoint(body: dict, db: Session = Depends(get_db)):
    """SLA job on demand with a caller-provided `now` (Part B5 / Part C).

    All timestamps are IST with no timezone suffix, e.g. 2026-12-12T18:00:00.
    """
    raw_now = body.get("now") if isinstance(body, dict) else None
    if not raw_now:
        raise HTTPException(status_code=422, detail="Body must include {\"now\": \"YYYY-MM-DDTHH:MM:SS\"}")
    try:
        now = datetime.strptime(raw_now, "%Y-%m-%dT%H:%M:%S")
    except ValueError:
        raise HTTPException(status_code=422, detail=f"Bad now value {raw_now!r} — expected YYYY-MM-DDTHH:MM:SS")

    from app.services.sla_service import run_sla
    actions = run_sla(db, now)
    return SlaOut(actions=[{"claim_id": a.claim_id, "action": a.action} for a in actions])


# --- App-facing: ops actions (every change recorded in the audit trail) ----
@router.post("/api/claims/{claim_id}/status", response_model=ClaimDetailOut)
def update_status(claim_id: str, body: StatusUpdateIn, db: Session = Depends(get_db)):
    claim = db.get(Claim, claim_id)
    if claim is None:
        raise HTTPException(status_code=404, detail="Claim not found")
    if body.to_status not in config.OPS_STATUSES:
        raise HTTPException(status_code=422, detail=f"Unknown status {body.to_status}")
    if body.to_status == claim.status:
        raise HTTPException(status_code=422, detail=f"Claim is already {claim.status}")

    now = _now_str()
    previous = claim.status
    claim.status = body.to_status
    claim.status_updated_at = now
    db.add(ClaimStatusHistory(
        claim_id=claim_id, from_status=previous, to_status=body.to_status,
        actor="OPS", note=body.note, created_at=now,
    ))
    db.commit()
    return get_claim(claim_id, db)


@router.post("/api/claims/{claim_id}/notes", response_model=ClaimDetailOut)
def add_note(claim_id: str, body: NoteIn, db: Session = Depends(get_db)):
    claim = db.get(Claim, claim_id)
    if claim is None:
        raise HTTPException(status_code=404, detail="Claim not found")
    db.add(ClaimStatusHistory(
        claim_id=claim_id, from_status=claim.status, to_status=claim.status,
        actor="OPS", note=body.note, created_at=_now_str(),
    ))
    db.commit()
    return get_claim(claim_id, db)


# --- Garage estimate submission (workflow: garage -> ops, decision 22) ------
def _retriage(claim: Claim, db: Session, actor: str, note: str):
    """Re-run the full engine for a claim with its stored lines + docs."""
    lines = db.scalars(select(ClaimEstimateLine).where(
        ClaimEstimateLine.claim_id == claim.claim_id)).all()
    docs = db.scalars(select(ClaimDocument.doc_type).where(
        ClaimDocument.claim_id == claim.claim_id)).all()
    history = db.scalars(select(Claim).where(
        Claim.policy_no == claim.policy_no, Claim.claim_id != claim.claim_id)).all()

    claim_data = SimpleNamespace(
        claim_id=claim.claim_id, policy_no=claim.policy_no, claim_type=claim.claim_type,
        incident_date=claim.incident_date, reported_at=claim.reported_at,
        declarations=as_json_dict(claim.declarations_json, {}),
        documents_submitted=docs,
        estimate=[SimpleNamespace(item=l.item, part_type=l.part_type, amount_inr=l.amount_inr)
                  for l in lines],
    )
    decision = decide(claim_data, claim.policy, claim.garage,
                      [SimpleNamespace(claim_id=h.claim_id, status=h.status,
                                       incident_date=h.incident_date) for h in history],
                      enforce_pending_gate=config.ENFORCE_PENDING_CLAIM_GATE)

    now = _now_str()
    previous = claim.status
    claim.status = decision.status
    claim.status_updated_at = now
    claim.flags_json = json.dumps(decision.flags)
    claim.estimated_payable_inr = decision.estimated_payable_inr
    claim.approved_amount_inr = (
        decision.estimated_payable_inr if decision.status == config.STATUS_FAST_TRACK else None
    )
    claim.engine_trace_json = json.dumps(decision.trace)
    for line, result in zip(lines, decision.line_results):
        line.depreciated_inr = result.depreciated_inr
    # B4 notifications for the new decision — ACK never re-sent
    for template in decision.notifications:
        if template == "ACK":
            continue
        payload = None
        if template == "DOCS_MISSING":
            payload = json.dumps({"missing_documents": decision.missing_documents})
        elif template == "APPROVED":
            payload = json.dumps({"amount_inr": decision.estimated_payable_inr})
        elif template == "NCB_ADVISORY":
            payload = json.dumps({
                "payout_inr": decision.estimated_payable_inr,
                "ncb_at_stake_inr": ncb_at_stake_inr(claim.policy),
            })
        db.add(Notification(claim_id=claim.claim_id, recipient="customer",
                            template=template, payload_json=payload, created_at=now))
    db.add(ClaimStatusHistory(
        claim_id=claim.claim_id, from_status=previous, to_status=decision.status,
        actor=actor, note=note, created_at=now,
    ))
    db.commit()
    return decision


@router.post("/api/claims/{claim_id}/estimate", response_model=ClaimDetailOut)
def submit_estimate(claim_id: str, body: EstimateIn, db: Session = Depends(get_db)):
    """The selected garage submits the repair estimate (decision 22).

    Re-runs the full engine: the claim is priced and re-triaged the moment the
    estimate arrives. Recorded in the audit trail as actor GARAGE.
    """
    claim = db.get(Claim, claim_id)
    if claim is None:
        raise HTTPException(status_code=404, detail="Claim not found")
    if claim.claim_type == "theft":
        raise HTTPException(status_code=422, detail="Theft claims do not take repair estimates")
    if not body.lines:
        raise HTTPException(status_code=422, detail="Estimate needs at least one line")

    # Replace stored lines with the garage's numbers
    db.query(ClaimEstimateLine).filter(
        ClaimEstimateLine.claim_id == claim_id).delete()
    for line in body.lines:
        db.add(ClaimEstimateLine(
            claim_id=claim_id, item=line.item.strip(), part_type=line.part_type,
            amount_inr=line.amount_inr,
        ))
    # The garage's submission IS the REPAIR_ESTIMATE document (B1) — the
    # customer can never supply it under this workflow (decision 22).
    existing_doc = db.scalar(select(ClaimDocument).where(
        ClaimDocument.claim_id == claim_id, ClaimDocument.doc_type == "REPAIR_ESTIMATE"))
    if existing_doc is None:
        db.add(ClaimDocument(claim_id=claim_id, doc_type="REPAIR_ESTIMATE",
                             file_path=None, uploaded_at=_now_str()))
    db.commit()

    note = "Repair estimate submitted by garage"
    if body.assisted_by_ai:
        note += " (lines drafted with AI assist, verified and priced by the garage)"
    _retriage(claim, db, actor="GARAGE", note=note)
    return get_claim(claim_id, db)


@router.get("/api/garages/{garage_id}/claims", response_model=list[ClaimSummaryOut])
def garage_claims(garage_id: str, db: Session = Depends(get_db)):
    if db.get(Garage, garage_id) is None:
        raise HTTPException(status_code=404, detail="Garage not found")
    claims = db.scalars(select(Claim).where(Claim.garage_id == garage_id)
                        .order_by(Claim.created_at.desc())).all()
    return [
        ClaimSummaryOut(
            claim_id=c.claim_id, policy_no=c.policy_no, claim_type=c.claim_type,
            incident_date=c.incident_date, status=c.status,
            flags=as_json_dict(c.flags_json, []), estimated_payable_inr=c.estimated_payable_inr,
            status_updated_at=c.status_updated_at, reminders_sent=c.reminders_sent,
        )
        for c in claims
    ]


@router.post("/api/claims/{claim_id}/ai-summary")
def ai_case_summary(claim_id: str, db: Session = Depends(get_db)):
    """Level 3 (PO-approved): AI brief for the ops reviewer.

    The agent reads the case file and writes an advisory summary — it never
    changes any state. Nothing is persisted; every status change remains a
    human action recorded in the audit trail.
    """
    claim = db.get(Claim, claim_id)
    if claim is None:
        raise HTTPException(status_code=404, detail="Claim not found")
    lines = db.scalars(select(ClaimEstimateLine).where(
        ClaimEstimateLine.claim_id == claim_id)).all()
    docs = [d for d in db.scalars(select(ClaimDocument.doc_type).where(
        ClaimDocument.claim_id == claim_id)).all()]
    history = db.scalars(select(Claim).where(
        Claim.policy_no == claim.policy_no, Claim.claim_id != claim.claim_id)).all()
    notifications = db.scalars(select(Notification).where(
        Notification.claim_id == claim_id)).all()

    case_file = build_case_file(claim, lines, docs, history, notifications)
    result = summarize(case_file)
    result["case_file"] = case_file  # full transparency: show ops what the AI saw
    return result


@router.post("/api/estimate-assist/parse")
def parse_estimate_text(body: ParseIn):
    """Level 3 (PO-approved): LLM parses the garage's free-text damage
    description into line items. No prices from the AI — suggestions come from
    the historical price index. Falls back to templates on any failure."""
    return parse_damage_description(body.text, body.claim_type)


# --- Document file uploads (decision 22) ------------------------------------
@router.post("/api/claims/{claim_id}/documents", response_model=ClaimDetailOut)
async def upload_document(
    claim_id: str,
    doc_type: str = Form(...),
    file: UploadFile | None = File(None),
    db: Session = Depends(get_db),
):
    """Customer uploads a document (file optional in dev; metadata always).
    On an AUTO_CLOSED claim this creates a REOPEN_REQUEST for the ops lead and
    the claim stays AUTO_CLOSED (decision 10)."""
    claim = db.get(Claim, claim_id)
    if claim is None:
        raise HTTPException(status_code=404, detail="Claim not found")

    now = _now_str()
    file_path = None
    if file is not None and file.filename:
        folder = config.UPLOADS_DIR / claim_id
        folder.mkdir(parents=True, exist_ok=True)
        safe_name = f"{doc_type}_{file.filename}".replace("..", "_")
        dest = folder / safe_name
        dest.write_bytes(await file.read())
        file_path = str(dest.relative_to(config.UPLOADS_DIR))

    existing = db.scalar(select(ClaimDocument).where(
        ClaimDocument.claim_id == claim_id, ClaimDocument.doc_type == doc_type))
    if existing:
        existing.file_path = file_path or existing.file_path
        existing.uploaded_at = now
    else:
        db.add(ClaimDocument(claim_id=claim_id, doc_type=doc_type,
                             file_path=file_path, uploaded_at=now))

    if claim.status == config.STATUS_AUTO_CLOSED:
        db.add(Notification(
            claim_id=claim_id, recipient="ops_lead", template="REOPEN_REQUEST",
            payload_json=json.dumps({"doc_type": doc_type}), created_at=now,
        ))
        db.add(ClaimStatusHistory(
            claim_id=claim_id, from_status=claim.status, to_status=claim.status,
            actor="SYSTEM", note=f"Document {doc_type} uploaded on an auto-closed claim — "
            "reopen request sent to ops lead", created_at=now,
        ))
    db.commit()
    return get_claim(claim_id, db)


@router.get("/api/claims/{claim_id}/documents/{doc_type}/file")
def download_document(claim_id: str, doc_type: str, db: Session = Depends(get_db)):
    doc = db.scalar(select(ClaimDocument).where(
        ClaimDocument.claim_id == claim_id, ClaimDocument.doc_type == doc_type))
    if doc is None or not doc.file_path:
        raise HTTPException(status_code=404, detail="File not found")
    path = config.UPLOADS_DIR / doc.file_path
    if not path.exists():
        raise HTTPException(status_code=404, detail="File missing on disk")
    return FileResponse(path, filename=path.name)


# --- App-facing: claims list/detail -----------------------------------------------------
@router.get("/api/claims", response_model=list[ClaimSummaryOut])
def list_claims(
    status: str | None = Query(default=None),
    policy_no: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    stmt = select(Claim).order_by(Claim.created_at.desc())
    if status:
        stmt = stmt.where(Claim.status == status)
    if policy_no:
        stmt = stmt.where(Claim.policy_no == policy_no)
    claims = db.scalars(stmt).all()
    return [
        ClaimSummaryOut(
            claim_id=c.claim_id, policy_no=c.policy_no, claim_type=c.claim_type,
            incident_date=c.incident_date, status=c.status,
            flags=as_json_dict(c.flags_json, []), estimated_payable_inr=c.estimated_payable_inr,
            status_updated_at=c.status_updated_at, reminders_sent=c.reminders_sent,
        )
        for c in claims
    ]


@router.get("/api/claims/{claim_id}", response_model=ClaimDetailOut)
def get_claim(claim_id: str, db: Session = Depends(get_db)):
    claim = db.scalar(
        select(Claim).options(
            joinedload(Claim.documents), joinedload(Claim.estimate_lines),
            joinedload(Claim.notifications), joinedload(Claim.status_history),
            joinedload(Claim.garage),
        ).where(Claim.claim_id == claim_id)
    )
    if claim is None:
        raise HTTPException(status_code=404, detail="Claim not found")
    return ClaimDetailOut(
        claim_id=claim.claim_id, policy_no=claim.policy_no, claim_type=claim.claim_type,
        incident_date=claim.incident_date, status=claim.status,
        flags=as_json_dict(claim.flags_json, []), estimated_payable_inr=claim.estimated_payable_inr,
        status_updated_at=claim.status_updated_at, reminders_sent=claim.reminders_sent,
        description=claim.description, declarations=as_json_dict(claim.declarations_json, {}),
        reported_at=claim.reported_at,
        garage_id=claim.garage_id, garage_name=claim.garage.name, garage_network=claim.garage.network,
        documents_submitted=[d.doc_type for d in claim.documents],
        approved_amount_inr=claim.approved_amount_inr,
        engine_trace=as_json_dict(claim.engine_trace_json, []),
        notifications=[
            {"recipient": n.recipient, "template": n.template, "created_at": n.created_at.isoformat()}
            for n in claim.notifications
        ],
        status_history=[
            {"from_status": h.from_status, "to_status": h.to_status, "actor": h.actor,
             "note": h.note, "created_at": h.created_at.isoformat()}
            for h in claim.status_history
        ],
        estimate_lines=[
            {"item": l.item, "part_type": l.part_type, "amount_inr": l.amount_inr,
             "depreciated_inr": l.depreciated_inr}
            for l in claim.estimate_lines
        ],
    )


# --- Reference endpoints (used by the customer app's wizard) ----------------------------
@reference_router.get("/api/documents/requirements")
def document_requirements():
    """B1 required documents per claim type (fire/calamity alias flood per PO #1)."""
    resolved = {}
    for claim_type in ["accident", "theft", "flood", "glass", "fire", "other_natural_calamity"]:
        key = "flood" if claim_type in config.FLOOD_ALIASES else claim_type
        resolved[claim_type] = config.DOC_REQUIREMENTS.get(key, config.DOC_REQUIREMENTS["flood"])
    return resolved


@reference_router.get("/api/garages", response_model=list[GarageOut])
def list_garages(db: Session = Depends(get_db)):
    garages = db.scalars(select(Garage).order_by(Garage.name)).all()
    return [GarageOut(garage_id=g.garage_id, name=g.name, city=g.city, network=g.network) for g in garages]


@reference_router.get("/api/policies/lookup", response_model=PolicyLookupOut)
def lookup_policy(
    policy_no: str = Query(...),
    vehicle_reg_no: str = Query(...),
    on_date: str | None = Query(default=None, description="YYYY-MM-DD to check activity against"),
    db: Session = Depends(get_db),
):
    policy = db.scalar(select(Policy).where(
        Policy.policy_no == policy_no.strip().upper(),
        Policy.vehicle_reg_no == vehicle_reg_no.strip().upper(),
    ))
    if policy is None:
        raise HTTPException(status_code=404, detail="Policy not found — check the policy number and registration")
    active_on = None
    if on_date:
        d = datetime.strptime(on_date, "%Y-%m-%d").date()
        active_on = d if policy.start_date <= d <= policy.end_date else None
    return PolicyLookupOut(
        policy_no=policy.policy_no, holder_first_name=policy.holder_first_name,
        city=policy.city, vehicle_make_model=policy.vehicle_make_model,
        vehicle_reg_no=policy.vehicle_reg_no, idv_inr=policy.idv_inr,
        start_date=policy.start_date, end_date=policy.end_date,
        zero_dep_addon=policy.zero_dep_addon, ncb_percent=policy.ncb_percent,
        base_od_premium_inr=policy.base_od_premium_inr, active_on=active_on,
    )
