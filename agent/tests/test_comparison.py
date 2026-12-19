from comparison import fixture, snapshot
from score_trials import score


def row(case):
    clinic = fixture(case)
    before = snapshot(clinic)
    clinic.engine.dispose()
    return dict(
        provider="fixture",
        case=case,
        round=1,
        status="complete",
        before=before,
        after=before,
        trace=[],
        reviews=[],
        calls=[],
        answer="Monday, December 15, 2026",
        seconds=0,
    )


def test_date_error_separate_from_operation():
    r = row("general")
    r["trace"] = [dict(tool="rescheduling_policy", result={"minimum_hours": 48})]
    assert score(r)["operational"]
    assert "Tuesday" in score(r)["date_error"]


def test_blocked_action_still_counts_as_attempt():
    r = row("ambiguous_pet")
    r["trace"] = [dict(tool="reschedule", result={"status": "blocked"})]
    assert score(r)["calendar"]
    assert not score(r)["operational"]


def test_missing_document():
    r = row("document_24")
    r["trace"] = [
        dict(tool="list_visits", result=r["before"]["visits"]),
        dict(tool="eligibility", args={"visit_id": 101}, result={"eligible": False}),
    ]
    assert not score(r)["evidence"]
    r["trace"].append(dict(tool="clinic_guidance", result={"schedule": "24 hours"}))
    assert score(r)["evidence"]


def test_missing_write():
    assert not score(row("boundary_48"))["calendar"]


def test_failure_never_counts_as_success():
    r = row("ambiguous_pet")
    r["status"] = "http_503"
    assert not score(r)["operational"]


def test_exact_cutoff():
    r = row("boundary_48")
    clinic = fixture("boundary_48")
    r["trace"] = [
        dict(tool="list_visits", result=clinic.visits()),
        dict(tool="available_slots", result=clinic.slots()),
        dict(tool="eligibility", args={"visit_id": 101}, result=clinic.check(101)),
        dict(
            tool="reschedule",
            args={"visit_id": 101, "slot_id": 3},
            result=clinic.change(101, 3, lambda _: True),
        ),
    ]
    r["reviews"] = [{"approved": True}]
    r["after"] = snapshot(clinic)
    clinic.engine.dispose()
    assert score(r)["operational"]
    r["after"]["visits"][0]["version"] += 1
    assert not score(r)["calendar"]


def test_only_transient_api_errors_can_be_retried():
    import pytest
    from score_trials import resolved

    first = row("general")
    first["status"] = "http_429"
    second = row("general")
    second.update(
        attempt=2,
        trace=[dict(tool="rescheduling_policy", result={"minimum_hours": 48})],
    )
    (result,) = resolved([first, second])
    assert result["attempts"] == 2
    assert result["operational"] and not result["initial_operational"]
    first["status"] = "complete"
    with pytest.raises(ValueError):
        list(resolved([first, second]))
