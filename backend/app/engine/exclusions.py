"""M-6 — exclusions. Nothing is payable if any applies."""
from app import config

_BREAKDOWN_CAUSES = {"mechanical_breakdown", "wear_and_tear"}


def find_exclusion(declarations: dict) -> str | None:
    """Return a human-readable reason if an M-6 exclusion applies, else None."""
    if not declarations.get("driver_had_valid_licence", True):
        return "driver had no valid licence"
    if declarations.get("alcohol_involved", False):
        return "alcohol or drugs were involved"
    if declarations.get("commercial_use", False):
        return "private car used commercially"
    if declarations.get("cause") in _BREAKDOWN_CAUSES:
        return f"cause was {declarations['cause'].replace('_', ' ')}"
    return None
