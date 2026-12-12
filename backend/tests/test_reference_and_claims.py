"""Reference endpoints + contract-shaped claim filing (Milestone 1–2 scope)."""
import json
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent.parent / "data"


def test_lookup_policy_by_number_and_reg(reset):
    client = reset
    r = client.get("/api/policies/lookup", params={"policy_no": "MP-1001", "vehicle_reg_no": "KA-01-AB-1234"})
    assert r.status_code == 200
    body = r.json()
    assert body["holder_first_name"] == "Arjun"
    assert body["vehicle_make_model"] == "Hyundai i20"
    assert body["zero_dep_addon"] is True


def test_lookup_policy_case_insensitive(reset):
    client = reset
    r = client.get("/api/policies/lookup", params={"policy_no": "mp-1001", "vehicle_reg_no": "ka-01-ab-1234"})
    assert r.status_code == 200


def test_lookup_policy_wrong_reg_404(reset):
    client = reset
    r = client.get("/api/policies/lookup", params={"policy_no": "MP-1001", "vehicle_reg_no": "XX-00"})
    assert r.status_code == 404


def test_garages_list_network_flags(reset):
    client = reset
    garages = {g["garage_id"]: g for g in client.get("/api/garages").json()}
    assert len(garages) == 11
    assert garages["G-02"]["network"] is False
    assert garages["G-01"]["network"] is True


def test_file_claim_contract_shape(reset):
    client = reset
    body = {
        "claim_id": "PC-1", "policy_no": "MP-1006", "claim_type": "accident",
        "incident_date": "2026-12-01", "reported_at": "2026-12-01T20:00:00",
        "garage_id": "G-01", "description": "Reversed into a pole.",
        "declarations": {"driver_had_valid_licence": True, "alcohol_involved": False,
                         "commercial_use": False, "cause": "collision"},
        "documents_submitted": ["RC", "DRIVING_LICENCE", "REPAIR_ESTIMATE", "PHOTOS"],
        "estimate": [
            {"item": "Rear bumper", "part_type": "plastic", "amount_inr": 7000},
            {"item": "Paint", "part_type": "paint", "amount_inr": 3000},
            {"item": "Labour", "part_type": "labour", "amount_inr": 2000},
        ],
    }
    r = client.post("/api/claims", json=body)
    assert r.status_code == 200
    out = r.json()
    # Exact contract fields, nothing missing.
    assert set(out.keys()) == {"claim_id", "status", "flags", "estimated_payable_inr",
                               "missing_documents", "notifications"}
    assert out["claim_id"] == "PC-1"
    # Engine-decided (mirrors practice PC-1): 3500+2250+2000-1000 = 6750, R7 fast track
    assert out["status"] == "FAST_TRACK_APPROVED"
    assert out["estimated_payable_inr"] == 6750
    assert out["notifications"] == ["ACK", "APPROVED"]


def test_file_claim_duplicate_id_409(reset):
    client = reset
    body = {
        "claim_id": "CL-0101", "policy_no": "MP-1008", "claim_type": "glass",
        "incident_date": "2026-12-01", "reported_at": "2026-12-01T10:00:00",
        "garage_id": "G-01",
    }
    assert client.post("/api/claims", json=body).status_code == 409


def test_file_claim_unknown_policy_422(reset):
    client = reset
    body = {
        "claim_id": "TST-9", "policy_no": "MP-9999", "claim_type": "glass",
        "incident_date": "2026-12-01", "reported_at": "2026-12-01T10:00:00",
        "garage_id": "G-01",
    }
    assert client.post("/api/claims", json=body).status_code == 422


def test_filed_claim_visible_in_list_and_detail(reset):
    client = reset
    body = {
        "claim_id": "TST-2", "policy_no": "MP-1006", "claim_type": "glass",
        "incident_date": "2026-11-20", "reported_at": "2026-11-20T10:00:00",
        "garage_id": "G-01", "documents_submitted": ["RC", "PHOTOS", "REPAIR_ESTIMATE"],
        "estimate": [{"item": "Windshield", "part_type": "glass", "amount_inr": 3500}],
    }
    client.post("/api/claims", json=body)
    ids = {c["claim_id"] for c in client.get("/api/claims").json()}
    assert "TST-2" in ids
    detail = client.get("/api/claims/TST-2").json()
    assert detail["documents_submitted"] == ["RC", "PHOTOS", "REPAIR_ESTIMATE"]
    assert detail["garage_name"] == "Silk Board Motors"
    assert detail["estimate_lines"][0]["amount_inr"] == 3500
    # glass 0% dep: 3500-1000=2500 ≤ 25000, network → R7, but NCB stake 4000 > 2500 → R6 first
    assert detail["status"] == "CUSTOMER_CONFIRMATION_PENDING"
    assert "NCB_ADVISORY" in detail["flags"]
    assert detail["status_history"][0]["actor"] == "ENGINE"
    assert any("R6" in line for line in detail["engine_trace"])


def test_run_sla_stub_returns_empty_actions(reset):
    """Replaced by tests/test_sla.py (real SLA implementation)."""
    client = reset
    r = client.post("/api/admin/run-sla", json={"now": "2030-01-01T00:00:00"})
    assert r.status_code == 200
