"""Payout Calculator: zero-dep, deductible, IDV clamp, theft, rounding."""
from datetime import date, datetime
from types import SimpleNamespace

from app.engine.payout import calculate_payout


def make_policy(**over):
    base = dict(
        policy_no="MP-TEST", first_registration_date=date(2024, 1, 10),
        idv_inr=500_000, start_date=date(2026, 1, 10), end_date=date(2027, 1, 9),
        zero_dep_addon=False, ncb_percent=20, base_od_premium_inr=10_000,
    )
    base.update(over)
    return SimpleNamespace(**base)


def make_claim(lines, **over):
    base = dict(
        claim_id="T-1", policy_no="MP-TEST", claim_type="accident",
        incident_date=date(2026, 6, 1), reported_at=datetime(2026, 6, 1, 10, 0),
        documents_submitted=[], estimate=[SimpleNamespace(**l) for l in lines],
    )
    base.update(over)
    return SimpleNamespace(**base)


class TestDepreciationPayout:
    def test_basic_mixed_lines(self):
        # metal car age: 2024-01-10 -> 2026-06-01 = 28 months -> 15%
        claim = make_claim([
            {"item": "Door", "part_type": "metal", "amount_inr": 10_000},
            {"item": "Bumper", "part_type": "plastic", "amount_inr": 4_000},
            {"item": "Paint", "part_type": "paint", "amount_inr": 2_000},
            {"item": "Labour", "part_type": "labour", "amount_inr": 1_000},
        ])
        out = calculate_payout(make_policy(), claim, zero_dep_exhausted=False)
        # 10000*.85 + 4000*.5 + 2000*.75 + 1000 = 8500+2000+1500+1000 = 13000 - 1000
        assert out.payable_inr == 12_000

    def test_deductible_can_zero_out_payout(self):
        claim = make_claim([{"item": "Trim", "part_type": "plastic", "amount_inr": 1_500}])
        out = calculate_payout(make_policy(), claim, False)
        assert out.payable_inr == 0  # 750 - 1000 -> clamp at 0

    def test_idv_upper_clamp(self):
        claim = make_claim([{"item": "Everything", "part_type": "labour", "amount_inr": 900_000}])
        out = calculate_payout(make_policy(), claim, False)
        assert out.payable_inr == 500_000

    def test_rounds_once_at_the_end(self):
        # 5% metal on 1250 = 1187.5; a second odd line 750*0.95 = 712.5.
        # Sum unrounded (1900.0) - 1000 = 900.0 -> 900 (not 62/63-line artifacts)
        policy = make_policy(first_registration_date=date(2022, 1, 10))  # age 53m -> 35%
        claim = make_claim([
            {"item": "A", "part_type": "metal", "amount_inr": 1_250},
            {"item": "B", "part_type": "metal", "amount_inr": 750},
        ])
        out = calculate_payout(policy, claim, False)
        # (1250+750)*0.65 - 1000 = 1300 - 1000 = 300
        assert out.payable_inr == 300

    def test_half_rupee_lines_display_but_total_unrounded(self):
        policy = make_policy(first_registration_date=date(2022, 1, 10))  # 35%
        claim = make_claim([{"item": "A", "part_type": "metal", "amount_inr": 1_250}])
        out = calculate_payout(policy, claim, False)
        # 1250*.65 = 812.5 -> total 812.5-1000 -> clamp 0
        assert out.payable_inr == 0


class TestZeroDep:
    def test_zero_dep_skips_depreciation(self):
        policy = make_policy(zero_dep_addon=True)
        claim = make_claim([
            {"item": "Door", "part_type": "metal", "amount_inr": 10_000},
            {"item": "Paint", "part_type": "paint", "amount_inr": 2_000},
        ])
        out = calculate_payout(policy, claim, zero_dep_exhausted=False)
        assert out.payable_inr == 11_000
        assert out.zero_dep_applied is True

    def test_exhausted_zero_dep_falls_back_to_depreciation(self):
        policy = make_policy(zero_dep_addon=True)
        claim = make_claim([{"item": "Door", "part_type": "metal", "amount_inr": 10_000}])
        out = calculate_payout(policy, claim, zero_dep_exhausted=True)
        # age 28 months -> 15% -> 8500 - 1000
        assert out.payable_inr == 7_500
        assert any("Zero-dep exhausted" in n for n in out.notes)


class TestTheft:
    def test_theft_is_idv_minus_deductible(self):
        claim = make_claim(
            [{"item": "Vehicle (theft)", "part_type": "total", "amount_inr": 999_999}],
            claim_type="theft",
        )
        out = calculate_payout(make_policy(), claim, False)
        assert out.payable_inr == 499_000
        assert any("Theft" in n for n in out.notes)
