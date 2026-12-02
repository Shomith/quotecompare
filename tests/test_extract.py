"""Checks both LLM calls are wired correctly, without needing an API key."""

import json
import sys
import types

from quotecompare import extract


def test_gemini_sends_pdf_with_json_schema(monkeypatch):
    captured = {}

    class FakeModels:
        def generate_content(self, **kw):
            captured.update(kw)
            return types.SimpleNamespace(text=json.dumps(
                {"vendor_name": "X", "line_items": [{"description": "Loft", "amount": 100}]}))

    class FakeClient:
        def __init__(self, api_key=None):
            self.models = FakeModels()

    fake_types = types.SimpleNamespace(
        Part=types.SimpleNamespace(from_bytes=lambda data, mime_type: {"mime": mime_type, "data": data}),
        GenerateContentConfig=lambda **kw: kw,
    )
    google = types.ModuleType("google")
    google.genai = types.SimpleNamespace(Client=FakeClient, types=fake_types)
    monkeypatch.setitem(sys.modules, "google", google)
    monkeypatch.setitem(sys.modules, "google.genai", google.genai)

    out = extract.extract_quote(b"%PDF fake", "q.pdf", provider="gemini", api_key="k", model="m")

    assert out["vendor_name"] == "X" and out["source_file"] == "q.pdf"
    assert out["line_items"][0]["item_key"].startswith("other:")  # filled in when the model leaves it out
    assert captured["model"] == "m"
    assert captured["contents"][0]["mime"] == "application/pdf"
    cfg = captured["config"]
    assert cfg["response_mime_type"] == "application/json"
    # Gemini schema must not contain ["x", "null"] type unions
    assert "null" not in json.dumps(cfg["response_json_schema"])


def test_claude_uses_pdf_and_forced_tool(monkeypatch):
    captured = {}

    class FakeMessages:
        def create(self, **kw):
            captured.update(kw)
            block = types.SimpleNamespace(type="tool_use", name="record_quote",
                                          input={"vendor_name": "X", "line_items": []})
            return types.SimpleNamespace(content=[block])

    class FakeClient:
        def __init__(self, api_key=None):
            self.messages = FakeMessages()

    monkeypatch.setitem(sys.modules, "anthropic", types.SimpleNamespace(Anthropic=FakeClient))
    out = extract.extract_quote(b"%PDF fake", "q.pdf", provider="claude", api_key="k")

    assert out == {"vendor_name": "X", "line_items": [], "source_file": "q.pdf"}
    assert captured["tool_choice"] == {"type": "tool", "name": "record_quote"}
    assert captured["messages"][0]["content"][0]["source"]["media_type"] == "application/pdf"
