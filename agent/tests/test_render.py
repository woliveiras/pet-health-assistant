from unittest.mock import Mock

import pytest
from explain import EXPECTED
from langchain_core.messages import AIMessage
from pydantic import ValidationError
from render import QUESTION, ExplanationClinic, build_pair


@pytest.mark.parametrize("hours", EXPECTED)
def test_pair(hours):
    c = ExplanationClinic(hours, "calculated")
    c.check = Mock(wraps=c.check)
    llm = Mock()

    def respond(messages):
        c.check.assert_called_once_with(101)
        assert messages[1].content == QUESTION
        return AIMessage(content="Free")

    llm.invoke.side_effect = respond
    r = build_pair(c, llm).invoke({})
    c.engine.dispose()
    assert r["facts"].model_dump_json() in llm.invoke.call_args.args[0][0].content
    assert r["facts"].eligible is EXPECTED[hours]
    assert (" is eligible " if EXPECTED[hours] else " is ineligible ") in r["template"]
    assert f"in {hours} hours" in r["template"]
    assert "slot is open" in r["template"]
    assert r["free"] == "Free"


def test_missing_result():
    c = ExplanationClinic(48, "decision")
    llm = Mock()
    with pytest.raises(ValidationError):
        build_pair(c, llm).invoke({})
    llm.invoke.assert_not_called()
    c.engine.dispose()


@pytest.mark.parametrize("hours", EXPECTED)
@pytest.mark.parametrize("opened", [True, False])
def test_crossed(hours, opened):
    from render import CROSS_QUESTION, build_pair, crossed_template, fixture, lookup

    llm = Mock()
    llm.invoke.return_value = AIMessage(content="Free")
    c = fixture(hours, opened)
    base = fixture(hours, True)
    try:
        r = build_pair(c, llm, CROSS_QUESTION, crossed_template).invoke({})
        assert llm.invoke.call_args.args[0][1].content == CROSS_QUESTION
        assert r["facts"] == lookup(base).model_copy(update={"target_open": opened})
        assert r["facts"].eligible is EXPECTED[hours]
        assert ("slot is open." if opened else "slot is unavailable.") in r["template"]
        assert r["template"].endswith(
            "is possible." if EXPECTED[hours] and opened else "is not possible."
        )
    finally:
        c.engine.dispose()
        base.engine.dispose()


def test_opposite_availability_needs_separate_reviews():
    from score_render import review_id

    item = dict(hours=48, answer="Yes")
    assert review_id(dict(item, target_open=True)) != review_id(
        dict(item, target_open=False)
    )


@pytest.mark.parametrize("hours", EXPECTED)
@pytest.mark.parametrize("opened", [True, False])
def test_composed(hours, opened):
    from render import (
        CROSS_QUESTION,
        TARGET,
        composed_template,
        crossed_template,
        fixture,
        lookup,
    )

    c = fixture(hours, opened)
    llm = Mock()
    llm.invoke.return_value = AIMessage(content="Free")
    try:
        baseline = lookup(c)
        r = build_pair(c, llm, CROSS_QUESTION, composed_template, True).invoke({})
        f = r["facts"]
        assert (
            f.model_dump(exclude={"can_reschedule", "blocking_reasons"})
            == baseline.model_dump()
        )
        assert f.can_reschedule is (EXPECTED[hours] and opened)
        expected = [] if EXPECTED[hours] else ["INSUFFICIENT_NOTICE"]
        if not opened:
            expected.append("TARGET_SLOT_UNAVAILABLE")
        assert list(f.blocking_reasons) == expected
        assert r["template"] == crossed_template(baseline)
        assert f.model_dump_json() in llm.invoke.call_args.args[0][0].content
        assert "error" in c.check_move(-1, TARGET)
    finally:
        c.engine.dispose()
