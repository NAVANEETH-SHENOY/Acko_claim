"""Reset endpoint: must restore exactly the kit's seed data, nothing more."""
import json
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent.parent / "data"
SEED_CLAIMS = json.load(open(DATA / "seed_claims.json", encoding="utf-8"))["claims"]
POLICIES = json.load(open(DATA / "policies.json", encoding="utf-8"))["policies"]
GARAGES = json.load(open(DATA / "garages.json", encoding="utf-8"))["garages"]


def test_reset_returns_ok(reset):
    client = reset


def test_reset_restores_13_seed_claims(reset):
    client = reset
    claims = client.get("/api/claims").json()
    assert {c["claim_id"] for c in claims} == {c["claim_id"] for c in SEED_CLAIMS}


def test_reset_restores_statuses_exactly(reset):
    client = reset
    claims = {c["claim_id"]: c for c in client.get("/api/claims").json()}
    for seed in SEED_CLAIMS:
        assert claims[seed["claim_id"]]["status"] == seed["status"], seed["claim_id"]


def test_reset_is_idempotent(reset):
    client = reset
    first = client.get("/api/claims").json()
    client.post("/api/admin/reset")
    second = client.get("/api/claims").json()
    assert {c["claim_id"] for c in first} == {c["claim_id"] for c in second}


def test_reset_clears_filed_claims(reset):
    client = reset
    body = {
        "claim_id": "TST-1", "policy_no": "MP-1001", "claim_type": "glass",
        "incident_date": "2026-12-01", "reported_at": "2026-12-01T10:00:00",
        "garage_id": "G-01", "documents_submitted": ["RC"],
        "estimate": [{"item": "Windshield", "part_type": "glass", "amount_inr": 5000}],
    }
    assert client.post("/api/claims", json=body).status_code == 200
    ids = {c["claim_id"] for c in client.get("/api/claims").json()}
    assert "TST-1" in ids
    client.post("/api/admin/reset")
    ids_after = {c["claim_id"] for c in client.get("/api/claims").json()}
    assert "TST-1" not in ids_after
