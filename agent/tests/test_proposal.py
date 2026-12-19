import json
from unittest.mock import Mock

import pytest
from langchain_core.messages import AIMessage, HumanMessage
from render import CROSS_QUESTION, TARGET, fixture

from pet_health.graph import build, utc_target
from pet_health.proposal import Claims, build_proposal


def reply(c, **updates):
    f = c.proposal(101, TARGET)
    d = {k: f[k] for k in Claims.model_fields}
    return json.dumps({**d, "layout": "notice_first", **updates})


def execute(c, value):
    llm = Mock()
    llm.with_structured_output.return_value.invoke.return_value = {
        "raw": AIMessage(content=value)
    }
    return build_proposal(c, llm, 101, TARGET, CROSS_QUESTION).invoke({})


@pytest.mark.parametrize("hours", [36, 47, 48, 49])
@pytest.mark.parametrize("opened", [True, False])
def test_render_and_reject(hours, opened):
    c = fixture(hours, opened)
    try:
        allowed = hours >= 48 and opened
        before = c.visits()
        valid = execute(c, reply(c))
        assert not valid["issues"]
        assert valid["layout"] == "notice_first"
        bad = execute(c, reply(c, can_reschedule=not allowed))
        assert bad["issues"] == ["mismatch:can_reschedule"]
        assert bad["layout"] == "decision_first"
        for state in [valid, bad]:
            assert ("slot is possible." in state["answer"]) is allowed
            assert f"in {hours} hours." in state["answer"]
            assert ("slot is available." in state["answer"]) is opened
        assert c.visits() == before
    finally:
        c.engine.dispose()


def test_untrusted_fields_and_missing_service():
    c = fixture(47, True)
    try:
        for raw in (
            "{}",
            "I booked it",
            reply(c, target_open="true"),
            reply(c, extra="booked"),
            reply(c, hours_until_original=48),
        ):
            r = execute(c, raw)
            assert (
                r["issues"]
                and "not possible" in r["answer"]
                and "booked" not in r["answer"]
            )
        m = Mock()
        with pytest.raises(ValueError, match="Unknown visit"):
            build_proposal(c, m, 999, TARGET, CROSS_QUESTION).invoke({})
        m.with_structured_output.assert_not_called()
        m.with_structured_output.return_value.invoke.side_effect = TimeoutError
        assert build_proposal(c, m, 101, TARGET, CROSS_QUESTION).invoke({})[
            "issues"
        ] == ["TimeoutError"]
    finally:
        c.engine.dispose()


def test_chat_proposal_stops_after_check(tmp_path):
    from pet_health.demo import CatDemo

    c = CatDemo(tmp_path / "chat.sqlite")
    m = Mock()
    m.bind_tools.return_value.invoke.return_value = AIMessage(
        content="",
        tool_calls=[
            dict(
                name="propose_move",
                args={"visit_id": 101, "target": TARGET},
                id="check",
            )
        ],
    )
    m.with_structured_output.return_value.invoke.return_value = {
        "raw": AIMessage(content="invalid")
    }
    trace = []
    g = build(m, c, None, lambda _: pytest.fail(), trace, proposals=True)
    state = g.invoke({"messages": [HumanMessage(content=CROSS_QUESTION)]})
    assert "not possible" in state["messages"][-1].text
    assert trace[0]["tool"] == "propose_move"
    m.bind_tools.return_value.invoke.assert_called_once()
    c.engine.dispose()


def test_target_timezone():
    with pytest.raises(ValueError):
        utc_target("2026-12-21T08:00")
    assert utc_target("2026-12-21T09:00+01:00") == TARGET


def test_changed_notice(monkeypatch):
    from pet_health import clinic

    c = fixture(49, True)
    try:
        prior = reply(c)
        assert c.proposal(101, TARGET)["can_reschedule"]

        def approve(_):
            monkeypatch.setattr(clinic, "NOTICE", 72)
            return True

        assert c.change(101, 3, approve)["status"] == "changed_since_review"
        state = execute(c, prior)
        assert not state["facts"]["can_reschedule"]
        assert "mismatch:minimum_hours" in state["issues"]
        assert "minimum is 72 hours" in state["answer"]
        assert c.change(101, 3, lambda _: pytest.fail())["status"] == "blocked"
        assert c.visits()[0]["version"] == 1
    finally:
        c.engine.dispose()


def test_chat_does_not_publish_unchecked_combination(tmp_path):
    from pet_health.demo import CatDemo

    c = CatDemo(tmp_path / "chat.sqlite")
    m = Mock()
    m.bind_tools.return_value.invoke.side_effect = [
        AIMessage(
            content="",
            tool_calls=[
                dict(name=n, args={}, id=n) for n in ("list_visits", "available_slots")
            ],
        ),
        AIMessage(content="You can move it!"),
    ]
    g = build(m, c, None, lambda _: pytest.fail(), [], proposals=True)
    state = g.invoke({"messages": [HumanMessage(content=CROSS_QUESTION)]})
    assert "--proposal" in state["messages"][-1].text
    c.engine.dispose()


def test_cli_read_only(tmp_path, monkeypatch, capsys):
    from pet_health import cli

    monkeypatch.setattr(cli, "ROOT", tmp_path)
    monkeypatch.setattr(cli.sys, "argv", ["pet-health", "--proposal", "101", TARGET])
    m = Mock()
    m.with_structured_output.return_value.invoke.return_value = {
        "raw": AIMessage(content="no JSON")
    }
    monkeypatch.setattr(cli, "model", lambda _: m)
    monkeypatch.setattr(cli, "confirm", lambda _: pytest.fail())
    cli.main()
    printed = capsys.readouterr().out
    assert "36 hours" in printed and "not possible" in printed
    assert "no JSON" not in printed


@pytest.mark.parametrize("consent", [False, True])
def test_chat_write_requires_explicit_review(tmp_path, consent):
    from pet_health.demo import CatDemo

    c = CatDemo(tmp_path / "chat.sqlite")
    m = Mock()
    m.bind_tools.return_value.invoke.return_value = AIMessage(
        content="",
        tool_calls=[
            dict(name="reschedule", args=dict(visit_id=102, slot_id=3), id="write")
        ],
    )
    confirm = Mock(return_value=consent)
    trace = []
    g = build(m, c, None, confirm, trace, proposals=True)
    state = g.invoke(
        {
            "messages": [
                HumanMessage(content="Move Kleber's visit to Monday at 08:00 UTC.")
            ]
        }
    )
    confirm.assert_called_once()
    reviewed = confirm.call_args.args[0]
    assert reviewed["visit"]["id"] == 102 and reviewed["target"]["at"] == TARGET
    assert trace[0]["result"]["status"] == ("moved" if consent else "declined")
    assert ("Moved" in state["messages"][-1].text) == consent
    m.bind_tools.return_value.invoke.assert_called_once()
    c.engine.dispose()
