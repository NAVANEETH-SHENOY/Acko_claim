"""Garage estimate submission + document uploads (workflow decision 22/23)."""
from pathlib import Path

from app.services.price_index import suggest_amount, suggest_lines


def test_price_index_suggestions_from_seed_data():
    # 5 bumper-plastic lines in seed: 9000+6000+4000+12000+5000 -> mean 7200
    assert suggest_amount("plastic", "Rear bumper") == 7200
    # windshield glass: 9500 + 11000 -> mean 10250
    assert suggest_amount("glass", "Windshield") == 10250
    assert suggest_amount("nonexistent", "Widget") is None


def test_suggest_lines_templates():
    accident = suggest_lines("accident")
    assert {"Paint", "Labour"}.issubset({l["item"] for l in accident})
    fire = suggest_lines("fire")
    flood = suggest_lines("flood")
    assert {l["item"] for l in fire} == {l["item"] for l in flood}  # PO alias #1
    theft = suggest_lines("theft")
    assert theft[0]["part_type"] == "total"


def test_estimate_assist_fallback_without_key():
    import os
    from app.services import estimate_assist
    old = os.environ.pop("LLM_API_KEY", None)
    try:
        out = estimate_assist.parse_damage_description("front bumper cracked", "accident")
        assert out["source"] == "fallback"
        assert out["lines"], "fallback still returns template lines"
    finally:
        if old:
            os.environ["LLM_API_KEY"] = old


def test_estimate_assist_rejects_empty():
    from app.services import estimate_assist
    out = estimate_assist.parse_damage_description("", "accident")
    assert out["source"] == "fallback"


def test_garage_submits_estimate_and_engine_retriages(reset):
    client = reset
    # Customer files WITHOUT an estimate (new workflow)
    body = {
        "claim_id": "GF-1", "policy_no": "MP-1001", "claim_type": "accident",
        "incident_date": "2026-12-08", "reported_at": "2026-12-08T10:00:00",
        "garage_id": "G-01", "description": "Reversed into a pole.",
        "declarations": {"driver_had_valid_licence": True, "alcohol_involved": False,
                         "commercial_use": False, "cause": "collision"},
        "documents_submitted": ["RC", "DRIVING_LICENCE", "PHOTOS"],
        "estimate": [],
    }
    filed = client.post("/api/claims", json=body).json()
    assert filed["status"] == "DOCS_PENDING"  # REPAIR_ESTIMATE missing (B1 accident)
    assert filed["missing_documents"] == ["REPAIR_ESTIMATE"]

    # Garage submits the estimate -> engine re-triages
    r = client.post("/api/claims/GF-1/estimate", json={
        "lines": [
            {"item": "Rear bumper", "part_type": "plastic", "amount_inr": 7000},
            {"item": "Paint", "part_type": "paint", "amount_inr": 3000},
            {"item": "Labour", "part_type": "labour", "amount_inr": 2000},
        ],
        "assisted_by_ai": True,
    })
    assert r.status_code == 200
    detail = r.json()
    # MP-1001 has zero-dep: 7000+3000+2000-1000 = 11000 <= 25000, network -> R7
    assert detail["status"] == "FAST_TRACK_APPROVED"
    assert detail["estimated_payable_inr"] == 11000
    assert detail["approved_amount_inr"] == 11000  # decision 9
    assert detail["status_history"][-1]["actor"] == "GARAGE"
    assert "AI assist" in detail["status_history"][-1]["note"]
    templates = [n["template"] for n in detail["notifications"]]
    assert "APPROVED" in templates
    assert templates.count("ACK") == 1  # ACK never re-sent on re-triage


def test_garage_estimate_on_theft_rejected(reset):
    client = reset
    r = client.post("/api/claims/CL-0116/estimate", json={
        "lines": [{"item": "X", "part_type": "metal", "amount_inr": 100}]})
    assert r.status_code == 422


def test_garage_queue_lists_only_its_claims(reset):
    client = reset
    claims = client.get("/api/garages/G-01/claims").json()
    assert claims, "G-01 has seed claims"
    assert all(c["claim_id"] for c in claims)
    assert client.get("/api/garages/NOPE/claims").status_code == 404


def test_document_upload_saves_file_and_records_metadata(reset, tmp_path):
    client = reset
    files = {"file": ("rc_scan.pdf", b"%PDF-1.4 fake rc", "application/pdf")}
    r = client.post("/api/claims/CL-0111/documents",
                    data={"doc_type": "DRIVING_LICENCE"}, files=files)
    assert r.status_code == 200
    detail = r.json()
    doc = [d for d in []]  # placeholder; verify via file endpoint instead
    r2 = client.get("/api/claims/CL-0111/documents/DRIVING_LICENCE/file")
    assert r2.status_code == 200
    assert r2.content.startswith(b"%PDF")
    assert "rc_scan.pdf" in r2.headers.get("content-disposition", "")


def test_upload_on_auto_closed_sends_reopen_request_not_status_change(reset):
    client = reset
    # CL-0113 is DOCS_PENDING with 3 reminders -> run SLA to auto-close it
    client.post("/api/admin/run-sla", json={"now": "2026-12-12T18:00:00"})
    assert client.get("/api/claims/CL-0113").json()["status"] == "AUTO_CLOSED"

    files = {"file": ("rc.pdf", b"%PDF-1.4 late rc", "application/pdf")}
    r = client.post("/api/claims/CL-0113/documents",
                    data={"doc_type": "DRIVING_LICENCE"}, files=files)
    assert r.status_code == 200
    detail = r.json()
    assert detail["status"] == "AUTO_CLOSED"  # decision 10: no auto-reopen
    notes = [h["note"] for h in detail["status_history"]]
    assert any("reopen request" in n.lower() for n in notes)


def test_estimate_assist_endpoint_contract(reset):
    client = reset
    r = client.post("/api/estimate-assist/parse",
                    json={"text": "front bumper cracked, needs paint", "claim_type": "accident"})
    assert r.status_code == 200
    out = r.json()
    assert out["source"] in {"ai", "fallback"}
    for line in out["lines"]:
        assert set(line.keys()) == {"item", "part_type", "suggested_amount_inr", "amount_inr"}
        assert line["part_type"] in {"plastic", "rubber", "fibreglass", "glass",
                                     "paint", "labour", "metal", "total"}
