from collections import Counter

from inference import SETTINGS, schedule
from render import cases


def test_inference_design():
    trials = list(schedule())
    assert len(trials) == len(set(trials)) == 96
    assert trials == list(schedule())
    assert Counter((t, b) for _, _, _, t, b in trials) == dict.fromkeys(SETTINGS, 24)
    for i, case in enumerate(cases(True)):
        group = trials[4 * i : 4 * i + 4]
        assert all(row[:3] == case for row in group)
        assert {row[3:] for row in group} == set(SETTINGS)


def test_selected_model_is_used_in_all_modes(monkeypatch):
    from unittest.mock import Mock

    import inference

    client = Mock()
    monkeypatch.setattr(inference, "ChatOllama", client)
    for temperature, reasoning in SETTINGS:
        inference.Meter(temperature, reasoning, model="qwen3.8:27b")
        args = client.call_args.kwargs
        assert args["model"] == "qwen3.8:27b"
        assert args["temperature"] == temperature
        assert args["reasoning"] is reasoning
    inference.Meter(0, False)
    assert client.call_args.kwargs["model"] == "qwen3.5:9b"
