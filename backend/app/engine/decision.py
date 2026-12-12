"""Decision orchestrator — ties the payout calculator and rules engine together.

Pure function: plain data in (claim, policy, garage, history), Decision out.
No FastAPI, no DB, no LLM. The service layer (M6) loads the data and persists
the result.
"""
from dataclasses import dataclass, field

from app import config
from app.engine.documents import missing_documents
from app.engine.flags import compute_flag_context, flag_names
from app.engine.history import has_pending_claim, zero_dep_exhausted
from app.engine.payout import calculate_payout
from app.engine.triage import ncb_at_stake_inr, triage


@dataclass
class Decision:
    status: str
    flags: list[str] = field(default_factory=list)
    estimated_payable_inr: int = 0
    missing_documents: list[str] = field(default_factory=list)
    notifications: list[str] = field(default_factory=list)  # ACK first (B4)
    trace: list[str] = field(default_factory=list)
    line_results: list = field(default_factory=list)  # per-line depreciation for the UI


def decide(claim, policy, garage, history, enforce_pending_gate: bool = False) -> Decision:
    trace: list[str] = []

    # 1. Documents (B1)
    missing = missing_documents(claim.claim_type, claim.documents_submitted)

    # 2. Money (Payout Calculator) — zero-dep eligibility from history
    zd_exhausted = zero_dep_exhausted(policy, history)
    payout_result = calculate_payout(policy, claim, zd_exhausted)
    payout = payout_result.payable_inr
    trace.extend(payout_result.notes)

    # 3. Flags (B2) — computed on every claim
    ctx = compute_flag_context(claim, policy, history, payout)
    flags = flag_names(ctx)

    # 4. Triage (B3) — first match wins
    status, rule_flags, triage_trace = triage(
        claim, policy, garage, missing, payout, ctx,
        enforce_pending_gate=enforce_pending_gate,
        has_pending=has_pending_claim(history),
    )
    flags.extend(rule_flags)
    trace.extend(triage_trace)

    # R1/R2 force payout to 0
    if status == config.STATUS_REJECT_RECOMMENDED:
        payout = 0

    # 5. Notifications (B4) — ACK always first; rejections never auto-sent
    notifications = ["ACK"]
    if status == config.STATUS_DOCS_PENDING:
        notifications.append("DOCS_MISSING")
    elif status == config.STATUS_FAST_TRACK:
        notifications.append("APPROVED")
    elif status == config.STATUS_CUSTOMER_CONFIRMATION:
        notifications.append("NCB_ADVISORY")

    return Decision(
        status=status,
        flags=flags,
        estimated_payable_inr=payout,
        missing_documents=missing,
        notifications=notifications,
        trace=trace,
        line_results=payout_result.lines,
    )
