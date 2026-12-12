"""Seed the database from the canonical kit JSON files (data/ at repo root).

reset_database() is transactional and complete: claims + all child tables are
wiped before reseeding, because check_practice.py calls reset before EVERY
claim and stale notifications/history would leak into contract responses.
"""
import json
from datetime import datetime

from app import config
from app.db import SessionLocal
from app.models import Base, Claim, ClaimDocument, ClaimEstimateLine, Garage, Policy

import sqlalchemy as sa


def _load(name):
    with open(config.DATA_DIR / name, encoding="utf-8") as f:
        return json.load(f)


def seed_policies(db):
    data = _load("policies.json")
    for p in data["policies"]:
        v = p["vehicle"]
        db.add(Policy(
            policy_no=p["policy_no"],
            holder_first_name=p["holder_first_name"],
            city=p["city"],
            vehicle_make_model=v["make_model"],
            vehicle_reg_no=v["reg_no"],
            first_registration_date=datetime.strptime(v["first_registration_date"], "%Y-%m-%d").date(),
            idv_inr=p["idv_inr"],
            start_date=datetime.strptime(p["start_date"], "%Y-%m-%d").date(),
            end_date=datetime.strptime(p["end_date"], "%Y-%m-%d").date(),
            zero_dep_addon=p["zero_dep_addon"],
            ncb_percent=p["ncb_percent"],
            base_od_premium_inr=p["base_od_premium_inr"],
        ))


def seed_garages(db):
    data = _load("garages.json")
    for g in data["garages"]:
        db.add(Garage(
            garage_id=g["garage_id"], name=g["name"], city=g["city"], network=g["network"],
        ))


def seed_claims(db):
    data = _load("seed_claims.json")
    for c in data["claims"]:
        status_updated_at = datetime.strptime(c["status_updated_at"], "%Y-%m-%dT%H:%M:%S")
        db.add(Claim(
            claim_id=c["claim_id"],
            policy_no=c["policy_no"],
            garage_id=c["garage_id"],
            claim_type=c["claim_type"],
            incident_date=datetime.strptime(c["incident_date"], "%Y-%m-%d").date(),
            reported_at=datetime.strptime(c["reported_at"], "%Y-%m-%dT%H:%M:%S"),
            description=c.get("description", ""),
            declarations_json=json.dumps(c.get("declarations", {})),
            status=c["status"],
            status_updated_at=status_updated_at,
            reminders_sent=c.get("reminders_sent", 0),
            last_reminder_at=datetime.strptime(c["last_reminder_at"], "%Y-%m-%dT%H:%M:%S") if c.get("last_reminder_at") else None,
            flags_json="[]",
            estimated_payable_inr=None,
            approved_amount_inr=c.get("approved_amount_inr"),
            engine_trace_json="[]",
            created_at=status_updated_at,
        ))
        for doc in c.get("documents_submitted", []):
            db.add(ClaimDocument(
                claim_id=c["claim_id"], doc_type=doc,
                uploaded_at=status_updated_at,
            ))
        for line in c.get("estimate", []):
            db.add(ClaimEstimateLine(
                claim_id=c["claim_id"], item=line["item"],
                part_type=line["part_type"], amount_inr=line["amount_inr"],
                depreciated_inr=None,
            ))


def reset_database():
    """Drop everything and reseed to exactly the kit's seed data."""
    from app.db import engine
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = SessionLocal()
    try:
        seed_policies(db)
        seed_garages(db)
        seed_claims(db)
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def create_all():
    """Create tables without reseeding (first boot convenience)."""
    from app.db import engine
    Base.metadata.create_all(engine)
