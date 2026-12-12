"""The engine against practice_expected.json — pre-wiring verification (M5).

This runs decide() directly on the practice claims with a fresh seed history,
mirroring check_practice.py's reset → file → compare flow without HTTP.
"""
import json
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace

from app.engine.decision import decide

DATA = Path(__file__).resolve().parent.parent.parent / "data"
PRACTICE = {c["claim_id"]: c for c in json.load(open(DATA / "practice_claims.json", encoding="utf-8"))["claims"]}
EXPECTED = {e["claim_id"]: e for e in json.load(open(DATA / "practice_expected.json", encoding="utf-8"))["expected"]}
POLICIES = {p["policy_no"]: p for p in json.load(open(DATA / "policies.json", encoding="utf-8"))["policies"]}
GARAGES = {g["garage_id"]: g for g in json.load(open(DATA / "garages.json", encoding="utf-8"))["garages"]}
SEED = json.load(open(DATA / "seed_claims.json", encoding="utf-8"))["claims"]


def as_policy(p):
    return SimpleNamespace(
        policy_no=p["policy_no"],
        first_registration_date=date.fromisoformat(p["vehicle"]["first_registration_date"]),
        idv_inr=p["idv_inr"], start_date=date.fromisoformat(p["start_date"]),
        end_date=date.fromisoformat(p["end_date"]), zero_dep_addon=p["zero_dep_addon"],
        ncb_percent=p["ncb_percent"], base_od_premium_inr=p["base_od_premium_inr"],
    )


def as_claim(c):
    return SimpleNamespace(
        claim_id=c["claim_id"], policy_no=c["policy_no"], claim_type=c["claim_type"],
        incident_date=date.fromisoformat(c["incident_date"]),
        reported_at=datetime.fromisoformat(c["reported_at"]),
        declarations=c["declarations"], documents_submitted=c["documents_submitted"],
        estimate=[SimpleNamespace(**l) for l in c["estimate"]],
    )


def run(claim_id):
    c = PRACTICE[claim_id]
    history = [
        SimpleNamespace(claim_id=s["claim_id"], status=s["status"],
                        incident_date=date.fromisoformat(s["incident_date"]))
        for s in SEED if s["policy_no"] == c["policy_no"]
    ]
    return decide(as_claim(c), as_policy(POLICIES[c["policy_no"]]),
                  SimpleNamespace(garage_id=c["garage_id"], network=GARAGES[c["garage_id"]]["network"]),
                  history)


def assert_matches(cid, d):
    exp = EXPECTED[cid]
    assert d.status == exp["status"], f"{cid}: status {d.status} != {exp['status']}\ntrace: {d.trace}"
    assert sorted(d.flags) == sorted(exp["flags"]), f"{cid}: flags {d.flags} != {exp['flags']}"
    assert abs(d.estimated_payable_inr - exp["estimated_payable_inr"]) <= 1, \
        f"{cid}: payout {d.estimated_payable_inr} != {exp['estimated_payable_inr']}\ntrace: {d.trace}"
    assert sorted(d.missing_documents) == sorted(exp["missing_documents"]), \
        f"{cid}: missing {d.missing_documents} != {exp['missing_documents']}"
    assert d.notifications == exp["notifications"], \
        f"{cid}: notifications {d.notifications} != {exp['notifications']}"


def test_pc1():
    assert_matches("PC-1", run("PC-1"))


def test_pc2():
    assert_matches("PC-2", run("PC-2"))


def test_pc3():
    assert_matches("PC-3", run("PC-3"))


def test_pc4():
    assert_matches("PC-4", run("PC-4"))


def test_pc5():
    assert_matches("PC-5", run("PC-5"))


def test_pc6():
    assert_matches("PC-6", run("PC-6"))


def test_pc7():
    assert_matches("PC-7", run("PC-7"))


def test_all_seven():
    for cid in EXPECTED:
        assert_matches(cid, run(cid))
