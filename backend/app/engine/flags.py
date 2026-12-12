"""B2 — flags, computed on every new claim.

Rule-set flags (POLICY_INACTIVE, EXCLUSION, NCB_ADVISORY) are NOT here — they
are added by the triage rule that fires. Everything in this module is computed
regardless of the triage outcome.
"""
from dataclasses import dataclass

from app import config
from app.engine.history import has_duplicate, zero_dep_exhausted


@dataclass
class FlagContext:
    early_claim: bool = False
    late_intimation: bool = False
    duplicate: bool = False
    total_loss: bool = False
    high_value: bool = False
    zero_dep_exhausted: bool = False


def compute_flag_context(claim, policy, history, payout_inr: int) -> FlagContext:
    gross = sum(line.amount_inr for line in claim.estimate)
    incident_delta_days = (claim.incident_date - policy.start_date).days
    ctx = FlagContext()

    # EARLY_CLAIM: incident less than 15 days after policy start
    ctx.early_claim = 0 <= incident_delta_days < config.EARLY_CLAIM_DAYS

    # LATE_INTIMATION: reported more than 7 days after the incident
    ctx.late_intimation = (claim.reported_at.date() - claim.incident_date).days > config.LATE_INTIMATION_DAYS

    # DUPLICATE_SUSPECTED: same policy, |Δ incident| ≤ 3 days inclusive
    ctx.duplicate = has_duplicate(claim, history)

    # TOTAL_LOSS_CANDIDATE: not theft, gross estimate > 75% of IDV
    ctx.total_loss = (
        claim.claim_type != "theft"
        and gross > config.TOTAL_LOSS_IDV_RATIO * policy.idv_inr
    )

    # HIGH_VALUE: estimated payout more than ₹1,00,000
    ctx.high_value = payout_inr > config.HIGH_VALUE_THRESHOLD_INR

    # ZERO_DEP_EXHAUSTED: zero-dep policy with 2 approved claims this year
    ctx.zero_dep_exhausted = zero_dep_exhausted(policy, history)

    return ctx


def flag_names(ctx: FlagContext) -> list[str]:
    names = []
    if ctx.early_claim:
        names.append("EARLY_CLAIM")
    if ctx.late_intimation:
        names.append("LATE_INTIMATION")
    if ctx.duplicate:
        names.append("DUPLICATE_SUSPECTED")
    if ctx.total_loss:
        names.append("TOTAL_LOSS_CANDIDATE")
    if ctx.high_value:
        names.append("HIGH_VALUE")
    if ctx.zero_dep_exhausted:
        names.append("ZERO_DEP_EXHAUSTED")
    return names
