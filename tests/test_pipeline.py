"""The shared pipeline: retrieval + the Telugu-script pivot, with a fake model."""

import asyncio
import json
import os

os.environ["DEMO_MODE"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from app import config, pipeline  # noqa: E402
from app.llm import LLMError  # noqa: E402
from app.main import app  # noqa: E402


def fake_model(calls, fail_native=False):
    """Stands in for stream_chat: records which mode was asked for, by the system prompt."""
    async def stream_chat(messages, model=None):
        system = messages[0]["content"]
        mode = "native" if "Transliterate" in system else "translate"
        calls.append((mode, system))
        if mode == "native":
            if fail_native:
                raise LLMError("quota used up")
            yield "నా ఆర్డర్ ఇంకా రాలేదు\n— My order hasn't come yet."
        else:
            yield "My order hasn't come yet."
    return stream_chat


def run(coro):
    return asyncio.run(coro)


def live(monkeypatch, calls, **kw):
    monkeypatch.setattr(config, "DEMO_MODE", False)
    monkeypatch.setattr(config, "TRANSLATE_PIVOT", True)
    monkeypatch.setattr(pipeline, "stream_chat", fake_model(calls, **kw))


def test_pivot_runs_first_and_feeds_the_translation(monkeypatch):
    calls = []
    live(monkeypatch, calls)
    prep = run(pipeline.prepare("translate", "naa order inka raledu"))
    assert [c[0] for c in calls] == ["native"]                    # only the pivot is called here
    assert prep.telugu_script == "నా ఆర్డర్ ఇంకా రాలేదు"         # first line only, no "— English"
    assert "నా ఆర్డర్ ఇంకా రాలేదు" in prep.messages[0]["content"]  # given to the translation prompt


def test_no_pivot_for_telugu_script_or_other_modes(monkeypatch):
    calls = []
    live(monkeypatch, calls)
    assert run(pipeline.prepare("translate", "నా ఆర్డర్ ఇంకా రాలేదు")).telugu_script is None
    assert run(pipeline.prepare("explain", "naa order inka raledu")).telugu_script is None
    assert calls == []


def test_no_pivot_when_switched_off_or_in_demo_mode(monkeypatch):
    calls = []
    live(monkeypatch, calls)
    monkeypatch.setattr(config, "TRANSLATE_PIVOT", False)
    assert run(pipeline.prepare("translate", "naa order inka raledu")).telugu_script is None
    monkeypatch.setattr(config, "TRANSLATE_PIVOT", True)
    monkeypatch.setattr(config, "DEMO_MODE", True)
    assert run(pipeline.prepare("translate", "naa order inka raledu")).telugu_script is None
    assert calls == []


def test_pivot_failure_falls_back_to_direct_translation(monkeypatch):
    calls = []
    live(monkeypatch, calls, fail_native=True)
    prep = run(pipeline.prepare("translate", "naa order inka raledu"))
    assert prep.telugu_script is None and prep.pivot_error == "quota used up"
    assert "Telugu script (auto-generated" not in prep.messages[0]["content"]
    assert prep.messages[-1]["content"] == "naa order inka raledu"


def test_stream_sends_script_in_meta(monkeypatch):
    calls = []
    live(monkeypatch, calls)
    monkeypatch.setattr("app.main.stream_chat", fake_model(calls))
    monkeypatch.setattr("app.main.safe_detect", _fake_detect)
    monkeypatch.setattr(config, "RATE_LIMIT_ENABLED", False)
    r = TestClient(app).post("/api/translate/stream", json={"text": "naa order inka raledu"})
    meta = json.loads(r.text.split("\n\n")[0].split("data: ", 1)[1])
    assert meta["telugu_script"] == "నా ఆర్డర్ ఇంకా రాలేదు"
    assert [c[0] for c in calls] == ["native", "translate"]      # pivot, then the streamed answer
    assert "My order hasn't come yet." in r.text


async def _fake_detect(text):
    return {"label": "Telglish", "is_telugu": True}
