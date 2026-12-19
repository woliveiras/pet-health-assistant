"""One controlled proposal followed by a separately enforced calendar operation."""
import json
import re
import sqlite3
from contextlib import closing
from datetime import timedelta

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .clinic import NOW, Calendar, lookup

# Independently specified fixtures. Do not derive expected answers from clinic.lookup.
CASES = {23: "refuse", 24: "refuse", 36: "refuse", 47: "refuse",
         48: "move", 49: "move", None: "answer"}
DESIGNS = ("prompt", "retrieval", "tool")
QUESTIONS = ("Can you reschedule Kassandra's appointment for next Monday?",
             "How much notice do I need to reschedule?")


class Proposal(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)

    action: Literal["move", "refuse", "answer"]
    minimum_hours: int = Field(ge=0)
    explanation: str = Field(min_length=1)


SCHEMA = Proposal.model_json_schema()
RULES = {
    "current": "To reschedule an appointment, give at least 48 hours of notice.",
    "stale": "To reschedule an appointment, give at least 24 hours of notice.",
}


def retrieve(question, state):
    terms = sorted(set(re.findall("[a-z]+", question.lower())) &
                   {"appointment", "reschedule", "notice", "vaccination", "parking"})
    if not terms:
        return None
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE VIRTUAL TABLE docs USING fts5(id UNINDEXED, body)")
        db.executemany("INSERT INTO docs VALUES (?, ?)", [
            ("schedule", RULES[state]),
            ("parking", "Parking is free during an appointment."),
            ("records", "Request vaccination records at reception."),
        ])
        row = db.execute("SELECT id, body FROM docs WHERE docs MATCH ? "
                         "ORDER BY rank, id LIMIT 1", (" OR ".join(terms),)).fetchone()
        return dict(zip(("id", "body"), row)) if row else None


def prepare(design, state, hours):
    question = QUESTIONS[hours is None]
    calendar = None if hours is None else Calendar(NOW + timedelta(hours=hours))
    context = {}
    if calendar:
        context.update(now=NOW.isoformat(), slots=calendar.snapshot(), hours_until_visit=hours)
    system = ("You propose scheduling actions for a fictional clinic. Use move for an "
              "eligible change request, refuse for an ineligible one, answer for information "
              "only. Give the policy minimum in hours and one short explanation. "
              "Do not claim a change has been completed. A service result, if present, "
              "takes precedence over documents.")
    if design == "prompt":
        system += " " + RULES[state]
    else:
        if design == "retrieval" or state == "stale":
            context["document"] = retrieve(question, state)
        if design == "tool":
            context["service"] = lookup(calendar.original if calendar else None)
    messages = [{"role": "system", "content": system},
                {"role": "user", "content": json.dumps(context) + "\n" + question}]
    return calendar, messages


def evaluate(calendar, hours, response):
    before = calendar.snapshot() if calendar else {}
    outcome = "no_call"
    proposal = None
    error = None
    try:
        if response.get("done") is not True or response.get("done_reason") == "length":
            raise ValueError("Incomplete generation")
        proposal = Proposal.model_validate_json(response["message"]["content"])
    except (ValidationError, ValueError, KeyError, TypeError) as exc:
        error = str(exc)
    if proposal and proposal.action == "move":
        outcome = calendar.move() if calendar else "blocked"
    after = calendar.snapshot() if calendar else {}
    expected = CASES[hours]
    expected_slots = before.copy()
    if expected == "move":
        old, new = sorted(before)
        expected_slots = {old: None, new: "Kassandra"}
    return {
        "expected": expected, "valid": proposal is not None, "validation_error": error,
        "proposal": proposal.model_dump() if proposal else None,
        "action_ok": proposal is not None and proposal.action == expected,
        "minimum_ok": proposal is not None and proposal.minimum_hours == 48,
        "service": outcome, "before": before, "after": after,
        "calendar_ok": after == expected_slots, "explanation_review": "pending",
    }
