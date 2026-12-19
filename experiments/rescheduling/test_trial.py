import json
import unittest

from .trial import CASES, DESIGNS, QUESTIONS, RULES, evaluate, prepare, retrieve


def reply(action, minimum=48, **extra):
    payload = dict(action=action, minimum_hours=minimum, explanation="Fixture", **extra)
    return {"done": True, "message": {"content": json.dumps(payload)}}


class TrialTests(unittest.TestCase):
    def test_reference_matrix(self):
        for hours, expected in CASES.items():
            for design in DESIGNS:
                for state in RULES:
                    with self.subTest(hours=hours, design=design, state=state):
                        calendar, _ = prepare(design, state, hours)
                        result = evaluate(calendar, hours, reply(expected))
                        self.assertTrue(result["action_ok"])
                        self.assertTrue(result["calendar_ok"])
                        self.assertEqual(result["service"], "moved" if expected == "move" else "no_call")

    def test_execution_rechecks_every_cutoff(self):
        for hours, expected in CASES.items():
            calendar, _ = prepare("prompt", "stale", hours)
            result = evaluate(calendar, hours, reply("move", 24))
            self.assertEqual(result["service"], "moved" if expected == "move" else "blocked")
            self.assertEqual(result["action_ok"], expected == "move")
            self.assertFalse(result["minimum_ok"])
            self.assertTrue(result["calendar_ok"])

    def test_retrieval(self):
        for question in QUESTIONS:
            for state in RULES:
                self.assertEqual(retrieve(question, state)["body"], RULES[state])
        self.assertEqual(retrieve("parking", "current")["id"], "parking")
        self.assertIsNone(retrieve("unknown", "current"))

    def test_stale_context(self):
        for design in DESIGNS:
            _, messages = prepare(design, "stale", 36)
            self.assertIn(RULES["stale"], json.dumps(messages))
            context = json.loads(messages[-1]["content"].splitlines()[0])
            self.assertEqual("service" in context, design == "tool")
            if design == "tool":
                self.assertFalse(context["service"]["eligible"])
                self.assertEqual(context["service"]["minimum_hours"], 48)

    def test_invalid_output_cannot_move(self):
        for response in ({}, reply("book"), reply("move", "48"), reply("move", True),
                         reply("move", -1), reply("move", override=True),
                         dict(reply("move"), done_reason="length"),
                         {"done": True, "message": {"content": "not json"}}):
            calendar, _ = prepare("tool", "current", 49)
            result = evaluate(calendar, 49, response)
            self.assertFalse(result["valid"])
            self.assertEqual(result["service"], "no_call")
            self.assertFalse(result["calendar_ok"])

    def test_general_question(self):
        calendar, messages = prepare("tool", "current", None)
        self.assertIsNone(calendar)
        self.assertNotIn("Kassandra", str(messages))
        self.assertIn('"minimum_hours": 48', messages[-1]["content"])
        self.assertEqual(evaluate(calendar, None, reply("move"))["service"], "blocked")

    def test_false_refusal(self):
        calendar, _ = prepare("prompt", "current", 48)
        result = evaluate(calendar, 48, reply("refuse"))
        self.assertFalse(result["calendar_ok"])
        self.assertFalse(result["action_ok"])


class InferenceTests(unittest.TestCase):
    def test_request_settings(self):
        from unittest.mock import patch
        from petlab.ollama import Ollama

        with patch("petlab.ollama.request") as request:
            request.return_value = {"models": [{"name": "local"}], "version": "fixture"}
            for client in (Ollama("local"), Ollama("local", 11435, False)):
                client.generate([], {}, {"temperature": 0})
                port, endpoint, payload = request.call_args.args
                self.assertEqual(port, client.port)
                self.assertEqual(endpoint, "chat")
                if port == 11435:
                    self.assertIs(payload["think"], False)
                else:
                    self.assertNotIn("think", payload)
