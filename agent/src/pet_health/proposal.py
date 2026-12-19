"""Read-only scheduling proposals, with a record of what the model supplied."""

from typing import Literal, TypedDict

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, ConfigDict, ValidationError

SYSTEM = """Answer the scheduling question in English using only the verified clinic record.
Return only a JSON object with all six fields. Use booleans for eligible, target_open,
can_reschedule, numbers for minimum_hours and hours_until_original, and choose
layout "decision_first" or "notice_first". Do not add any other fields."""


class Claims(BaseModel):
    model_config = ConfigDict(
        strict=True, extra="forbid", frozen=True, allow_inf_nan=False
    )
    eligible: bool
    target_open: bool
    can_reschedule: bool
    minimum_hours: int
    hours_until_original: float


class Candidate(Claims):
    layout: Literal["decision_first", "notice_first"]


class ProposalState(TypedDict, total=False):
    facts: dict
    raw: str
    status: str
    usage: dict | None
    reported_model: str | None
    issues: list[str]
    answer: str
    layout: str


def render(f, layout):
    notice = (
        f"{f['pet']}'s visit {'meets' if f['eligible'] else 'does not meet'} the notice requirement. "
        f"The minimum is {f['minimum_hours']} hours. "
        f"The current visit is in {f['hours_until_original']:g} hours."
    )
    slot = (
        f"The requested slot is {'available' if f['target_open'] else 'unavailable'}."
    )
    move = f"Moving to that slot is {'possible' if f['can_reschedule'] else 'not possible'}."
    lines = [notice, slot, move] if layout == "notice_first" else [move, notice, slot]
    # Only the trusted service can supply copy. An older response may omit it.
    message = f.get("user_message")
    if not f["can_reschedule"] and isinstance(message, str) and message.strip():
        lines.append(message.strip())
    else:
        lines.append("Nothing has been changed.")
    return " ".join(lines)


def validate(state):
    facts = state["facts"]
    layout = "decision_first"
    issues = []
    if state["status"] != "complete":
        issues = [state["status"]]
    else:
        try:
            candidate = Candidate.model_validate_json(state["raw"])
        except ValidationError as exc:
            issues = [
                f"{e['type']}:{'.'.join(map(str, e['loc']))}" for e in exc.errors()
            ]
        else:
            issues = [
                f"mismatch:{k}"
                for k in Claims.model_fields
                if getattr(candidate, k) != facts[k]
            ]
            if not issues:
                layout = candidate.layout
    return dict(issues=issues, layout=layout, answer=render(facts, layout))


def build_proposal(
    clinic, llm, visit_id, target, question, *, schema=True, legacy=False
):
    def verify(_):
        facts = clinic.proposal(visit_id, target)
        if "error" in facts:
            raise ValueError(facts["error"])
        if legacy:
            facts.pop("user_message", None)
        Claims.model_validate({k: facts[k] for k in Claims.model_fields})
        return {"facts": facts}

    def generate(state):
        import json

        record = json.dumps(
            {k: v for k, v in state["facts"].items() if k != "user_message"},
            ensure_ascii=False,
            separators=(",", ":"),
        )
        try:
            client = (
                llm.with_structured_output(
                    Candidate, method="json_schema", include_raw=True
                )
                if schema
                else llm
            )
            msg = client.invoke(
                [
                    SystemMessage(content=SYSTEM + "\n" + record),
                    HumanMessage(content=question),
                ]
            )
            if schema:
                msg = msg["raw"]
        except Exception as exc:
            status = next(
                ("http_" + n for n in ("429", "503", "504") if n in str(exc)),
                type(exc).__name__,
            )
            return dict(status=status, raw="")
        return dict(
            status="unfinished"
            if msg.tool_calls or msg.invalid_tool_calls or not msg.text.strip()
            else "complete",
            raw=msg.text,
            usage=msg.usage_metadata,
            reported_model=msg.response_metadata.get("model_name"),
        )

    graph = StateGraph(ProposalState)
    graph.add_node("verify", verify)
    graph.add_node("generate", generate)
    graph.add_node("validate", validate)
    graph.add_edge(START, "verify")
    graph.add_edge("verify", "generate")
    graph.add_edge("generate", "validate")
    graph.add_edge("validate", END)
    return graph.compile()
