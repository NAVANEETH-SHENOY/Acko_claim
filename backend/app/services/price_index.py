"""Price index — reference repair costs derived from the kit's historical
claims (seed_claims.json). Deterministic, no LLM.

Normalizes item names (Front bumper / Rear bumper -> bumper) and averages
amounts by part type. Used to pre-fill the Garage Desk's estimate form as
EDITABLE suggestions — the garage owns every number it submits.
"""
import json
import re
from statistics import mean

from app import config

# Canonical item buckets: keyword -> normalized name
_NORMALIZERS = [
    (r"windshield|windscreen", "windshield"),
    (r"bumper", "bumper"),
    (r"bonnet|hood", "bonnet"),
    (r"fender|wing", "fender"),
    (r"door", "door"),
    (r"grille|grill", "grille"),
    (r"head?light|lamp", "lamp"),
    (r"tail.?lamp|tail.?light", "lamp"),
    (r"mirror", "mirror"),
    (r"paint", "paint"),
    (r"labou?r", "labour"),
    (r"carpet|upholster", "upholstery"),
    (r"wiring|wire|electrical", "wiring"),
    (r"engine", "engine"),
    (r"vehicle|total loss", "vehicle"),
]

_cache: dict | None = None


def _normalize_item(item: str) -> str:
    low = item.lower()
    for pattern, name in _NORMALIZERS:
        if re.search(pattern, low):
            return name
    return low.strip()


def _build_index() -> dict:
    with open(config.DATA_DIR / "seed_claims.json", encoding="utf-8") as f:
        claims = json.load(f)["claims"]
    buckets: dict[str, list[int]] = {}
    for claim in claims:
        for line in claim.get("estimate", []):
            key = (line["part_type"], _normalize_item(line["item"]))
            buckets.setdefault(key, []).append(line["amount_inr"])
    return {
        f"{part}|{item}": round(mean(amounts))
        for (part, item), amounts in buckets.items()
    }


def suggest_amount(part_type: str, item: str) -> int | None:
    """Average historical cost for this part/item pair, or None if unseen."""
    global _cache
    if _cache is None:
        _cache = _build_index()
    return _cache.get(f"{part_type}|{_normalize_item(item)}")


def suggest_lines(claim_type: str) -> list[dict]:
    """Common line items for a claim type with suggested amounts, so the
    garage form starts pre-filled. Amounts are editable suggestions only."""
    templates = {
        "accident": [
            ("Bumper", "plastic"), ("Paint", "paint"), ("Labour", "labour"),
        ],
        "theft": [("Vehicle (theft)", "total")],
        "flood": [("Upholstery", "plastic"), ("Wiring repair", "plastic"), ("Labour", "labour")],
        "glass": [("Windshield", "glass"), ("Labour", "labour")],
    }
    key = "flood" if claim_type in config.FLOOD_ALIASES else claim_type
    lines = []
    for item, part in templates.get(key, templates["accident"]):
        lines.append({
            "item": item,
            "part_type": part,
            "suggested_amount_inr": suggest_amount(part, item),
            "amount_inr": None,  # garage fills this in
        })
    return lines
