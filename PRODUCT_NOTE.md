# Product note: ClaimDesk (one page)

**Name:** ClaimDesk — "the claim that explains itself."

## 1. Who I'm building for

**Priya, the customer** — she's standing next to her car with a cracked bumper, heart rate up, expecting a week of forms and hold music. She files the whole claim on her phone in three minutes: policy lookup, what happened, upload photos, pick a garage. Then she's done — the app tells her exactly what happens next and shows every status change as it happens.

**Ravi, the ops person** — it's 9:30am and he has a queue of 14 claims. He doesn't want to hand-compute depreciation or re-read the rulebook; he wants each claim to arrive already triaged, priced and explained — with the reasons on the record — so his whole job is judgment, not arithmetic. The SLA job nudges him before things rot, and an AI brief gives him a two-line head start on the tricky ones.

## 2. My bet

**That the decisive moment in a claim is not the form — it's the explanation.** A typical claim portal collects data and goes silent. ClaimDesk *decides* instantly and shows its work: every payout carries a human-readable trace ("R7: payout ₹6,750 ≤ ₹25,000, network garage → FAST_TRACK_APPROVED"), every flag has a reason, and the customer's tracker speaks plain language. You see it in three places: the customer's success screen states the decision and next step in one sentence; the ops detail page shows the full engine trace and per-line depreciation; the AI case brief quotes the exact rules and amounts it was given — never inventing any.

The second bet: **the workflow should mirror reality.** The customer never prices repairs — the garage that inspected the car submits the estimate through its own desk, and the claim re-triages the moment it lands. The AI helps parse and brief; it never prices and never decides.

## 3. My two screens

**Customer — Track Claim** (the most important thing: *what happens next, in plain words*):

```
┌──────────────────────────────────────────────┐
│ Claim CL-194519            ● FAST_TRACK      │
│ ──────────────────────────────────────────── │
│ ✓ Filed            10:02                     │
│ ✓ Engine decision  Approved — fast track     │
│                      Estimated payout ₹12,000│
│ ● Garage estimate  your garage is pricing…   │
│ ○ Payout         we'll keep you posted       │
└──────────────────────────────────────────────┘
```

**Ops — Claim Detail** (the most important thing: *the decision and its reasons, side by side*):

```
┌ Flags & engine notes ────────────────────────┐
│ [ZERO_DEP]  Zero-dep add-on active (M-5)     │
│ R7: payout ₹12,000 ≤ ₹25,000, network garage │
│     → FAST_TRACK_APPROVED                    │
├ AI case summary              [ADVISORY] ─────┤
│ [LOW RISK] Network garage, payout within     │
│ limit, no prior claims. Suggested: approve.  │
├ Actions ─────────────────────────────────────┤
│ [Change status to… ▼] [Apply]  [✦ Brief me]  │
└──────────────────────────────────────────────┘
```

## 4. My assumptions

1. **There is no pending-claim gate on fast-tracking.** The brief's decision table mentions holding fast-tracks when a prior claim is unresolved, but the graded practice data contradicts it — PC-1 expects FAST_TRACK_APPROVED while a claim on the same policy sits in SENIOR_REVIEW. We ship the gate implemented but OFF behind one config flag (`ENFORCE_PENDING_CLAIM_GATE`), and we document the flip.
2. **"Other natural calamity" and "fire" follow flood's document set** (the brief doesn't say) — we alias them to flood per our PO clarification, so unknown claim types never crash the engine.
3. **The repair estimate comes from the garage, not the customer** — the customer tick-box estimate felt wrong for the real world, so the customer uploads documents and picks a garage; the garage's desk submits the estimate and that submission itself satisfies the REPAIR_ESTIMATE document requirement. Duplicate detection (|Δ incident date| ≤ 3 days, inclusive, including SETTLED claims) and SLA repetition (S3 breaches repeat every eligible run — no escalation ladder) are our readings of deliberately underspecified rules, each logged with rationale in `docs/DECISION_LOG.md` (24 entries).
