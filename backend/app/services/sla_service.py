"""SLA job (02-rules Part B5) — one implementation, two entry points.

Called by POST /api/admin/run-sla with the caller-provided `now` (what the
judges' checker uses), and later by the background scheduler with real time
(kept OFF until the endpoint is proven — decision 13).

Rules, exactly as provided (decision 7: no escalation ladder):
  S1  DOCS_PENDING, fewer than 3 reminders, and at least 72 hours since the
      last reminder (or since status_updated_at if none) → REMINDER to the
      customer, reminders_sent += 1.
  S2  DOCS_PENDING, 3 reminders already sent, and at least 15 days since
      status_updated_at → AUTO_CLOSED + AUTO_CLOSED message to the customer.
  S3  MANUAL_REVIEW or SENIOR_REVIEW, and more than 48 hours since
      status_updated_at → SLA_BREACH to the ops lead. Repeats on every
      eligible run while the claim stays overdue (approved decision).

Write semantics (decision 15): reminders and breaches never touch
status_updated_at — only S2 is a genuine status change. Otherwise S2's
15-day and S3's 48h clocks would reset on every run and never fire.
"""
from datetime import datetime
from typing import NamedTuple

from app import config
from app.models import Claim, ClaimStatusHistory, Notification

ACTION_REMINDER = "REMINDER_SENT"
ACTION_AUTO_CLOSED = "AUTO_CLOSED"
ACTION_SLA_BREACH = "SLA_BREACH"

REMINDER_HOURS = config.SLA_REMINDER_AFTER_HOURS        # 72
AUTOCLOSE_DAYS = config.SLA_AUTOCLOSE_AFTER_DAYS        # 15
BREACH_HOURS = config.SLA_BREACH_AFTER_HOURS            # 48


class SlaAction(NamedTuple):
    claim_id: str
    action: str


def _hours_since(dt: datetime, now: datetime) -> float:
    return (now - dt).total_seconds() / 3600


def _process_claim(claim: Claim, now: datetime, db) -> str | None:
    """Apply S1/S2/S3 to one claim; return the action name or None."""
    if claim.status == config.STATUS_DOCS_PENDING:
        # S1: reminder (fewer than 3 sent, 72h since last reminder or update)
        reference = claim.last_reminder_at or claim.status_updated_at
        if claim.reminders_sent < config.SLA_REMINDER_MAX and _hours_since(reference, now) >= REMINDER_HOURS:
            claim.reminders_sent += 1
            claim.last_reminder_at = now
            db.add(Notification(
                claim_id=claim.claim_id, recipient="customer", template="REMINDER",
                payload_json=None, created_at=now,
            ))
            return ACTION_REMINDER
        # S2: auto-close (3 reminders sent, 15 days since the status changed)
        if (
            claim.reminders_sent >= config.SLA_REMINDER_MAX
            and (now - claim.status_updated_at).days >= AUTOCLOSE_DAYS
        ):
            claim.status = config.STATUS_AUTO_CLOSED
            claim.status_updated_at = now  # genuine status change (see docstring)
            db.add(Notification(
                claim_id=claim.claim_id, recipient="customer", template="AUTO_CLOSED",
                payload_json=None, created_at=now,
            ))
            db.add(ClaimStatusHistory(
                claim_id=claim.claim_id, from_status=config.STATUS_DOCS_PENDING,
                to_status=config.STATUS_AUTO_CLOSED, actor="SYSTEM",
                note=f"S2: auto-closed after {config.SLA_REMINDER_MAX} reminders and "
                     f"{AUTOCLOSE_DAYS} days without documents",
                created_at=now,
            ))
            return ACTION_AUTO_CLOSED
        return None

    if claim.status in (config.STATUS_MANUAL_REVIEW, config.STATUS_SENIOR_REVIEW):
        # S3: breach alert (more than 48h in review) — repeats every eligible run
        if _hours_since(claim.status_updated_at, now) > BREACH_HOURS:
            db.add(Notification(
                claim_id=claim.claim_id, recipient="ops_lead", template="SLA_BREACH",
                payload_json=None, created_at=now,
            ))
            return ACTION_SLA_BREACH
        return None

    return None


def run_sla(db, now: datetime) -> list[SlaAction]:
    """Run the SLA job as of `now`. Returns the actions taken, in claim_id order."""
    claims = db.query(Claim).filter(
        Claim.status.in_([
            config.STATUS_DOCS_PENDING,
            config.STATUS_MANUAL_REVIEW,
            config.STATUS_SENIOR_REVIEW,
        ])
    ).all()
    actions = []
    for claim in sorted(claims, key=lambda c: c.claim_id):
        action = _process_claim(claim, now, db)
        if action:
            actions.append(SlaAction(claim_id=claim.claim_id, action=action))
    db.commit()
    return actions
