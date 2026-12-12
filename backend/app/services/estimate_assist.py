"""LLM-assisted estimate parsing (Level 3, PO-approved).

The garage types damage in free text; the LLM converts it into structured
line items — item + part_type ONLY. The AI never invents prices: amounts come
from the price index (price_index.py) as editable suggestions, and the garage
confirms or edits everything before submission.

Safety rails:
- Key from env var LLM_API_KEY (never in code; brief rule: repo is public).
- Strict JSON validation; any failure falls back to claim-type templates.
- One cheap call per parse (vultr/glm-5.3-flash), input length capped.
- Fallback result is marked as such so the UI never overstates AI use.
"""
import json
import os
import re

import httpx

from app.services.price_index import suggest_amount, suggest_lines

BASE_URL = "https://lpu-hack.ackodev.com/openai"
MODEL = "vultr/glm-5.3-flash"
MAX_TEXT_CHARS = 600

VALID_PART_TYPES = {"plastic", "rubber", "fibreglass", "glass", "paint", "labour", "metal", "total"}

_SYSTEM_PROMPT = (
    "You convert a garage mechanic's damage description into JSON line items "
    "for an insurance repair estimate. Output ONLY a JSON array, each element "
    '{"item": "<short item name>", "part_type": "<one of: plastic, rubber, '
    'fibreglass, glass, paint, labour, metal, total>"}. Rules: no prices, no '
    "extra keys, 1-6 lines, merge duplicates. If the description mentions a "
    "part needing repaint, include a separate paint line. If it mentions work "
    "time, include a labour line."
)


def _fallback_lines(claim_type: str, reason: str) -> dict:
    return {
        "source": "fallback",
        "reason": reason,
        "lines": suggest_lines(claim_type),
    }


def _post_process(parsed: list, claim_type: str) -> list[dict]:
    """Attach index-suggested amounts; drop invalid part types."""
    lines = []
    for entry in parsed[:6]:
        if not isinstance(entry, dict):
            continue
        item = str(entry.get("item", "")).strip()[:60]
        part = str(entry.get("part_type", "")).strip().lower()
        if not item or part not in VALID_PART_TYPES:
            continue
        lines.append({
            "item": item,
            "part_type": part,
            "suggested_amount_inr": suggest_amount(part, item),
            "amount_inr": None,
        })
    return lines or suggest_lines(claim_type)


def parse_damage_description(text: str, claim_type: str) -> dict:
    """Returns {source: 'ai'|'fallback', reason?: str, lines: [...]}."""
    text = (text or "").strip()[:MAX_TEXT_CHARS]
    api_key = os.environ.get("LLM_API_KEY", "").strip()
    if not text:
        return _fallback_lines(claim_type, "no description given")
    if not api_key:
        return _fallback_lines(claim_type, "LLM_API_KEY not configured")

    try:
        resp = httpx.post(
            f"{BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": MODEL,
                "messages": [
                    {"role": "system", "content": _SYSTEM_PROMPT},
                    {"role": "user", "content": text},
                ],
                "temperature": 0,
                "max_tokens": 300,
            },
            timeout=15,
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
        # Tolerate ```json fences
        match = re.search(r"\[.*\]", content, re.DOTALL)
        if not match:
            return _fallback_lines(claim_type, "LLM returned no JSON array")
        parsed = json.loads(match.group(0))
        if not isinstance(parsed, list):
            return _fallback_lines(claim_type, "LLM JSON was not a list")
        return {"source": "ai", "lines": _post_process(parsed, claim_type)}
    except (httpx.HTTPError, KeyError, ValueError, json.JSONDecodeError) as exc:
        return _fallback_lines(claim_type, f"LLM unavailable: {type(exc).__name__}")
