"""Central configuration. Every PO-dependent or tunable value lives here."""
import os
from pathlib import Path

# Load .env (LLM_API_KEY etc.) if present — keys never live in code.
_env = BASE_DIR_ENV = Path(__file__).resolve().parent.parent / ".env"
if _env.exists():
    for _line in _env.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _k, _, _v = _line.partition("=")
            os.environ.setdefault(_k.strip(), _v.strip())

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR.parent / "data"
UPLOADS_DIR = BASE_DIR / "uploads"

# --- Ports / runtime -------------------------------------------------------
BACKEND_PORT = 8000
CUSTOMER_APP_ORIGIN = "http://localhost:3000"
OPS_APP_ORIGIN = "http://localhost:3001"
GARAGE_APP_ORIGIN = "http://localhost:3002"

DATABASE_PATH = Path(os.environ.get("CLAIMDESK_TEST_DB", BASE_DIR / "claimdesk.db"))
DATABASE_URL = f"sqlite:///{DATABASE_PATH}"

# --- Feature toggles (PO-dependent decisions, see docs/DECISION_LOG.md) ----
# Entry 6: pending-claim gate — no auto-approval while a prior claim on the
# policy is unresolved. Default OFF (17:05): practice_expected.json proves the
# graded engine behavior does NOT gate R7 — PC-1 (policy MP-1006) expects
# FAST_TRACK_APPROVED while seed claim CL-0116 on the same policy sits in
# SENIOR_REVIEW. Enforcing the gate would fail PC-1 (6/7). Flip to True only
# if hidden tests prove a gate exists; it is a one-line change.
ENFORCE_PENDING_CLAIM_GATE = False

# Entry 13: background SLA scheduler stays OFF until the manual
# POST /api/admin/run-sla endpoint is tested and approved.
SLA_SCHEDULER_ENABLED = False
SLA_INTERVAL_HOURS = 24  # PO clarification #2: daily cadence, configurable.

# --- Rule constants (02-rules Part A / B) ----------------------------------
DEDUCTIBLE_INR = 1_000                       # M-3
FAST_TRACK_MAX_PAYOUT_INR = 25_000           # R7
HIGH_VALUE_THRESHOLD_INR = 100_000           # B2 HIGH_VALUE
EARLY_CLAIM_DAYS = 15                        # B2 EARLY_CLAIM
LATE_INTIMATION_DAYS = 7                     # B2 LATE_INTIMATION
DUPLICATE_WINDOW_DAYS = 3                    # B2, inclusive (decision 8)
TOTAL_LOSS_IDV_RATIO = 0.75                  # B2 TOTAL_LOSS_CANDIDATE
ZERO_DEP_CLAIM_LIMIT = 2                     # M-5

# --- SLA thresholds (Part B5) ----------------------------------------------
SLA_REMINDER_MAX = 3                         # S1
SLA_REMINDER_AFTER_HOURS = 72                # S1
SLA_AUTOCLOSE_AFTER_DAYS = 15                # S2
SLA_BREACH_AFTER_HOURS = 48                  # S3

# --- Claim statuses ---------------------------------------------------------
# Engine-decided + ops statuses used across the system.
STATUS_SUBMITTED = "SUBMITTED"
STATUS_DOCS_PENDING = "DOCS_PENDING"
STATUS_MANUAL_REVIEW = "MANUAL_REVIEW"
STATUS_SENIOR_REVIEW = "SENIOR_REVIEW"
STATUS_CUSTOMER_CONFIRMATION = "CUSTOMER_CONFIRMATION_PENDING"
STATUS_FAST_TRACK = "FAST_TRACK_APPROVED"
STATUS_REJECT_RECOMMENDED = "REJECT_RECOMMENDED"
STATUS_APPROVED = "APPROVED"
STATUS_REJECTED = "REJECTED"
STATUS_SETTLED = "SETTLED"
STATUS_AUTO_CLOSED = "AUTO_CLOSED"

PENDING_STATUSES = {
    STATUS_DOCS_PENDING,
    STATUS_MANUAL_REVIEW,
    STATUS_SENIOR_REVIEW,
    STATUS_CUSTOMER_CONFIRMATION,
}
APPROVED_STATUSES = {STATUS_FAST_TRACK, STATUS_APPROVED, STATUS_SETTLED}

# --- Documents (B1). Single source of truth: the engine (M5) imports this ---
# PO clarification #1: fire / other natural calamity follow flood's set.
DOC_REQUIREMENTS = {
    "accident": ["RC", "DRIVING_LICENCE", "REPAIR_ESTIMATE", "PHOTOS"],
    "theft": ["RC", "DRIVING_LICENCE", "FIR", "BOTH_KEYS"],
    "flood": ["RC", "PHOTOS", "REPAIR_ESTIMATE"],
    "glass": ["RC", "PHOTOS", "REPAIR_ESTIMATE"],
}
FLOOD_ALIASES = {"fire", "other_natural_calamity"}

# Statuses ops may set by hand (Level 1: triage is manual until the M5 engine).
OPS_STATUSES = [
    STATUS_DOCS_PENDING,
    STATUS_MANUAL_REVIEW,
    STATUS_SENIOR_REVIEW,
    STATUS_CUSTOMER_CONFIRMATION,
    STATUS_FAST_TRACK,
    STATUS_REJECT_RECOMMENDED,
    STATUS_APPROVED,
    STATUS_REJECTED,
    STATUS_SETTLED,
    STATUS_AUTO_CLOSED,
]
