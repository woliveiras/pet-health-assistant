import pytest
from weekday import check_weekdays


def test_reject_incorrect_weekday():
    with pytest.raises(AssertionError, match="Tuesday"):
        check_weekdays("tomorrow (Monday, December 15, 2026)", 2026)


def test_matching_weekdays():
    check_weekdays("Tuesday, December 15 and Monday December 21, 2026", 2026)


def test_day_after_date():
    with pytest.raises(AssertionError, match="Monday"):
        check_weekdays("December 14, 2026 (Sunday)", 2026)
