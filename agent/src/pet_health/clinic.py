"""One fictional household and one clinic with a fixed simulation clock."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, event, text

from .explanations import explain

ROOT = Path(__file__).resolve().parents[2]
NOW = datetime(2026, 12, 14, 8, tzinfo=UTC)
NOTICE = 48
VISITS = """SELECT v.id, v.pet, v.kind, v.version, s.at FROM visits v
            JOIN slots s ON v.slot=s.id"""


def policy(visit):
    eligible = datetime.fromisoformat(visit["at"]) - NOW >= timedelta(hours=NOTICE)
    return dict(
        minimum_hours=NOTICE,
        eligible=eligible,
        reason="Notice met" if eligible else "Insufficient notice",
    )


def move_decision(notice, opened, *, needs_approval=False):
    blockers = []
    if not notice["eligible"]:
        blockers.append("INSUFFICIENT_NOTICE")
    if not opened:
        blockers.append("TARGET_SLOT_UNAVAILABLE")
    if needs_approval:
        blockers.append("RECEPTION_APPROVAL_REQUIRED")
    return dict(
        **notice,
        target_open=opened,
        can_reschedule=not blockers,
        blocking_reasons=tuple(blockers),
    )


def enable_foreign_keys(connection, _record):
    # SQLite requires this setting on each connection, outside a transaction.
    previous = connection.autocommit
    try:
        connection.autocommit = True
        connection.execute("PRAGMA foreign_keys = ON")
        if connection.execute("PRAGMA foreign_keys").fetchone() != (1,):
            raise RuntimeError("SQLite foreign key enforcement is unavailable")
    finally:
        connection.autocommit = previous


class Clinic:
    def __init__(self, path, *, reception_required=()):
        # Trusted demo configuration, never a tool argument.
        self.reception_required = frozenset(reception_required)
        self.engine = create_engine(f"sqlite:///{path}")
        event.listen(self.engine, "connect", enable_foreign_keys)
        config = Config()
        config.set_main_option("script_location", str(ROOT / "migrations"))
        with self.engine.begin() as conn:
            config.attributes["connection"] = conn
            command.upgrade(config, "head")

    def read(self, sql, **params):
        with self.engine.connect() as conn:
            return [dict(row) for row in conn.execute(text(sql), params).mappings()]

    def pets(self):
        return self.read("SELECT name FROM pets ORDER BY name")

    def history(self, name):
        return self.read(
            "SELECT * FROM pets WHERE name=:name COLLATE NOCASE", name=name
        )

    def visits(self):
        return self.read(VISITS + " ORDER BY s.at")

    def slots(self):
        return self.read(
            "SELECT * FROM slots WHERE id NOT IN (SELECT slot FROM visits) ORDER BY at"
        )

    def check(self, visit_id):
        rows = self.read(VISITS + " WHERE v.id=:id", id=visit_id)
        return policy(rows[0]) if rows else {"error": "Unknown visit"}

    def _decision(self, visit_id, notice, opened):
        if visit_id in self.reception_required:
            return move_decision(notice, opened, needs_approval=True)
        return move_decision(notice, opened)

    def check_move(self, visit_id, target):
        """Historical benchmark only. Separate reads require a fixed calendar. Use proposal for a consistent snapshot."""
        notice = self.check(visit_id)
        if "error" in notice:
            return notice
        opened = any(slot["at"] == target for slot in self.slots())
        return self._decision(visit_id, notice, opened)

    def proposal(self, visit_id, target, *, locale="en"):
        """Read the visit and target together so both refer to the same snapshot."""
        rows = self.read(
            """SELECT v.id,v.pet,s.at,
            EXISTS(SELECT 1 FROM slots t WHERE t.at=:target AND
            NOT EXISTS(SELECT 1 FROM visits other WHERE other.slot=t.id)) AS opened
            FROM visits v JOIN slots s ON v.slot=s.id WHERE v.id=:visit""",
            visit=visit_id,
            target=target,
        )
        if not rows:
            return {"error": "Unknown visit"}
        v = rows[0]
        decision = self._decision(visit_id, policy(v), bool(v["opened"]))
        return dict(
            pet=v["pet"],
            visit_id=v["id"],
            eligible=decision["eligible"],
            reason=decision["reason"],
            minimum_hours=decision["minimum_hours"],
            checked_at=NOW.isoformat(),
            original_start=v["at"],
            hours_until_original=(datetime.fromisoformat(v["at"]) - NOW)
            / timedelta(hours=1),
            target=target,
            target_open=decision["target_open"],
            can_reschedule=decision["can_reschedule"],
            blocking_reasons=decision["blocking_reasons"],
            user_message=explain(decision["blocking_reasons"], locale),
        )

    def change(self, visit_id, slot_id, confirm):
        visit = next((v for v in self.visits() if v["id"] == visit_id), None)
        slot = next((s for s in self.slots() if s["id"] == slot_id), None)
        if not visit or not slot:
            return {"status": "unavailable"}
        notice = policy(visit)
        decision = self._decision(visit_id, notice, True)
        if not decision["can_reschedule"]:
            return {
                "status": "blocked",
                **decision,
                "user_message": explain(decision["blocking_reasons"]),
            }
        if not confirm({"visit": visit, "target": slot}):
            return {"status": "declined"}
        with self.engine.begin() as conn:
            conn.exec_driver_sql("BEGIN IMMEDIATE")
            current = (
                conn.execute(text(VISITS + " WHERE v.id=:id"), {"id": visit_id})
                .mappings()
                .first()
            )
            if (
                not current
                or dict(current) != visit
                or not self._decision(visit_id, policy(current), True)["can_reschedule"]
            ):
                return {"status": "changed_since_review"}
            result = conn.execute(
                text("""UPDATE visits SET slot=:slot, version=version+1
                WHERE id=:id AND EXISTS (SELECT 1 FROM slots WHERE id=:slot AND at=:at)
                AND NOT EXISTS (SELECT 1 FROM visits WHERE slot=:slot)"""),
                dict(id=visit_id, slot=slot_id, at=slot["at"]),
            )
            if not result.rowcount:
                return {"status": "unavailable"}
        return {"status": "moved", "pet": visit["pet"], "at": slot["at"]}
