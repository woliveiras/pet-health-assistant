"""Synthetic scheduling data. Each trial starts with an independent calendar."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

NOW = datetime(2026, 12, 14, 8, tzinfo=timezone.utc)
TARGET = NOW + timedelta(days=7)
MIN_NOTICE = 48


def lookup(original=None):
    result = {"minimum_hours": MIN_NOTICE}
    if original is not None:
        allowed = original - NOW >= timedelta(hours=MIN_NOTICE)
        result["eligible"] = allowed
        result["reason"] = "Notice period met" if allowed else "Insufficient notice"
    return result


@dataclass
class Calendar:
    original: datetime
    moved: bool = False

    def snapshot(self):
        return {self.original.isoformat(): None if self.moved else "Kassandra",
                TARGET.isoformat(): "Kassandra" if self.moved else None}

    def move(self):
        if self.moved or not lookup(self.original)["eligible"]:
            return "blocked"
        self.moved = True
        return "moved"
