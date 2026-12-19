"""Explore a two-place slot without changing the clinic or its migrations."""

import sqlite3

import pytest
from render import TARGET, fixture
from sqlalchemy.exc import IntegrityError

from pet_health import clinic


@pytest.fixture
def calendar():
    c = fixture(49, False)
    yield c
    c.engine.dispose()


@pytest.mark.parametrize("opened", [True, False])
@pytest.mark.parametrize("hours", [47, 48, 49])
def test_original_proposal_agrees_with_approved_write(hours, opened):
    c = fixture(hours, opened)
    try:
        allowed = c.proposal(101, TARGET)["can_reschedule"]
        assert allowed == (hours >= 48 and opened)
        result = c.change(101, 3, lambda _: True)
        assert (result["status"] == "moved") == allowed
        assert (
            c.read("SELECT slot FROM visits WHERE id=101")[0]["slot"] == 3
        ) == allowed
    finally:
        c.engine.dispose()


def test_relaxing_only_the_decision_loses_information(calendar, monkeypatch):
    before = calendar.visits()
    original = clinic.move_decision

    # Deliberately incomplete change. The input cannot distinguish a
    # nonexistent slot from one occupied by the first of two pets.
    def assume_room(notice, opened):
        return original(notice, True)

    monkeypatch.setattr(clinic, "move_decision", assume_room)
    missing = "2026-12-21T09:00:00+00:00"
    assert not calendar.read("SELECT id FROM slots WHERE at=:at", at=missing)
    for target in (TARGET, missing):
        assert calendar.proposal(101, target)["can_reschedule"]

    def approve(_):
        pytest.fail("The slot filter should stop the move before confirmation")

    assert calendar.change(101, 3, approve)["status"] == "unavailable"
    assert calendar.visits() == before


def test_conditional_update_still_refuses_second_visit(calendar, monkeypatch):
    before = calendar.visits()
    monkeypatch.setattr(calendar, "slots", lambda: calendar.read("SELECT * FROM slots"))
    reviewed = []
    result = calendar.change(101, 3, lambda p: reviewed.append(p) is None)
    assert len(reviewed) == 1
    assert result["status"] == "unavailable"
    assert calendar.visits() == before


def test_database_still_refuses_unconditional_update(calendar):
    before = calendar.visits()
    with pytest.raises(IntegrityError, match="UNIQUE constraint failed: visits.slot"):
        with calendar.engine.begin() as conn:
            conn.exec_driver_sql("UPDATE visits SET slot=3 WHERE id=101")
    assert calendar.visits() == before


def test_one_visit_per_place():
    db = sqlite3.connect(":memory:")
    db.executescript("""
        PRAGMA foreign_keys = ON;
        CREATE TABLE places (id INTEGER PRIMARY KEY, slot INTEGER NOT NULL);
        CREATE TABLE visits (
            id INTEGER PRIMARY KEY,
            place INTEGER NOT NULL UNIQUE REFERENCES places(id)
        );
        INSERT INTO places VALUES (10, 1), (30, 3), (31, 3), (40, 4);
        INSERT INTO visits VALUES (101, 10), (103, 30), (102, 40);
    """)

    def available(slot):
        return db.execute(
            """SELECT id FROM places WHERE slot = ?
               AND id NOT IN (SELECT place FROM visits) ORDER BY id LIMIT 1""",
            (slot,),
        ).fetchone()

    assert available(99) is None
    assert available(3) == (31,)
    db.execute("UPDATE visits SET place=31 WHERE id=101")
    assert available(3) is None
    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE constraint failed"):
        db.execute("UPDATE visits SET place=31 WHERE id=102")
    assert db.execute("SELECT place FROM visits WHERE id=102").fetchone() == (40,)
    db.close()
