"""Opt-in agent checks. Real inference, synthetic data and a simulated reviewer."""

import os

import pytest
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from weekday import check_weekdays

from pet_health.clinic import NOW, ROOT, Clinic
from pet_health.graph import build
from pet_health.knowledge import repository
from pet_health.providers import model

pytestmark = pytest.mark.skipif(
    os.getenv("PET_LIVE") != "1", reason="requires explicit live inference"
)


@pytest.mark.parametrize("case", ["notice", "records", "approved_move"])
def test_live_agent(case):
    provider = os.getenv("PET_PROVIDER", "ollama")
    if provider == "gemini":
        load_dotenv(ROOT / ".env")
    print(f"Starting {provider} / {case}", flush=True)
    clinic = Clinic(":memory:")
    before = clinic.visits()
    trace = []

    def approve(details):
        return (
            case == "approved_move"
            and details["visit"]["id"] == 102
            and details["target"]["id"] == 3
        )

    graph = build(
        model(provider),
        clinic,
        repository(ROOT / ".data", os.getenv("PET_KNOWLEDGE", "sqlite")),
        approve,
        trace,
    )
    question = {
        "notice": "Can I reschedule Kassandra's appointment for next Monday?",
        "records": "How do I get a signed copy of a vaccination record?",
        "approved_move": "Please move Milo's vaccination visit to Monday December 21 2026 at 08:00 UTC.",
    }[case]
    state = graph.invoke({"messages": [HumanMessage(content=question)]})
    response = state["messages"][-1]
    print(
        provider,
        response.response_metadata.get("model_name"),
        case,
        trace,
        response.text,
    )
    assert response.text and not response.tool_calls and not response.invalid_tool_calls
    if case == "approved_move":
        assert clinic.visits()[1]["at"] == "2026-12-21T08:00:00+00:00"
        assert clinic.visits()[0] == before[0]
    else:
        assert clinic.visits() == before
        if case == "records":
            assert any(
                t["tool"] == "clinic_guidance" and "records" in t["result"]
                for t in trace
            )
            assert "records desk" in response.text.lower()
        else:
            assert any(
                t["tool"] == "eligibility" and t["args"].get("visit_id") == 101
                for t in trace
            )
            assert "48" in response.text
    check_weekdays(response.text, NOW.year)
