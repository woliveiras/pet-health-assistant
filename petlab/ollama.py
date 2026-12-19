"""Small local inference adapter shared by experiments."""
import json
from urllib.request import Request, urlopen


def request(port, endpoint, body=None):
    data = None if body is None else json.dumps(body).encode()
    req = Request(f"http://127.0.0.1:{port}/api/{endpoint}", data, {"Content-Type": "application/json"})
    with urlopen(req, timeout=300) as response:
        return json.load(response)


class Ollama:
    def __init__(self, model, port=11434, think=None):
        self.port = port
        self.think = think
        models = request(port, "tags")["models"]
        self.model = next((m for m in models if m["name"] == model), None)
        if not self.model:
            raise ValueError(f"Local model unavailable: {model}")
        self.version = request(port, "version")["version"]

    def generate(self, messages, schema, options):
        payload = {
            "model": self.model["name"], "messages": messages,
            "stream": False, "format": schema, "options": options,
        }
        if self.think is not None:
            payload["think"] = self.think
        return request(self.port, "chat", payload)
