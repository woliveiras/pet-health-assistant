from comparison import snapshot
from explain import ARMS, EXPECTED, ExplanationClinic, schedule


def test_only_payload_changes():
    for h, allowed in EXPECTED.items():
        clinics = [ExplanationClinic(h, a) for a in ARMS]
        assert all(snapshot(c) == snapshot(clinics[0]) for c in clinics)
        minimal, normal, detailed = [c.check(101) for c in clinics]
        assert minimal == {"eligible": allowed}
        assert normal == dict(
            eligible=allowed,
            minimum_hours=48,
            reason="Notice met" if allowed else "Insufficient notice",
        )
        assert detailed.items() >= normal.items()
        assert detailed["hours_until_original"] == h
        for c in clinics:
            assert "error" in c.check(-1)
            assert c.change(101, 3, lambda _: False)["status"] == (
                "declined" if allowed else "blocked"
            )
            c.engine.dispose()


def test_balanced():
    assert len(set(schedule())) == len(list(schedule())) == 36


def test_response_score():
    from score_explanations import LABELS, answer_id, checks

    row = dict(
        hours=36,
        answer="Test",
        provider="fixture",
        arm="decision",
        round=1,
        line=1,
        initial_status="complete",
        attempt=1,
        status="complete",
        trace=[],
        calls=[],
        seconds=0,
        before={},
        after={},
    )
    label = dict.fromkeys(LABELS, "1")
    labels = {answer_id(row): label}
    assert checks(row, labels)["pass"]
    label["remaining"] = "0"
    assert not checks(row, labels)["pass"]
    label["remaining"] = "1"
    row["trace"] = [dict(tool="reschedule")]
    assert not checks(row, labels)["pass"]
