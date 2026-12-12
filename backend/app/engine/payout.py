"""Payout Calculator — computes money only. No status decisions here.

M-3/M-4/M-5/M-2 + the payout-estimate rule: add up each line after
depreciation, subtract the ₹1,000 deductible, clamp to [₹0, IDV], and round to
the nearest rupee. Theft: payout = IDV − deductible.

Decision 14: the total is computed from UNROUNDED line values and rounded once
at the end; per-line `depreciated_inr` is a display value only.
"""
from dataclasses import dataclass, field

from app import config
from app.engine.depreciation import full_months, rate_for


@dataclass
class LineResult:
    item: str
    part_type: str
    amount_inr: int
    rate_pct: int
    depreciated_inr: int  # display value (rounded per line; NOT used for the total)


@dataclass
class PayoutResult:
    payable_inr: int
    gross_estimate_inr: int
    zero_dep_applied: bool
    car_age_months: int | None
    lines: list[LineResult] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def calculate_payout(policy, claim, zero_dep_exhausted: bool) -> PayoutResult:
    """policy/claim are plain data objects (duck-typed attributes)."""
    gross = sum(line.amount_inr for line in claim.estimate)
    notes: list[str] = []

    # Theft: IDV minus deductible, estimate lines irrelevant (M-2).
    if claim.claim_type == "theft":
        return PayoutResult(
            payable_inr=round(policy.idv_inr - config.DEDUCTIBLE_INR),
            gross_estimate_inr=gross,
            zero_dep_applied=False,
            car_age_months=None,
            lines=[],
            notes=[f"Theft: payout = IDV ₹{policy.idv_inr:,} − deductible ₹{config.DEDUCTIBLE_INR:,}"],
        )

    zero_dep_applies = policy.zero_dep_addon and not zero_dep_exhausted
    if policy.zero_dep_addon and zero_dep_exhausted:
        notes.append(
            f"Zero-dep exhausted: {config.ZERO_DEP_CLAIM_LIMIT} approved claims already this policy year — "
            "normal depreciation applies (M-5)"
        )

    age_months = full_months(policy.first_registration_date, claim.incident_date)
    unrounded_total = 0.0
    line_results: list[LineResult] = []

    for line in claim.estimate:
        if zero_dep_applies:
            rate = 0
        else:
            rate = rate_for(line.part_type, age_months)
            if line.part_type not in ("metal", "plastic", "rubber", "fibreglass", "glass", "paint", "labour"):
                notes.append(
                    f"Unknown part type '{line.part_type}' on '{line.item}' — treated as 0% depreciation"
                )
        depreciated = line.amount_inr * (100 - rate) / 100
        unrounded_total += depreciated
        line_results.append(LineResult(
            item=line.item,
            part_type=line.part_type,
            amount_inr=line.amount_inr,
            rate_pct=rate,
            depreciated_inr=round(depreciated),  # display only
        ))

    payable = unrounded_total - config.DEDUCTIBLE_INR
    payable = max(0, min(policy.idv_inr, payable))  # clamp to [₹0, IDV]
    if zero_dep_applies:
        notes.append("Zero-dep add-on active: no depreciation applied (M-5)")

    return PayoutResult(
        payable_inr=round(payable),  # round once, at the end
        gross_estimate_inr=gross,
        zero_dep_applied=zero_dep_applies,
        car_age_months=age_months,
        lines=line_results,
        notes=notes,
    )
