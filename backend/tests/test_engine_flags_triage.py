"""Flags (B2) + triage rules R1–R8 (B3) via the full decide() path."""
import json
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace

from app.engine.decision import decide

DATA = Path(__file__).resolve().parent.parent.parent / "data"
POLICIES = {p["policy_no"]: p for p in json.load(open(DATA / "policies.json", encoding="utf-8"))["policies"]}
GARAGES = {g["garage_id"]: g for g in json.load(open(DATA / "garages.json", encoding="utf-8"))["garages"]}
SEED = json.load(open(DATA / "seed_claims.json", encoding="utf-8"))["claims"]


def policy_of(no):
    p = POLICIES[no]
    return SimpleNamespace(
        policy_no=p["policy_no"],
        first_registration_date=date.fromisoformat(p["vehicle"]["first_registration_date"]),
        idv_inr=p["idv_inr"], start_date=date.fromisoformat(p["start_date"]),
        end_date=date.fromisoformat(p["end_date"]), zero_dep_addon=p["zero_dep_addon"],
        ncb_percent=p["ncb_percent"], base_od_premium_inr=p["base_od_premium_inr"],
    )


def garage_of(gid):
    return SimpleNamespace(garage_id=gid, network=GARAGES[gid]["network"])


def history_for(policy_no, exclude=None):
    out = []
    for c in SEED:
        if c["policy_no"] == policy_no and c["claim_id"] != exclude:
            out.append(SimpleNamespace(
                claim_id=c["claim_id"], status=c["status"],
                incident_date=date.fromisoformat(c["incident_date"]),
            ))
    return out


def claim_of(**over):
    base = dict(
        claim_id="T-1", policy_no="MP-1006", claim_type="accident",
        incident_date=date(2026, 12, 5), reported_at=datetime(2026, 12, 5, 10, 0),
        declarations={"driver_had_valid_licence": True, "alcohol_involved": False,
                      "commercial_use": False, "cause": "collision"},
        documents_submitted=["RC", "DRIVING_LICENCE", "REPAIR_ESTIMATE", "PHOTOS"],
        # plastic 12000 -> 6000 after 50% -> 5000 after deductible, above
        # MP-1006's NCB stake (4000) so R6 doesn't fire on the default claim
        estimate=[SimpleNamespace(item="Bumper", part_type="plastic", amount_inr=12_000)],
    )
    base.update(over)
    return SimpleNamespace(**base)


class TestRules:
    def test_r1_policy_inactive(self):
        # MP-1005 expired 2026-11-27
        d = decide(claim_of(policy_no="MP-1005", incident_date=date(2026, 12, 1)),
                   policy_of("MP-1005"), garage_of("G-06"), [])
        assert d.status == "REJECT_RECOMMENDED"
        assert "POLICY_INACTIVE" in d.flags
        assert d.estimated_payable_inr == 0
        assert d.notifications == ["ACK"]  # rejections never auto-notify

    def test_r1_boundary_incident_on_end_date_is_active(self):
        d = decide(claim_of(policy_no="MP-1005", incident_date=date(2026, 11, 27)),
                   policy_of("MP-1005"), garage_of("G-06"), [])
        assert d.status != "REJECT_RECOMMENDED" or "POLICY_INACTIVE" not in d.flags

    def test_r2_exclusion_beats_missing_docs(self):
        # CL-0105 style: no licence AND missing documents — R2 wins (first match)
        d = decide(claim_of(documents_submitted=["RC"], declarations={
            "driver_had_valid_licence": False, "alcohol_involved": False,
            "commercial_use": False, "cause": "collision"}),
            policy_of("MP-1006"), garage_of("G-01"), [])
        assert d.status == "REJECT_RECOMMENDED"
        assert "EXCLUSION" in d.flags
        assert d.missing_documents == ["DRIVING_LICENCE", "REPAIR_ESTIMATE", "PHOTOS"]

    def test_r2_mechanical_breakdown(self):
        d = decide(claim_of(declarations={
            "driver_had_valid_licence": True, "alcohol_involved": False,
            "commercial_use": False, "cause": "mechanical_breakdown"}),
            policy_of("MP-1006"), garage_of("G-01"), [])
        assert d.status == "REJECT_RECOMMENDED" and "EXCLUSION" in d.flags

    def test_r3_docs_pending_lists_exactly(self):
        d = decide(claim_of(documents_submitted=["RC", "PHOTOS"]),
                   policy_of("MP-1006"), garage_of("G-01"), [])
        assert d.status == "DOCS_PENDING"
        assert sorted(d.missing_documents) == ["DRIVING_LICENCE", "REPAIR_ESTIMATE"]
        assert d.notifications == ["ACK", "DOCS_MISSING"]

    def test_r4_theft_goes_senior(self):
        d = decide(claim_of(claim_type="theft", documents_submitted=["RC", "DRIVING_LICENCE", "FIR", "BOTH_KEYS"],
                            estimate=[SimpleNamespace(item="V", part_type="total", amount_inr=380_000)]),
                   policy_of("MP-1006"), garage_of("G-01"), [])
        assert d.status == "SENIOR_REVIEW"
        assert d.estimated_payable_inr == 379_000

    def test_r4_high_value(self):
        d = decide(claim_of(estimate=[SimpleNamespace(item="X", part_type="labour", amount_inr=200_000)]),
                   policy_of("MP-1006"), garage_of("G-01"), [])
        assert d.status == "SENIOR_REVIEW" and "HIGH_VALUE" in d.flags

    def test_r4_total_loss_candidate(self):
        # gross 300_000 > 75% of 380_000 (285_000), not theft
        d = decide(claim_of(estimate=[SimpleNamespace(item="X", part_type="labour", amount_inr=300_000)]),
                   policy_of("MP-1006"), garage_of("G-01"), [])
        assert d.status == "SENIOR_REVIEW" and "TOTAL_LOSS_CANDIDATE" in d.flags

    def test_r5_early_claim(self):
        # MP-1007 started 2026-11-30; incident 2026-12-05 = 5 days
        d = decide(claim_of(policy_no="MP-1007", incident_date=date(2026, 12, 5)),
                   policy_of("MP-1007"), garage_of("G-07"), [])
        assert d.status == "MANUAL_REVIEW" and "EARLY_CLAIM" in d.flags

    def test_r5_day_14_is_early_day_15_is_not(self):
        p = policy_of("MP-1007")
        d14 = decide(claim_of(policy_no="MP-1007", incident_date=date(2026, 12, 14)), p, garage_of("G-07"), [])
        assert "EARLY_CLAIM" in d14.flags
        d15 = decide(claim_of(policy_no="MP-1007", incident_date=date(2026, 12, 15)), p, garage_of("G-07"), [])
        assert "EARLY_CLAIM" not in d15.flags

    def test_r5_late_intimation(self):
        d = decide(claim_of(incident_date=date(2026, 12, 1), reported_at=datetime(2026, 12, 10, 9, 0)),
                   policy_of("MP-1006"), garage_of("G-01"), [])
        assert d.status == "MANUAL_REVIEW" and "LATE_INTIMATION" in d.flags

    def test_r5_duplicate_inclusive_window(self):
        # CL-0116 incident 2026-11-10; exactly 3 days later → flagged
        d = decide(claim_of(incident_date=date(2026, 11, 13)),
                   policy_of("MP-1006"), garage_of("G-01"), history_for("MP-1006"))
        assert "DUPLICATE_SUSPECTED" in d.flags
        # 4 days later → not flagged
        d4 = decide(claim_of(incident_date=date(2026, 11, 14)),
                    policy_of("MP-1006"), garage_of("G-01"), history_for("MP-1006"))
        assert "DUPLICATE_SUSPECTED" not in d4.flags

    def test_r6_nrb_advisory_wins_over_r7(self):
        # PC-7 shape: glass 3500+800 labour = 4300-1000 = 3300; MP-1011 NCB stake 3825.
        # Incident/report dates mirror PC-7 so R5 (late/duplicate) doesn't fire first.
        claim = claim_of(policy_no="MP-1011", claim_type="glass",
                         incident_date=date(2026, 10, 25),
                         reported_at=datetime(2026, 10, 25, 9, 30),
                         documents_submitted=["RC", "PHOTOS", "REPAIR_ESTIMATE"],
                         estimate=[SimpleNamespace(item="Windshield", part_type="glass", amount_inr=3_500),
                                   SimpleNamespace(item="Labour", part_type="labour", amount_inr=800)])
        d = decide(claim, policy_of("MP-1011"), garage_of("G-10"), history_for("MP-1011"))
        assert d.status == "CUSTOMER_CONFIRMATION_PENDING"
        assert "NCB_ADVISORY" in d.flags
        assert d.notifications == ["ACK", "NCB_ADVISORY"]

    def test_r7_fast_track(self):
        d = decide(claim_of(), policy_of("MP-1006"), garage_of("G-01"), history_for("MP-1006"))
        assert d.status == "FAST_TRACK_APPROVED"
        assert d.notifications == ["ACK", "APPROVED"]
        assert any("R7" in t for t in d.trace)

    def test_r7_out_of_network_falls_to_r8(self):
        d = decide(claim_of(), policy_of("MP-1006"), garage_of("G-02"), history_for("MP-1006"))
        assert d.status == "MANUAL_REVIEW"

    def test_r8_over_fast_track_limit(self):
        d = decide(claim_of(estimate=[SimpleNamespace(item="X", part_type="labour", amount_inr=30_000)]),
                   policy_of("MP-1006"), garage_of("G-01"), history_for("MP-1006"))
        assert d.status == "MANUAL_REVIEW"

    def test_zero_dep_exhausted_flag_mp1008(self):
        # MP-1008 has 2 SETTLED claims this policy year + zero-dep add-on
        claim = claim_of(policy_no="MP-1008",
                         estimate=[SimpleNamespace(item="Door", part_type="metal", amount_inr=10_000)])
        d = decide(claim, policy_of("MP-1008"), garage_of("G-08"), history_for("MP-1008"))
        assert "ZERO_DEP_EXHAUSTED" in d.flags


class TestPendingGate:
    """Decision 6 toggle: default OFF (practice data proves no gate); when
    flipped ON, an R7 fast-track on a policy with a pending claim is held."""

    def test_gate_off_fast_tracks_despite_pending(self):
        # MP-1006 has CL-0116 SENIOR_REVIEW pending in seed
        d = decide(claim_of(), policy_of("MP-1006"), garage_of("G-01"), history_for("MP-1006"),
                   enforce_pending_gate=False)
        assert d.status == "FAST_TRACK_APPROVED"

    def test_gate_on_holds_fast_track(self):
        d = decide(claim_of(), policy_of("MP-1006"), garage_of("G-01"), history_for("MP-1006"),
                   enforce_pending_gate=True)
        assert d.status == "MANUAL_REVIEW"
        assert any("Pending-claim gate" in t for t in d.trace)

    def test_gate_on_does_not_block_other_rules(self):
        # R3 fires before R7 — gate must not interfere
        d = decide(claim_of(documents_submitted=["RC"]), policy_of("MP-1006"),
                   garage_of("G-01"), history_for("MP-1006"), enforce_pending_gate=True)
        assert d.status == "DOCS_PENDING"
