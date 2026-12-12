"""M-4 depreciation + car-age arithmetic (pure unit tests)."""
from datetime import date

from app.engine.depreciation import full_months, metal_rate, rate_for


class TestFullMonths:
    def test_day_reached_counts(self):
        # PC-2 case: 2025-10-01 -> 2026-12-03 = 14 complete months
        assert full_months(date(2025, 10, 1), date(2026, 12, 3)) == 14

    def test_day_not_reached_does_not_count(self):
        # Nov 30 < registration day (1st)? No — 30 >= 1. Use a date before the
        # registration day: 2025-10-01 -> 2026-09-30 = 11 complete months
        assert full_months(date(2025, 10, 1), date(2026, 9, 30)) == 11

    def test_pc4_case(self):
        # 2023-01-05 -> 2026-11-20 = 46 months
        assert full_months(date(2023, 1, 5), date(2026, 11, 20)) == 46

    def test_pc3_day_before_month_not_counted(self):
        # 2026-05-20 -> 2026-11-01: Nov not reached 20th -> 5 complete months
        assert full_months(date(2026, 5, 20), date(2026, 11, 1)) == 5

    def test_same_day_is_zero(self):
        assert full_months(date(2026, 1, 10), date(2026, 1, 10)) == 0

    def test_exactly_one_month(self):
        assert full_months(date(2026, 1, 10), date(2026, 2, 10)) == 1

    def test_never_negative(self):
        assert full_months(date(2026, 12, 31), date(2026, 1, 1)) == 0


class TestMetalBrackets:
    def test_brackets(self):
        assert metal_rate(0) == 0
        assert metal_rate(6) == 0
        assert metal_rate(7) == 5
        assert metal_rate(12) == 5
        assert metal_rate(13) == 10
        assert metal_rate(24) == 10
        assert metal_rate(25) == 15
        assert metal_rate(36) == 15
        assert metal_rate(37) == 25
        assert metal_rate(48) == 25
        assert metal_rate(49) == 35
        assert metal_rate(60) == 35
        assert metal_rate(61) == 40
        assert metal_rate(120) == 40


class TestFlatRates:
    def test_table(self):
        assert rate_for("plastic", 10) == 50
        assert rate_for("rubber", 10) == 50
        assert rate_for("fibreglass", 10) == 30
        assert rate_for("glass", 10) == 0
        assert rate_for("paint", 10) == 25
        assert rate_for("labour", 10) == 0

    def test_metal_uses_age(self):
        assert rate_for("metal", 14) == 10

    def test_unknown_part_type_never_crashes(self):
        assert rate_for("unobtanium", 14) == 0
