"""Pure queries over a policy's claim history.

`history` is a list of plain objects with: claim_id, status, incident_date.
It must contain only PRIOR claims (never the claim being decided).
"""
from app import config


def _within_policy_year(policy, incident_date) -> bool:
    return policy.start_date <= incident_date <= policy.end_date


def approved_zero_dep_count(policy, history) -> int:
    """M-5: approved claims (FAST_TRACK/APPROVED/SETTLED) in THIS policy year.

    The current claim is never counted — it is not approved yet (decision 9).
    Counting is by incident date, not filing date.
    """
    return sum(
        1
        for h in history
        if h.status in config.APPROVED_STATUSES and _within_policy_year(policy, h.incident_date)
    )


def zero_dep_exhausted(policy, history) -> bool:
    return policy.zero_dep_addon and approved_zero_dep_count(policy, history) >= config.ZERO_DEP_CLAIM_LIMIT


def has_pending_claim(history) -> bool:
    """Decision 6: a prior claim on the policy is unresolved."""
    return any(h.status in config.PENDING_STATUSES for h in history)


def has_duplicate(claim, history) -> bool:
    """B2: same policy, excluding REJECTED/AUTO_CLOSED, |Δ incident date| ≤ 3
    days inclusive (decisions 3 & 8 — SETTLED claims count)."""
    return any(
        h.status not in ("REJECTED", "AUTO_CLOSED")
        and abs((claim.incident_date - h.incident_date).days) <= config.DUPLICATE_WINDOW_DAYS
        for h in history
    )
