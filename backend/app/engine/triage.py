"""B3 — triage. The FIRST matching rule wins (R1 → R8).

Each rule returns (status, rule_flag_or_None, trace_line) or None if it
doesn't match. Decision 6's pending-claim gate (configurable) holds R7
fast-tracks at MANUAL_REVIEW when a prior claim on the policy is unresolved.
"""
from app import config
from app.engine.exclusions import find_exclusion


def ncb_at_stake_inr(policy) -> int:
    """M-9: ncb_percent × base_od_premium_inr, rounded to the nearest rupee."""
    return round(policy.ncb_percent * policy.base_od_premium_inr / 100)


def _r1(policy, claim, ctx):
    if not (policy.start_date <= claim.incident_date <= policy.end_date):
        return config.STATUS_REJECT_RECOMMENDED, "POLICY_INACTIVE", (
            f"R1: policy inactive on incident date {claim.incident_date} "
            f"(cover {policy.start_date} → {policy.end_date}) → REJECT_RECOMMENDED"
        )
    return None


def _r2(claim, ctx):
    reason = find_exclusion(claim.declarations)
    if reason:
        return config.STATUS_REJECT_RECOMMENDED, "EXCLUSION", (
            f"R2: exclusion — {reason} → REJECT_RECOMMENDED"
        )
    return None


def _r3(missing, ctx):
    if missing:
        return config.STATUS_DOCS_PENDING, None, (
            f"R3: missing documents ({', '.join(missing)}) → DOCS_PENDING"
        )
    return None


def _r4(claim, ctx):
    if claim.claim_type == "theft":
        return config.STATUS_SENIOR_REVIEW, None, "R4: theft → SENIOR_REVIEW"
    if ctx.total_loss:
        return config.STATUS_SENIOR_REVIEW, None, (
            "R4: total loss candidate (gross estimate > 75% of IDV) → SENIOR_REVIEW"
        )
    if ctx.high_value:
        return config.STATUS_SENIOR_REVIEW, None, (
            f"R4: high value (payout > ₹{config.HIGH_VALUE_THRESHOLD_INR:,}) → SENIOR_REVIEW"
        )
    return None


def _r5(ctx):
    if ctx.early_claim:
        return config.STATUS_MANUAL_REVIEW, None, "R5: early claim → MANUAL_REVIEW"
    if ctx.late_intimation:
        return config.STATUS_MANUAL_REVIEW, None, "R5: late intimation → MANUAL_REVIEW"
    if ctx.duplicate:
        return config.STATUS_MANUAL_REVIEW, None, "R5: duplicate suspected → MANUAL_REVIEW"
    return None


def _r6(policy, payout, ctx):
    stake = ncb_at_stake_inr(policy)
    if stake > 0 and payout < stake:
        return config.STATUS_CUSTOMER_CONFIRMATION, "NCB_ADVISORY", (
            f"R6: payout ₹{payout:,} is less than NCB at stake ₹{stake:,} → "
            "CUSTOMER_CONFIRMATION_PENDING (the customer decides if claiming is worth it)"
        )
    return None


def _r7(payout, garage_network, ctx):
    if payout <= config.FAST_TRACK_MAX_PAYOUT_INR and garage_network:
        return config.STATUS_FAST_TRACK, None, (
            f"R7: payout ₹{payout:,} ≤ ₹{config.FAST_TRACK_MAX_PAYOUT_INR:,}, network garage → FAST_TRACK_APPROVED"
        )
    return None


def _r8(payout, ctx):
    return config.STATUS_MANUAL_REVIEW, None, "R8: no earlier rule matched → MANUAL_REVIEW"


def triage(claim, policy, garage, missing, payout, ctx, enforce_pending_gate: bool, has_pending: bool):
    """Run R1–R8 in order; first match wins. Returns (status, rule_flags, trace)."""
    trace = []
    rules = (
        lambda: _r1(policy, claim, ctx),
        lambda: _r2(claim, ctx),
        lambda: _r3(missing, ctx),
        lambda: _r4(claim, ctx),
        lambda: _r5(ctx),
        lambda: _r6(policy, payout, ctx),
        lambda: _r7(payout, garage.network, ctx),
    )
    for run in rules:
        result = run()
        if result:
            status, flag, line = result
            trace.append(line)
            flags = [flag] if flag else []
            # Decision 6 (configurable): hold fast-tracks while a prior claim
            # on this policy is unresolved.
            if status == config.STATUS_FAST_TRACK and enforce_pending_gate and has_pending:
                trace.append(
                    "Pending-claim gate: a prior claim on this policy is unresolved — "
                    "fast-track held at MANUAL_REVIEW (decision 6)"
                )
                return config.STATUS_MANUAL_REVIEW, flags, trace
            return status, flags, trace
    status, flag, line = _r8(payout, ctx)
    trace.append(line)
    return status, [], trace
