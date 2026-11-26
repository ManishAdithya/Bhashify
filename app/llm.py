"""
The LLM layer: the only file that talks to the model provider.

Keeping this in one place means the rest of the app doesn't care whether we
use Groq, OpenRouter, Ollama, or the offline demo model.

Key idea — STREAMING:
  Without streaming, the server waits until the model has written the WHOLE
  answer (maybe 3 seconds) and then sends it. With `stream=True` the provider
  sends back small chunks ("tokens") the moment they're generated, so the user
  sees text appear after ~0.2 s. Same total time, MUCH better experience.
"""

from __future__ import annotations

import asyncio
import json
import random
import re
from collections.abc import AsyncIterator

from . import config


class LLMError(Exception):
    pass


# ---------------------------------------------------------------- real client
_clients: dict[int, object] = {}


def get_client():
    """Return an OpenAI-compatible async client, reused across requests.

    Reusing one client keeps network connections open (faster). An async client
    is tied to the event loop it was first used on, so we keep one per loop —
    otherwise tests/scripts that create new loops fail with "Event loop is closed".
    """
    loop_id = id(asyncio.get_running_loop())
    if loop_id not in _clients:
        from openai import AsyncOpenAI

        _clients[loop_id] = AsyncOpenAI(base_url=config.LLM_BASE_URL, api_key=config.LLM_API_KEY)
    return _clients[loop_id]


def _extra_args(model: str) -> dict:
    """Provider-specific options. Only reasoning models understand reasoning_effort."""
    if "gpt-oss" in model and config.REASONING_EFFORT:
        return {"extra_body": {"reasoning_effort": config.REASONING_EFFORT}}
    return {}


async def stream_chat(messages: list[dict], model: str | None = None) -> AsyncIterator[str]:
    """Yield the model's answer piece by piece (token by token)."""
    if config.DEMO_MODE:
        async for piece in _demo_stream(messages):
            yield piece
        return

    try:
        model = model or config.DEFAULT_MODEL
        stream = await get_client().chat.completions.create(
            model=model,
            messages=messages,
            temperature=config.TEMPERATURE,
            max_tokens=config.MAX_TOKENS,
            stream=True,
            **_extra_args(model),
        )
        async for chunk in stream:
            # Each chunk carries a tiny "delta" of new text (often one token).
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta
    except Exception as exc:  # network errors, bad key, unknown model, rate limits ...
        raise LLMError(_friendly_error(exc)) from exc


async def complete_json(messages: list[dict], model: str | None = None, max_tokens: int | None = None) -> dict:
    """Non-streaming call that asks the model for a JSON object."""
    if config.DEMO_MODE:
        return _demo_analysis(messages[-1]["content"])

    try:
        model = model or config.DEFAULT_MODEL
        resp = await get_client().chat.completions.create(
            model=model,
            messages=messages,
            temperature=0.1,
            max_tokens=max_tokens or config.MAX_TOKENS,
            # "JSON mode": the provider guarantees syntactically valid JSON.
            response_format={"type": "json_object"},
            **_extra_args(model),
        )
    except Exception as exc:
        raise LLMError(_friendly_error(exc)) from exc

    raw = resp.choices[0].message.content or "{}"
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise LLMError(f"Model returned invalid JSON: {raw[:200]}") from exc


def _friendly_error(exc: Exception) -> str:
    name = type(exc).__name__
    msg = str(exc)
    if "AuthenticationError" in name or "401" in msg:
        return "Invalid API key. Check LLM_API_KEY / GROQ_API_KEY in your .env file."
    if ("RateLimit" in name or "429" in msg) and ("per day" in msg or "TPD" in msg or "RPD" in msg):
        return "Daily limit of the free API tier is used up. It refills gradually over the day; please try again later."
    if "RateLimit" in name or "429" in msg:
        return "Rate limit hit on the free tier. Wait a few seconds and try again."
    if "NotFound" in name or "model_not_found" in msg or "decommissioned" in msg:
        return "That model isn't available any more. Pick another model or update LLM_MODELS."
    if "Connection" in name:
        return "Could not reach the LLM provider. Check your internet / LLM_BASE_URL."
    return f"{name}: {msg[:300]}"


# ---------------------------------------------------------------- demo mode
# A tiny dictionary so demo mode produces *something* sensible offline. This is
# ONLY used when there is no API key; the real app never relies on word lists.
DEMO_GLOSSARY = {
    "nenu": "I", "nuvvu": "you", "meeru": "you (respectful)", "ekkada": "where",
    "unnaru": "are", "unnav": "are", "ela": "how", "enti": "what", "ledu": "not there",
    "raledu": "didn't come", "inka": "still", "ninna": "yesterday", "repu": "tomorrow",
    "chesanu": "did", "kani": "but", "kavali": "want", "naaku": "to me", "naku": "to me",
    "baagundi": "is good", "bagundi": "is good", "chala": "very", "andi": "(polite)",
    "vachindi": "came", "undi": "is", "cheppu": "tell", "ippudu": "now", "vastanu": "will come",
}
_WORD = re.compile(r"[a-zA-Z]+")


async def _demo_stream(messages: list[dict]) -> AsyncIterator[str]:
    text = messages[-1]["content"]
    gloss = " ".join(DEMO_GLOSSARY.get(t, t) for t in (w.lower() for w in _WORD.findall(text)))
    answer = (
        f"⚠️ **Demo mode** (no API key set) — this is a fake offline response.\n\n"
        f"Rough word-by-word gloss: _{gloss or text}_\n\n"
        f"Add a free Groq API key to `.env` to get real Llama translations."
    )
    # Emit word-by-word with a small delay so streaming is visible in the UI.
    for word in answer.split(" "):
        await asyncio.sleep(random.uniform(0.01, 0.04))
        yield word + " "


def _demo_analysis(text: str) -> dict:
    lowered = text.lower()
    intent = "other"
    for key, words in {
        "refund": ["refund", "money back", "dabbulu"],
        "order_status": ["order", "delivery", "raledu"],
        "payment_issue": ["payment", "upi", "debited", "cut"],
        "cancellation": ["cancel"],
        "greeting": ["hi", "hello", "namaskaram"],
    }.items():
        if any(w in lowered for w in words):
            intent = key
            break
    negative = any(w in lowered for w in ["worst", "bad", "late", "raledu", "ledu", "angry"])
    return {
        "is_telugu": True,
        "is_code_mixed": any(w in lowered for w in ["order", "refund", "payment", "delivery"]),
        "dialect": "unknown",
        "english_translation": "(demo mode — add an API key for a real translation)",
        "intent": intent,
        "sentiment": "negative" if negative else "neutral",
        "urgency": "high" if "urgent" in lowered or "asap" in lowered else "medium",
        "entities": [],
        "suggested_reply": "(demo mode)",
        "_demo": True,
    }
