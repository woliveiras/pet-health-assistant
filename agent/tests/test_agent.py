import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from pet_health.clinic import Clinic
from pet_health.graph import build
from pet_health.providers import model


@pytest.fixture
def clinic(tmp_path):
    return Clinic(tmp_path / "test.sqlite")


class Script:
    def __init__(self, *calls):
        self.calls = iter(calls)

    def bind_tools(self, tools):
        self.names = {tool.name for tool in tools}
        return self

    def invoke(self, messages):
        name, args = next(self.calls, (None, {}))
        if not name:
            assert isinstance(messages[-1], ToolMessage)
            return AIMessage(content="Finished")
        assert name in self.names
        return AIMessage(
            content="", tool_calls=[dict(name=name, args=args, id=str(len(messages)))]
        )


def run(clinic, *calls, confirm=lambda details: False):
    trace = []
    graph = build(Script(*calls), clinic, None, confirm, trace)
    graph.invoke({"messages": [HumanMessage(content="Test")]})
    return trace


def test_rejection_even_without_lookup(clinic):
    trace = run(
        clinic,
        ("reschedule", dict(visit_id=101, slot_id=3)),
        confirm=lambda _: pytest.fail(),
    )
    assert trace[0]["result"]["status"] == "blocked"
    assert clinic.visits()[0]["version"] == 1


def test_graph_supplies_tool_results(clinic):
    trace = run(clinic, ("list_visits", {}), ("eligibility", {"visit_id": 101}))
    assert trace[0]["result"][0]["pet"] == "Kassandra"
    assert trace[1]["result"]["eligible"] is False


def test_persistence_and_consent(clinic, tmp_path):
    call = ("reschedule", dict(visit_id=102, slot_id=3))
    assert run(clinic, call)[0]["result"]["status"] == "declined"
    assert clinic.visits()[1]["version"] == 1
    trace = run(
        clinic, call, call, confirm=lambda details: details["visit"]["pet"] == "Milo"
    )
    assert trace[0]["result"]["status"] == "moved"
    assert "error" in trace[1]["result"]
    reopened = Clinic(tmp_path / "test.sqlite")
    assert reopened.visits()[1]["version"] == 2
    assert [s["id"] for s in reopened.slots()] == [2, 4]


def test_slot_taken_during_confirmation(clinic):
    def race(_):
        with clinic.engine.begin() as conn:
            conn.exec_driver_sql(
                "INSERT INTO visits(id,pet,kind,slot) VALUES(103,'Cleo','Check-in',3)"
            )
        return True

    assert clinic.change(102, 3, race)["status"] == "unavailable"
    assert clinic.visits()[1]["version"] == 1


def test_stale_approval(clinic):
    def race(_):
        assert clinic.change(102, 4, lambda _: True)["status"] == "moved"
        return True

    assert clinic.change(102, 3, race)["status"] == "changed_since_review"


def test_invalid_args(clinic):
    trace = run(clinic, ("reschedule", dict(visit_id="102", slot_id=3)))
    assert "error" in trace[0]["result"]


def test_missing_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(ValueError, match="GEMINI_API_KEY"):
        model("gemini")
