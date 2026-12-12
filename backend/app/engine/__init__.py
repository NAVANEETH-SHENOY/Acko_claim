"""ClaimDesk rules engine — pure Python, no LLM, no framework, no DB.

Two responsibilities, strictly separated (decision 12):
- payout.py: the Payout Calculator — how much money, nothing else.
- triage.py + flags.py + documents.py + exclusions.py: the Rules Engine —
  what happens to the claim (status, flags, routing).
- decision.py: orchestrates both, returns a Decision.
"""
from app.engine.decision import Decision, decide
from app.engine.payout import calculate_payout
from app.engine.triage import ncb_at_stake_inr

__all__ = ["Decision", "decide", "calculate_payout", "ncb_at_stake_inr"]
