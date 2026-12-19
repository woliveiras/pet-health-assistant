"""Exercise real retrieval through LangGraph without live chat providers."""

import os
import sys
from unittest.mock import Mock

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from pet_health import knowledge
from pet_health.cli import main
from pet_health.clinic import Clinic
from pet_health.graph import build

BACKENDS = ["sqlite"]
if os.getenv("PET_TEST_CHROMA") == "1":
    BACKENDS.append("chroma")


@pytest.fixture(scope="module", params=BACKENDS)
def store(request, tmp_path_factory):
    return knowledge.repository(tmp_path_factory.mktemp("guidance"), request.param)


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("What should I bring for check-in?", "arrival"),
        ("How do I get a signed copy of a vaccination record?", "records"),
        ("Who handles rescheduling exceptions?", "schedule"),
    ],
)
def test_guidance_through_graph(store, question, expected):
    llm = Mock()
    llm.bind_tools.return_value.invoke.side_effect = [
        AIMessage(
            content="",
            tool_calls=[
                dict(name="clinic_guidance", args={"question": question}, id="lookup")
            ],
        ),
        AIMessage(content="Your appointment has been moved."),
    ]
    clinic = Clinic(":memory:")
    before = clinic.visits()
    trace = []
    graph = build(
        llm,
        clinic,
        store,
        lambda _: pytest.fail("Unexpected approval"),
        trace,
        proposals=True,
    )
    state = graph.invoke({"messages": [HumanMessage(content=question)]})
    results = trace[0]["result"]
    assert 1 <= len(results) <= 2
    assert results[expected] == knowledge.DOCUMENTS[expected]
    answer = state["messages"][-1].text
    assert results[expected] in answer
    assert "has been moved" not in answer
    assert clinic.visits() == before


def test_default_is_local_and_treats_search_as_text(tmp_path, monkeypatch):
    monkeypatch.setattr(knowledge, "find_spec", lambda _: pytest.fail("Checked Chroma"))
    default = knowledge.repository(tmp_path)
    assert isinstance(default, knowledge.SQLiteKnowledgeRepository)
    assert default.search("   ") == {}
    assert default.search("xyzzy") == {}
    assert default.search('") OR ( * : NOT') == {}
    assert "schedule" in default.search("RESCHEDULE")
    assert "records" in default.search('vaccination " OR *')
    assert not list(tmp_path.iterdir())


def test_missing_chroma_never_switches_backends(tmp_path, monkeypatch):
    monkeypatch.setattr(knowledge, "find_spec", lambda _: None)
    with pytest.raises(RuntimeError, match="make setup-retrieval"):
        knowledge.repository(tmp_path, "chroma")
    with pytest.raises(ValueError, match="Unknown knowledge backend"):
        knowledge.repository(tmp_path, "other")


def test_cli_default_and_explicit_selection(monkeypatch, tmp_path):
    from pet_health import cli

    monkeypatch.setattr(cli, "ROOT", tmp_path)
    monkeypatch.setattr(cli, "model", Mock())
    monkeypatch.setattr(cli, "CatDemo", Mock())
    monkeypatch.setattr(cli, "repository", Mock())
    monkeypatch.setattr(cli, "build", Mock())
    monkeypatch.setattr("builtins.input", lambda _: "/exit")
    for args, expected in [([], "sqlite"), (["--knowledge", "chroma"], "chroma")]:
        monkeypatch.setattr(sys, "argv", ["pet-health", *args])
        main()
        cli.repository.assert_called_with(tmp_path / ".data", expected)


@pytest.mark.skipif("chroma" not in BACKENDS, reason="requires the retrieval extra")
def test_chroma_keeps_historical_document_variant(tmp_path):
    repo = knowledge.repository(tmp_path, "chroma")
    variant = "Rescheduling exceptions go to reception. Give 24 hours of notice."
    repo.collection.update(ids=["schedule"], documents=[variant])
    reopened = knowledge.repository(tmp_path, "chroma")
    assert reopened.search("rescheduling exceptions")["schedule"] == variant
    assert (
        "24 hours"
        not in knowledge.repository(tmp_path).search("reschedule")["schedule"]
    )
