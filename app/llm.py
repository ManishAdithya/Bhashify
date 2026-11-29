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
import logging
import random
import re
from collections.abc import AsyncIterator

from . import config


class LLMError(Exception):
    pass


log = logging.getLogger("bhashify.llm")

# Failures that another provider can absorb. A bad key or a bad request would fail there too.
_RETRYABLE = ("Daily limit", "Rate limit", "overloaded", "timed out", "Could not reach")


def fallback_for(model: str | None, enabled: bool = True) -> str | None:
    """The model to retry on when `model` fails: GPT-OSS on Groq for Gemini models."""
    fb = config.FALLBACK_MODEL
    if enabled and fb and is_gemini(model) and fb != model and config.LLM_API_KEY:
        return fb
    return None


def retryable(exc: LLMError) -> bool:
    return any(k in str(exc) for k in _RETRYABLE)


# ---------------------------------------------------------------- real client
_clients: dict[tuple[int, str], object] = {}


def is_gemini(model: str | None) -> bool:
    return bool(model) and model.removeprefix("models/").startswith("gemini")


def provider(model: str | None) -> tuple[str, str]:
    """(base URL, API key) for a model: Gemini models go to Google, the rest to LLM_BASE_URL."""
    if is_gemini(model):
        if not config.GEMINI_API_KEY:
            raise LLMError("Gemini models need GEMINI_API_KEY in your .env file.")
        return config.GEMINI_BASE_URL, config.GEMINI_API_KEY
    return config.LLM_BASE_URL, config.LLM_API_KEY


def get_client(model: str | None = None):
    """Return an OpenAI-compatible async client, reused across requests.

    Reusing one client keeps network connections open (faster). An async client
    is tied to the event loop it was first used on, so we keep one per loop (and
    per provider) — otherwise tests/scripts that create new loops fail with
    "Event loop is closed".
    """
    base_url, api_key = provider(model)
    key = (id(asyncio.get_running_loop()), base_url)
    if key not in _clients:
        from openai import AsyncOpenAI

        # A 90 s cap: the SDK's default (10 min) turns an overloaded provider into a hang.
        _clients[key] = AsyncOpenAI(base_url=base_url, api_key=api_key, timeout=90)
    return _clients[key]


TRUNCATED = "… _(answer cut off: length limit reached)_"


def token_limit(model: str, base: int | None = None) -> int:
    """Answer length limit, plus room for hidden thinking on Gemini models."""
    return (base or config.MAX_TOKENS) + (config.GEMINI_THINKING_TOKENS if is_gemini(model) else 0)


def _extra_args(model: str) -> dict:
    """Provider-specific options. Only reasoning models understand reasoning_effort.

    Gemini models think by default, and thinking counts against max_tokens, so they
    get the same (low) effort as GPT-OSS; otherwise long thoughts can cut off the answer.
    """
    if ("gpt-oss" in model or is_gemini(model)) and config.REASONING_EFFORT:
        return {"extra_body": {"reasoning_effort": config.REASONING_EFFORT}}
    return {}


async def stream_chat(messages: list[dict], model: str | None = None,
                      fallback: bool = True) -> AsyncIterator[str]:
    """Yield the model's answer piece by piece (token by token).

    If a Gemini call fails before the first token (daily quota, rate limit, overload),
    the same request goes to the fallback model, so the user still gets an answer.
    """
    if config.DEMO_MODE:
        async for piece in _demo_stream(messages):
            yield piece
        return

    model = model or config.DEFAULT_MODEL
    started = False
    try:
        async for piece in _stream_one(messages, model):
            started = True
            yield piece
    except LLMError as exc:
        fb = fallback_for(model, fallback)
        if started or not fb or not retryable(exc):
            raise
        log.warning("%s failed (%s); answering with %s instead", model, exc, fb)
        async for piece in _stream_one(messages, fb):
            yield piece


async def _stream_one(messages: list[dict], model: str) -> AsyncIterator[str]:
    try:
        stream = await get_client(model).chat.completions.create(
            model=model,
            messages=messages,
            temperature=config.TEMPERATURE,
            max_tokens=token_limit(model),
            stream=True,
            **_extra_args(model),
        )
        finish = None
        async for chunk in stream:
            # Each chunk carries a tiny "delta" of new text (often one token).
            if not chunk.choices:
                continue
            finish = chunk.choices[0].finish_reason or finish
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta
        if finish == "length":
            # Never let a cut-off answer look complete (the eval counts this marker).
            yield TRUNCATED
    except Exception as exc:  # network errors, bad key, unknown model, rate limits ...
        raise LLMError(_friendly_error(exc)) from exc


async def embed(texts: list[str], model: str | None = None) -> list[list[float]]:
    """One vector per text from an embedding model (app/kb.py uses them for search)."""
    model = model or config.EMBED_MODEL
    if config.DEMO_MODE:
        raise LLMError("Embeddings need an API key (demo mode).")
    try:
        resp = await get_client(model).embeddings.create(model=model, input=texts)
    except LLMError:
        raise
    except Exception as exc:
        raise LLMError(_friendly_error(exc)) from exc
    # Returned in input order. (Gemini leaves `index` empty, so don't sort by it.)
    if len(resp.data) != len(texts):
        raise LLMError(f"Embedding model returned {len(resp.data)} vectors for {len(texts)} texts.")
    return [d.embedding for d in resp.data]


async def complete_json(messages: list[dict], model: str | None = None, max_tokens: int | None = None,
                        fallback: bool = True) -> dict:
    """Non-streaming call that asks the model for a JSON object (falls back like stream_chat)."""
    if config.DEMO_MODE:
        return _demo_analysis(messages[-1]["content"])

    model = model or config.DEFAULT_MODEL
    try:
        return await _json_one(messages, model, max_tokens)
    except LLMError as exc:
        fb = fallback_for(model, fallback)
        if not fb or not retryable(exc):
            raise
        log.warning("%s failed (%s); answering with %s instead", model, exc, fb)
        return await _json_one(messages, fb, max_tokens)


async def _json_one(messages: list[dict], model: str, max_tokens: int | None) -> dict:
    try:
        resp = await get_client(model).chat.completions.create(
            model=model,
            messages=messages,
            temperature=0.1,
            max_tokens=token_limit(model, max_tokens),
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
    # Gemini's message is only "Error code: 429"; the reason ("requests per day") is in the body.
    msg = f"{exc} {getattr(exc, 'body', '') or ''}"
    if "AuthenticationError" in name or "401" in msg:
        return "Invalid API key. Check LLM_API_KEY / GROQ_API_KEY (or GEMINI_API_KEY) in your .env file."
    if ("RateLimit" in name or "429" in msg) and ("per day" in msg or "TPD" in msg or "RPD" in msg or "PerDay" in msg):
        return "Daily limit of the free API tier is used up. It refills gradually over the day; please try again later."
    if "RateLimit" in name or "429" in msg:
        return "Rate limit hit on the free tier. Wait a few seconds and try again."
    if "NotFound" in name or "model_not_found" in msg or "decommissioned" in msg:
        return "That model isn't available any more. Pick another model or update LLM_MODELS."
    if "503" in msg or "InternalServerError" in name or "overloaded" in msg.lower():
        return "The model provider is overloaded right now. Try again in a minute."
    if "Timeout" in name:
        return "The model provider timed out. Try again in a minute."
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
