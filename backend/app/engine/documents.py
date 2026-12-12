"""B1 — documents required by claim type.

PO clarification #1: fire and other natural calamities follow flood's set.
Unknown claim types also fall back to flood's set (never crash on hidden types).
"""
from app import config

_FALLBACK = "flood"


def required_documents(claim_type: str) -> list[str]:
    key = _FALLBACK if claim_type in config.FLOOD_ALIASES else claim_type
    return list(config.DOC_REQUIREMENTS.get(key, config.DOC_REQUIREMENTS[_FALLBACK]))


def missing_documents(claim_type: str, submitted: list[str]) -> list[str]:
    have = set(submitted)
    return [d for d in required_documents(claim_type) if d not in have]
