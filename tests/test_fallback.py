"""Gemini is the default model; when it fails, GPT-OSS answers instead (app/llm.py)."""

import asyncio
import os
from datetime import datetime

os.environ["DEMO_MODE"] = "1"  # must be set before the app is imported

import pytest  # noqa: E402

from app import config, llm, summarize as summarize_module  # noqa: E402
from app.llm import LLMError  # noqa: E402
from app.summarize import ChatLine  # noqa: E402

GEMINI, GPT = "gemini-flash-lite-latest", "openai/gpt-oss-120b"
DAILY = "Daily limit of the free API tier is used up."


@pytest.fixture
def live(monkeypatch):
    """Pretend real API calls are possible, with GPT-OSS as the fallback."""
    monkeypatch.setattr(config, "DEMO_MODE", False)
    monkeypatch.setattr(config, "LLM_API_KEY", "test-key")
    monkeypatch.setattr(config, "FALLBACK_MODEL", GPT)
    return monkeypatch


def fake_stream(fail_with=None, fail_after=0):
    calls = []

    async def stream_one(messages, model):
        calls.append(model)
        if model == GEMINI and fail_with:
            for i in range(fail_after):
                yield f"g{i} "
            raise LLMError(fail_with)
        yield f"answer from {model}"
    return stream_one, calls


def collect(model, **kw):
    async def run():
        return "".join([p async for p in llm.stream_chat([{"role": "user", "content": "hi"}], model, **kw)])
    return asyncio.run(run())


def test_gemini_daily_limit_falls_back_to_gpt_oss(live):
    stream_one, calls = fake_stream(fail_with=DAILY)
    live.setattr(llm, "_stream_one", stream_one)
    assert collect(GEMINI) == f"answer from {GPT}"
    assert calls == [GEMINI, GPT]


def test_no_fallback_once_the_answer_has_started(live):
    stream_one, calls = fake_stream(fail_with="Rate limit hit", fail_after=2)
    live.setattr(llm, "_stream_one", stream_one)
    with pytest.raises(LLMError):
        collect(GEMINI)
    assert calls == [GEMINI]                     # half an answer + another model's answer would be garbled


@pytest.mark.parametrize("reason", ["Invalid API key. Check ...", "Model returned invalid JSON"])
def test_no_fallback_for_errors_another_model_would_also_hit(live, reason):
    stream_one, calls = fake_stream(fail_with=reason)
    live.setattr(llm, "_stream_one", stream_one)
    with pytest.raises(LLMError):
        collect(GEMINI)
    assert calls == [GEMINI]


def test_fallback_can_be_turned_off(live):
    stream_one, calls = fake_stream(fail_with=DAILY)
    live.setattr(llm, "_stream_one", stream_one)
    with pytest.raises(LLMError):
        collect(GEMINI, fallback=False)
    live.setattr(config, "FALLBACK_MODEL", "")    # what the evaluation scripts do
    with pytest.raises(LLMError):
        collect(GEMINI)


def test_gpt_oss_has_no_fallback(live):
    assert llm.fallback_for(GPT) is None
    assert llm.fallback_for(GEMINI) == GPT


def test_json_calls_fall_back_too(live):
    calls = []

    async def json_one(messages, model, max_tokens):
        calls.append(model)
        if model == GEMINI:
            raise LLMError(DAILY)
        return {"by": model}
    live.setattr(llm, "_json_one", json_one)
    assert asyncio.run(llm.complete_json([{"role": "user", "content": "x"}], GEMINI)) == {"by": GPT}


def test_summary_is_redone_on_the_fallback_model(live):
    calls = []

    async def fake_json(messages, model=None, max_tokens=None, fallback=True):
        assert fallback is False                  # summarize() handles the fallback itself
        calls.append(model)
        if model == GEMINI:
            raise LLMError(DAILY)
        return {"overview": "ok", "important": []}
    live.setattr(summarize_module, "complete_json", fake_json)
    lines = [ChatLine("m1", datetime(2026, 11, 27, 9, 0), "Ravi", "repu lab cancel")]
    result = asyncio.run(summarize_module.summarize(lines, model=GEMINI))
    assert result["model"] == GPT and result["overview"] == "ok"
    assert calls == [GEMINI, GPT]
