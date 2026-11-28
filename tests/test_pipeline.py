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


def test_gemini_models_use_their_own_provider(monkeypatch):
    from app import llm
    monkeypatch.setattr(config, "GEMINI_API_KEY", "g-key")
    monkeypatch.setattr(config, "LLM_BASE_URL", "https://groq.example/v1")
    monkeypatch.setattr(config, "LLM_API_KEY", "q-key")
    assert llm.provider("gemini-2.5-flash") == (config.GEMINI_BASE_URL, "g-key")
    assert llm.provider("models/gemini-2.5-pro")[1] == "g-key"
    assert llm.provider("qwen/qwen3.8-27b") == ("https://groq.example/v1", "q-key")
    assert llm.provider(None)[1] == "q-key"
    monkeypatch.setattr(config, "GEMINI_API_KEY", "")
    try:
        llm.provider("gemini-2.5-flash")
        assert False, "expected LLMError"
    except LLMError as exc:
        assert "GEMINI_API_KEY" in str(exc)


def test_gemini_gets_room_for_hidden_thinking(monkeypatch):
    from app import llm
    monkeypatch.setattr(config, "MAX_TOKENS", 700)
    monkeypatch.setattr(config, "GEMINI_THINKING_TOKENS", 2048)
    assert llm.token_limit("gemini-flash-lite-latest") == 2748
    assert llm.token_limit("openai/gpt-oss-120b") == 700


def test_cut_off_answers_are_marked(monkeypatch):
    from types import SimpleNamespace as NS
    from app import llm

    def chunk(text, finish=None):
        return NS(choices=[NS(delta=NS(content=text), finish_reason=finish)])

    class Stream:
        def __init__(self):
            self.items = [chunk("Mee refund"), chunk(" 5-7 days", "length")]

        def __aiter__(self):
            return self

        async def __anext__(self):
            if not self.items:
                raise StopAsyncIteration
            return self.items.pop(0)

    async def create(**kw):
        return Stream()

    fake = NS(chat=NS(completions=NS(create=create)))
    monkeypatch.setattr(config, "DEMO_MODE", False)
    monkeypatch.setattr(llm, "get_client", lambda model=None: fake)

    async def collect():
        return "".join([p async for p in llm.stream_chat([{"role": "user", "content": "x"}], "m")])
    assert run(collect()).endswith(llm.TRUNCATED)
