"""Offline regression tests for the terminal's user-visible output."""

import json
from unittest.mock import Mock

import pytest
from langchain_core.messages import AIMessage, HumanMessage
from render import CROSS_QUESTION, TARGET, fixture, lookup

from pet_health.graph import LIMIT, build
from pet_health.proposal import Claims, build_proposal, render

WRONG = "Yes, you can move it."
CONTACT = "Please contact reception to approve this change."


def call(*names):
    args = {
        "propose_move": {"visit_id": 101, "target": TARGET},
        "reschedule": {"visit_id": 101, "slot_id": 3},
    }
    return AIMessage(
        content=WRONG,
        tool_calls=[
            dict(name=name, args=args.get(name, {}), id=str(i))
            for i, name in enumerate(names)
        ],
    )


def chat(c, *messages):
    llm = Mock()
    llm.bind_tools.return_value.invoke.side_effect = messages
    llm.with_structured_output.return_value.invoke.return_value = {
        "raw": AIMessage(content=WRONG)
    }
    before = c.visits()
    graph = build(
        llm,
        c,
        None,
        lambda _: pytest.fail("Unexpected consent request"),
        [],
        proposals=True,
    )
    state = graph.invoke({"messages": [HumanMessage(content=CROSS_QUESTION)]})
    assert c.visits() == before
    return state["messages"][-1].text


@pytest.mark.parametrize(
    "names",
    [
        (),
        ("list_visits",),
        ("list_visits", "available_slots"),
        ("available_slots", "list_visits"),
    ],
)
def test_unverified_answer_never_reaches_terminal(names):
    c = fixture(49, False)
    try:
        replies = [call(*names)] if names else []
        answer = chat(c, *replies, AIMessage(content=WRONG))
        assert WRONG not in answer and "--proposal" in answer
        assert ("Kassandra Helenna" in answer) == bool(names)
    finally:
        c.engine.dispose()


def test_exhausted_budget_and_failed_lookup():
    c = fixture(49, False)
    try:
        invalid = call("propose_move")
        invalid.tool_calls[0]["args"]["visit_id"] = 999
        for answer in (
            chat(c, invalid, AIMessage(content=WRONG)),
            chat(c, *[call("list_visits") for _ in range(LIMIT)]),
        ):
            assert WRONG not in answer and "--proposal" in answer
    finally:
        c.engine.dispose()


def test_reception_rule_reaches_chat_and_blocks_write():
    c = fixture(49, True)
    try:
        c.reception_required = frozenset({101})
        facts = c.proposal(101, TARGET)
        assert facts["target_open"] and facts["eligible"]
        assert facts["blocking_reasons"] == ("RECEPTION_APPROVAL_REQUIRED",)
        assert (
            facts["user_message"]
            == CONTACT + " Your original appointment is unchanged."
        )
        assert not c.check_move(101, TARGET)["can_reschedule"]
        assert "recepção" in c.proposal(101, TARGET, locale="pt-BR")["user_message"]
        for tool in ("propose_move", "reschedule"):
            answer = chat(c, call(tool))
            assert CONTACT in answer and WRONG not in answer
    finally:
        c.engine.dispose()


def test_reception_rule_changes_during_review():
    c = fixture(49, True)
    try:
        before = c.visits()
        assert c.proposal(101, TARGET)["can_reschedule"]

        def confirm(_):
            c.reception_required = frozenset({101})
            return True

        assert c.change(101, 3, confirm)["status"] == "changed_since_review"
        assert before == c.visits()
    finally:
        c.engine.dispose()


def test_display_unknown_reason_or_fall_back():
    c = fixture(49, True)
    try:
        f = c.proposal(101, TARGET)
        f.update(can_reschedule=False, blocking_reasons=["FUTURE_RULE"])
        for message in ("Please contact the records desk.", None, "  "):
            f["user_message"] = message
            result = render(f, "decision_first")
            assert "not possible" in result and "FUTURE_RULE" not in result
            assert ("records desk" in result) == bool(message and message.strip())
        del f["user_message"]
        assert "Nothing has been changed" in render(f, "decision_first")
    finally:
        c.engine.dispose()


def test_model_cannot_supply_or_replace_explanation():
    c = fixture(49, True)
    try:
        c.reception_required = frozenset({101})
        f = c.proposal(101, TARGET)
        payload = {k: f[k] for k in Claims.model_fields}
        payload.update(layout="notice_first", user_message=WRONG)
        llm = Mock()
        llm.with_structured_output.return_value.invoke.return_value = {
            "raw": AIMessage(content=json.dumps(payload))
        }
        state = build_proposal(c, llm, 101, TARGET, CROSS_QUESTION).invoke({})
        assert "extra_forbidden:user_message" in state["issues"]
        assert CONTACT in state["answer"] and WRONG not in state["answer"]
    finally:
        c.engine.dispose()


@pytest.mark.parametrize("hours", [36, 47, 48, 49])
@pytest.mark.parametrize("opened", [True, False])
@pytest.mark.parametrize("hold", [True, False])
def test_decision_message_and_write(hours, opened, hold):
    c = fixture(hours, opened)
    try:
        if hold:
            c.reception_required = frozenset({101})
        f = c.proposal(101, TARGET)
        allowed = hours >= 48 and opened and not hold
        assert f["can_reschedule"] is allowed
        message = f["user_message"] or ""
        assert ("enough notice" in message) == (hours < 48)
        assert ("unavailable" in message) == (not opened)
        assert (CONTACT in message) == hold
        assert bool(message) == (not allowed)
        confirm = Mock(return_value=True)
        assert (c.change(101, 3, confirm)["status"] == "moved") == allowed
        assert confirm.called == allowed
        assert (
            c.read("SELECT slot FROM visits WHERE id=101")[0]["slot"] == 3
        ) == allowed
    finally:
        c.engine.dispose()


def test_preserve_original_benchmark_contract():
    c = fixture(47, False)
    try:
        llm = Mock()
        llm.with_structured_output.return_value.invoke.return_value = {
            "raw": AIMessage(content="invalid")
        }
        state = build_proposal(c, llm, 101, TARGET, CROSS_QUESTION, legacy=True).invoke(
            {}
        )
        assert state["facts"] == lookup(c, True).model_dump()
        assert state["answer"].endswith("Nothing has been changed.")
    finally:
        c.engine.dispose()
