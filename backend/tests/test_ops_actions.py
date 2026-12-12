"""Ops actions: status changes and notes, both recorded in the audit trail."""
import json

from pathlib import Path

DATA = Path(__file__).resolve().parent.parent.parent / "data"


def _claim(client, cid):
    return client.get(f"/api/claims/{cid}").json()


def test_ops_can_move_claim_status_and_audit_records_it(reset):
    client = reset
    r = client.post("/api/claims/CL-0115/status", json={"to_status": "APPROVED", "note": "Verified estimates"})
    assert r.status_code == 200
    detail = r.json()
    assert detail["status"] == "APPROVED"
    last = detail["status_history"][-1]
    assert last["actor"] == "OPS"
    assert last["from_status"] == "MANUAL_REVIEW"
    assert last["to_status"] == "APPROVED"
    assert last["note"] == "Verified estimates"


def test_ops_note_only_does_not_change_status(reset):
    client = reset
    before = _claim(client, "CL-0111")
    r = client.post("/api/claims/CL-0111/notes", json={"note": "Called customer about RC copy"})
    assert r.status_code == 200
    after = r.json()
    assert after["status"] == before["status"] == "DOCS_PENDING"
    last = after["status_history"][-1]
    assert last["actor"] == "OPS" and last["note"] == "Called customer about RC copy"
    assert last["from_status"] == last["to_status"] == "DOCS_PENDING"


def test_status_update_rejects_unknown_status(reset):
    client = reset
    r = client.post("/api/claims/CL-0111/status", json={"to_status": "MAYBE_LATER"})
    assert r.status_code == 422


def test_status_update_rejects_same_status(reset):
    client = reset
    r = client.post("/api/claims/CL-0111/status", json={"to_status": "DOCS_PENDING"})
    assert r.status_code == 422


def test_status_update_404_for_missing_claim(reset):
    client = reset
    r = client.post("/api/claims/NOPE/status", json={"to_status": "APPROVED"})
    assert r.status_code == 404


def test_document_requirements_alias_fire_to_flood(client):
    r = client.get("/api/documents/requirements").json()
    assert r["accident"] == ["RC", "DRIVING_LICENCE", "REPAIR_ESTIMATE", "PHOTOS"]
    assert r["theft"] == ["RC", "DRIVING_LICENCE", "FIR", "BOTH_KEYS"]
    assert r["fire"] == r["flood"] == ["RC", "PHOTOS", "REPAIR_ESTIMATE"]
    assert r["other_natural_calamity"] == r["flood"]


def test_filed_claim_engine_triaged_and_ops_can_act(reset):
    """The full Level 1+2 loop at API level: file (engine triages) -> act -> visible."""
    client = reset
    body = {
        "claim_id": "E2E-1", "policy_no": "MP-1006", "claim_type": "glass",
        "incident_date": "2026-12-02", "reported_at": "2026-12-02T09:00:00",
        "garage_id": "G-01", "documents_submitted": ["RC", "PHOTOS", "REPAIR_ESTIMATE"],
        "estimate": [{"item": "Windshield", "part_type": "glass", "amount_inr": 3500}],
    }
    filed = client.post("/api/claims", json=body).json()
    # Engine triages immediately: 3500-1000=2500 < NCB stake 4000 → R6 advisory
    assert filed["status"] == "CUSTOMER_CONFIRMATION_PENDING"
    assert filed["notifications"] == ["ACK", "NCB_ADVISORY"]
    # ops acts on the engine's decision
    assert client.post("/api/claims/E2E-1/status", json={"to_status": "APPROVED"}).status_code == 200
    # customer tracking view sees the same data from the same backend
    detail = client.get("/api/claims/E2E-1").json()
    assert detail["status"] == "APPROVED"
    actors = [h["actor"] for h in detail["status_history"]]
    assert actors == ["ENGINE", "OPS"]
