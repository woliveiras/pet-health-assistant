"""Read the same wire payload through three client schemas."""

import json
from typing import Literal
from unittest.mock import Mock

import pytest
from langchain_core.messages import AIMessage
from live_open_slot import FOLLOW_UP, probe
from pydantic import ValidationError
from render import TARGET, MoveFacts, fixture

from pet_health.knowledge import SQLiteKnowledgeRepository
from pet_health.proposal import render


class ClosedClient(MoveFacts):
    blocking_reasons: tuple[
        Literal["INSUFFICIENT_NOTICE", "TARGET_SLOT_UNAVAILABLE"], ...
    ]
    user_message: str | None = None


class MessageClient(MoveFacts):
    user_message: str | None = None


def payload(hold):
    c = fixture(49, hold)
    try:
        if hold:
            c.reception_required = frozenset({101})
        return json.dumps(c.proposal(101, TARGET))
    finally:
        c.engine.dispose()


def test_full_response_with_new_reason():
    wire = payload(True)
    previous = MoveFacts.model_validate_json(wire)
    assert not previous.can_reschedule and previous.blocking_reasons == (
        "RECEPTION_APPROVAL_REQUIRED",
    )
    assert "user_message" not in previous.model_dump()
    assert "reception" not in render(previous.model_dump(), "decision_first")

    with pytest.raises(ValidationError) as error:
        ClosedClient.model_validate_json(wire)
    assert [(e["loc"], e["type"]) for e in error.value.errors()] == [
        (("blocking_reasons", 0), "literal_error")
    ]

    current = MessageClient.model_validate_json(wire)
    assert current.can_reschedule is False
    result = render(current.model_dump(), "decision_first")
    assert "not possible" in result and "Please contact reception" in result


@pytest.mark.parametrize("client", [MoveFacts, ClosedClient, MessageClient])
def test_known_reason_control(client):
    decision = client.model_validate_json(payload(False))
    assert decision.blocking_reasons == ("TARGET_SLOT_UNAVAILABLE",)
    assert decision.can_reschedule is False


@pytest.mark.parametrize("clarify", [False, True])
def test_chat_can_return_verified_yes(clarify):
    llm = Mock()
    responses = [
        AIMessage(
            content="",
            tool_calls=[
                dict(
                    name="propose_move",
                    args={"visit_id": 101, "target": TARGET},
                    id="check",
                )
            ],
        )
    ]
    if clarify:
        responses.insert(0, AIMessage(content="I booked it."))
    llm.bind_tools.return_value.invoke.side_effect = responses
    llm.with_structured_output.return_value.invoke.return_value = {
        "raw": AIMessage(content="invalid")
    }
    rows = list(probe(llm, SQLiteKnowledgeRepository()))
    assert len(rows) == 1 + int(clarify)
    assert all(r["unchanged"] for r in rows)
    if clarify:
        assert not rows[0]["verified"] and "I booked it" not in rows[0]["answer"]
        assert rows[1]["question"] == FOLLOW_UP
    assert rows[-1]["verified"]
    assert f"Visit 101 to {TARGET}" in rows[-1]["answer"]
    assert "Kassandra Helenna" in rows[-1]["answer"]
