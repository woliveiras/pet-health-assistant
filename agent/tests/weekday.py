"""Check explicit English weekday and month-day pairs in the synthetic scenarios."""

import re
from datetime import date

WEEKDAYS = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()
MONTHS = "January February March April May June July August September October November December".split()
DATE = re.compile(
    rf"\b({'|'.join(WEEKDAYS)}),?\s+({'|'.join(MONTHS)})\s+(\d{{1,2}})\b(?:,?\s+(\d{{4}})\b)?",
    re.IGNORECASE,
)


REVERSED = re.compile(
    rf"\b({'|'.join(MONTHS)})\s+(\d{{1,2}}),?\s+(\d{{4}})\s*\(({'|'.join(WEEKDAYS)})\)",
    re.IGNORECASE,
)


def check_weekdays(text, year):
    text = REVERSED.sub(r"\4, \1 \2, \3", text.replace("**", ""))

    for day, month, number, stated_year in DATE.findall(text):
        actual = date(
            int(stated_year or year), MONTHS.index(month.title()) + 1, int(number)
        )
        expected = WEEKDAYS[actual.weekday()]
        assert day.title() == expected, f"{actual} is {expected}, reported as {day}"
