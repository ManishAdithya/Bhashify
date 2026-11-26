"""
LLM-based language detection — no word lists.

Romanized Telugu has no fixed spelling ("ledu"/"ledhu", "chestunna"/"chesthunna"),
so any hand-made list of words misses most real messages. Instead we ask a
model (DETECT_MODEL, default GPT-OSS-120B) to classify the message. It
understands grammar and word endings, so unusual spellings and dialects work.

The call is cheap (a few hundred tokens) and runs IN PARALLEL with the main answer
(see `translate_stream` in main.py), so it never makes the reply slower.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from . import config
from .llm import LLMError, complete_json
from .prompts import build_detect_messages

TELUGU_SCRIPT = re.compile(r"[ఀ-౿]")  # the Unicode block for Telugu letters
LATIN = re.compile(r"[A-Za-z]")
DIALECTS = {"telangana", "andhra", "rayalaseema", "neutral", "unknown"}
SCRIPTS = {"roman", "telugu", "mixed"}


@dataclass
class Detection:
    language: str        # e.g. "Telugu", "English", "Hindi"
    is_telugu: bool      # the only thing the app really needs to know
    script: str          # roman | telugu | mixed
    code_mixed: bool     # English words mixed in ("Telglish")
    dialect: str         # telangana | andhra | rayalaseema | neutral | unknown
    label: str = ""      # human-friendly summary for the UI, e.g. "Telglish · Telangana"

    def to_dict(self) -> dict:
        return asdict(self)


def make_label(d: Detection) -> str:
    if d.language == "English":
        return "English"          # handled too: translate mode just cleans it up
    if not d.is_telugu:
        return f"{d.language} (not supported)"
    if d.script == "telugu":
        kind = "Telugu script"
    elif d.code_mixed:
        kind = "Telglish"
    else:
        kind = "Romanized Telugu"
    return f"{kind} · {d.dialect.capitalize()}" if d.dialect not in ("neutral", "unknown") else kind


def script_of(text: str) -> str:
    """Which alphabet is used is a FACT we can read from the characters, so we don't ask the LLM."""
    telugu, latin = bool(TELUGU_SCRIPT.search(text)), bool(LATIN.search(text))
    return "mixed" if telugu and latin else "telugu" if telugu else "roman"


def _from_json(raw: dict, text: str = "") -> Detection:
    """Turn the model's JSON into a Detection, tolerating small format mistakes."""
    language = str(raw.get("language") or "Other").strip().capitalize()
    is_telugu = raw.get("is_telugu")
    if not isinstance(is_telugu, bool):
        is_telugu = language == "Telugu"
    script = str(raw.get("script", "roman")).lower()
    dialect = str(raw.get("dialect", "unknown")).lower()
    d = Detection(
        language=language,
        is_telugu=is_telugu,
        script=script_of(text) if text else (script if script in SCRIPTS else "roman"),
        code_mixed=bool(raw.get("code_mixed", False)),
        dialect=dialect if dialect in DIALECTS else "unknown",
    )
    d.label = make_label(d)
    return d


def _demo_detect(text: str) -> Detection:
    """Offline stand-in for demo mode and tests: assumes the input is Telugu."""
    d = Detection("Telugu", True, script_of(text), False, "unknown")
    d.label = make_label(d) + " (demo)"
    return d


async def detect(text: str) -> Detection:
    """Classify `text`. Raises LLMError if the provider call fails."""
    if config.DEMO_MODE:
        return _demo_detect(text)
    raw = await complete_json(build_detect_messages(text), config.DETECT_MODEL, max_tokens=400)
    return _from_json(raw, text)


async def safe_detect(text: str) -> dict:
    """Like `detect`, but never raises — detection is a nice-to-have, not critical."""
    try:
        return (await detect(text)).to_dict()
    except LLMError as exc:
        return {"label": "unknown", "is_telugu": None, "error": str(exc)}
