"""Pydantic schemas — the API contract and app-facing request/response shapes.

Contract field names are exact (Part C). Do not rename.
"""
import json
from datetime import date, datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


# --- Contract: POST /api/claims (one claim object, same shape as practice_claims.json) ---
class EstimateLineIn(BaseModel):
    item: str
    part_type: str
    amount_inr: int


class ClaimFileIn(BaseModel):
    claim_id: str
    policy_no: str
    claim_type: str
    incident_date: date
    reported_at: datetime
    garage_id: str
    description: str = ""
    declarations: dict[str, Any] = Field(default_factory=dict)
    documents_submitted: list[str] = Field(default_factory=list)
    estimate: list[EstimateLineIn] = Field(default_factory=list)


# --- Contract responses -----------------------------------------------------------------
class ClaimFileOut(BaseModel):
    claim_id: str
    status: str
    flags: list[str]
    estimated_payable_inr: int
    missing_documents: list[str]
    notifications: list[str]


class SlaAction(BaseModel):
    claim_id: str
    action: str  # REMINDER_SENT | AUTO_CLOSED | SLA_BREACH


class SlaOut(BaseModel):
    actions: list[SlaAction]


# --- Ops actions ------------------------------------------------------------------------
class StatusUpdateIn(BaseModel):
    to_status: str
    note: str | None = None


class NoteIn(BaseModel):
    note: str


class EstimateLineFull(BaseModel):
    item: str
    part_type: str
    amount_inr: int


class EstimateIn(BaseModel):
    lines: list[EstimateLineFull]
    assisted_by_ai: bool = False


class ParseIn(BaseModel):
    text: str
    claim_type: str


# --- Reference / app-facing -------------------------------------------------------------
class GarageOut(BaseModel):
    garage_id: str
    name: str
    city: str
    network: bool


class PolicyLookupOut(BaseModel):
    policy_no: str
    holder_first_name: str
    city: str
    vehicle_make_model: str
    vehicle_reg_no: str
    idv_inr: int
    start_date: date
    end_date: date
    zero_dep_addon: bool
    ncb_percent: int
    base_od_premium_inr: int
    active_on: Optional[date] = None  # filled by the router for the requested date


class ClaimSummaryOut(BaseModel):
    claim_id: str
    policy_no: str
    claim_type: str
    incident_date: date
    status: str
    flags: list[str]
    estimated_payable_inr: Optional[int]
    status_updated_at: datetime
    reminders_sent: int


class ClaimDetailOut(ClaimSummaryOut):
    description: str
    declarations: dict[str, Any]
    reported_at: datetime
    garage_id: str
    garage_name: str
    garage_network: bool
    documents_submitted: list[str]
    approved_amount_inr: Optional[int]
    engine_trace: list[str]
    notifications: list[dict[str, Any]]
    status_history: list[dict[str, Any]]
    estimate_lines: list[dict[str, Any]]


def as_json_dict(raw: str, default):
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return default
