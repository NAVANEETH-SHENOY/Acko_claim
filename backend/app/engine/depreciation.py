"""M-4 — depreciation on parts, and car age in full months.

Car age is counted in full months from first_registration_date to
incident_date; a month counts only when the day of the month has been reached
(verified against PC-2: 2025-10-01 → 2026-12-03 = 14 months → 10%).
"""
from datetime import date

# (age upper bound in full months, metal depreciation %); beyond the last → 40%
_METAL_BRACKETS = [(6, 0), (12, 5), (24, 10), (36, 15), (48, 25), (60, 35)]
_METAL_MAX = 40

_FLAT_RATES = {
    "plastic": 50,
    "rubber": 50,
    "fibreglass": 30,
    "glass": 0,
    "paint": 25,
    "labour": 0,
}


def full_months(first_registration_date: date, on_date: date) -> int:
    """Complete months between two dates; the day must have been reached."""
    months = (on_date.year - first_registration_date.year) * 12 + (
        on_date.month - first_registration_date.month
    )
    if on_date.day < first_registration_date.day:
        months -= 1
    return max(0, months)


def metal_rate(age_months: int) -> int:
    for cap, pct in _METAL_BRACKETS:
        if age_months <= cap:
            return pct
    return _METAL_MAX


def rate_for(part_type: str, age_months: int) -> int:
    """Depreciation % for a part type. Unknown part types get 0% (never crash)."""
    if part_type == "metal":
        return metal_rate(age_months)
    return _FLAT_RATES.get(part_type, 0)
