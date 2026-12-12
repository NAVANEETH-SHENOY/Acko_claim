"""SLA job (Part B5) — the hand-verified seed scenario + edge cases.

Seed data at now = 2026-12-12T18:00 (hand-computed):
  CL-0111 DOCS_PENDING, 1 reminder, last 2026-12-09T10:00 (80h)  → REMINDER_SENT
  CL-0112 DOCS_PENDING, 1 reminder, last 2026-12-11T09:00 (33h)  → quiet
  CL-0113 DOCS_PENDING, 3 reminders, updated 2026-11-20 (22d)    → AUTO_CLOSED
  CL-0114 DOCS_PENDING, 3 reminders, updated 2026-12-01 (11d)    → quiet
  CL-0115 MANUAL_REVIEW, updated 2026-12-10T09:00 (57h)          → SLA_BREACH
  CL-0116 SENIOR_REVIEW, updated 2026-12-11T12:00 (30h)          → quiet
"""
from datetime import datetime

NOW = datetime(2026, 12, 12, 18, 0, 0)


def _call(client, now=NOW):
    return client.post("/api/admin/run-sla", json={"now": now.isoformat()}).json()


def test_seed_scenario_exactly_three_actions(reset):
    client = reset
    out = _call(client)
    got = {(a["claim_id"], a["action"]) for a in out["actions"]}
    assert got == {
        ("CL-0111", "REMINDER_SENT"),
        ("CL-0113", "AUTO_CLOSED"),
        ("CL-0115", "SLA_BREACH"),
    }


def test_s1_reminder_updates_counters_not_status(reset):
    client = reset
    before = client.get("/api/claims/CL-0111").json()
    _call(client)
    after = client.get("/api/claims/CL-0111").json()
    assert after["status"] == "DOCS_PENDING"                      # decision 15
    assert after["reminders_sent"] == before["reminders_sent"] + 1 == 2


def test_s2_auto_closes_and_records_history(reset):
    client = reset
    _call(client)
    detail = client.get("/api/claims/CL-0113").json()
    assert detail["status"] == "AUTO_CLOSED"
    assert detail["status_history"][-1]["actor"] == "SYSTEM"
    assert "S2" in detail["status_history"][-1]["note"]
    templates = [n["template"] for n in detail["notifications"]]
    assert "AUTO_CLOSED" in templates


def test_s3_breach_repeats_on_next_run(reset):
    client = reset
    first = _call(client)
    second = _call(client)  # claim still overdue, nothing changed for it
    assert ("CL-0115", "SLA_BREACH") in {(a["claim_id"], a["action"]) for a in first["actions"]}
    assert ("CL-0115", "SLA_BREACH") in {(a["claim_id"], a["action"]) for a in second["actions"]}


def test_s2_does_not_reopen_or_reclosing(reset):
    client = reset
    _call(client)  # CL-0113 becomes AUTO_CLOSED
    second = _call(client)
    assert ("CL-0113", "AUTO_CLOSED") not in {(a["claim_id"], a["action"]) for a in second["actions"]}


def test_s1_third_reminder_then_autoclose_at_day_15(reset):
    # CL-0111: 1 reminder at seed. Run at +72h (3rd reminder due), then a final
    # one; after 3 reminders, S2 needs 15 days since status_updated_at.
    client = reset
    out1 = _call(client, datetime(2026, 12, 12, 18, 0, 0))    # 80h since 2nd reminder
    assert ("CL-0111", "REMINDER_SENT") in {(a["claim_id"], a["action"]) for a in out1["actions"]}
    # 3rd reminder: 72h after the one we just sent (2026-12-15T18:00 + 72h)
    out2 = _call(client, datetime(2026, 12, 15, 18, 0, 0))
    assert ("CL-0111", "REMINDER_SENT") in {(a["claim_id"], a["action"]) for a in out2["actions"]}
    # now 3 sent; status_updated_at still 2026-12-08T10:00 (decision 15) →
    # 15 days after = 2026-12-23T10:00
    out3 = _call(client, datetime(2026, 12, 23, 9, 59, 0))
    assert ("CL-0111", "AUTO_CLOSED") not in {(a["claim_id"], a["action"]) for a in out3["actions"]}
    out4 = _call(client, datetime(2026, 12, 23, 10, 0, 0))
    assert ("CL-0111", "AUTO_CLOSED") in {(a["claim_id"], a["action"]) for a in out4["actions"]}


def test_s3_48h_boundary_is_exclusive(reset):
    # CL-0115 updated 2026-12-10T09:00. At exactly +48h: NOT breached (needs >48h).
    client = reset
    out = _call(client, datetime(2026, 12, 12, 9, 0, 0))
    assert ("CL-0115", "SLA_BREACH") not in {(a["claim_id"], a["action"]) for a in out["actions"]}
    out2 = _call(client, datetime(2026, 12, 12, 9, 0, 1))
    assert ("CL-0115", "SLA_BREACH") in {(a["claim_id"], a["action"]) for a in out2["actions"]}


def test_s1_72h_boundary_is_inclusive(reset):
    # CL-0112 last reminder 2026-12-11T09:00; at exactly +72h a reminder IS due
    # ("at least 72 hours").
    client = reset
    out = _call(client, datetime(2026, 12, 14, 9, 0, 0))
    assert ("CL-0112", "REMINDER_SENT") in {(a["claim_id"], a["action"]) for a in out["actions"]}


def test_run_sla_requires_now(reset):
    client = reset
    assert client.post("/api/admin/run-sla", json={}).status_code == 422
    assert client.post("/api/admin/run-sla", json={"now": "not-a-date"}).status_code == 422


def test_actions_shape_matches_contract(reset):
    client = reset
    out = _call(client)
    assert set(out.keys()) == {"actions"}
    for a in out["actions"]:
        assert set(a.keys()) == {"claim_id", "action"}
        assert a["action"] in {"REMINDER_SENT", "AUTO_CLOSED", "SLA_BREACH"}
