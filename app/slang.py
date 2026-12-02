"""
A small dictionary of chat expressions ("sare le", "lite teesko", "mama"), given to the
model as a REFERENCE, never used to replace words.

Romanized Telugu has no standard spelling, and the same expression can mean different
things in different chats: "sare le" is "Okay, sounds good" after a plan, and "Alright,
never mind" after bad news. So each entry lists possible meanings and tones, and the
model picks the one that fits the conversation (or none).

Matching uses the same spelling normalisation as retrieval ("sareee le" = "sare le",
"ledhu" = "ledu"), on whole words only. Only entries a native speaker has reviewed
("reviewed": true) are used; drafts wait in the file until someone checks them.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .retrieval import normalize

DATA = Path(__file__).resolve().parent.parent / "data" / "slang.jsonl"
MAX_HINTS = 4


@dataclass(frozen=True)
class Entry:
    term: str
    forms: tuple[str, ...]          # normalised term + variants, longest first
    raw: dict


def load(path: Path = DATA, include_drafts: bool = False) -> list[Entry]:
    if not path.exists():
        return []
    entries = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        e = json.loads(line)
        if not include_drafts and e.get("reviewed") is not True:
            continue
        forms = {normalize(f) for f in [e["term"], *e.get("variants", [])]}
        entries.append(Entry(e["term"], tuple(sorted((f for f in forms if f), key=len, reverse=True)), e))
    return entries


@lru_cache(maxsize=1)
def _entries() -> tuple[Entry, ...]:
    return tuple(load())


def find(text: str, entries: list[Entry] | tuple[Entry, ...] | None = None) -> list[Entry]:
    """Entries whose term or a variant appears in `text` as whole words."""
    padded = f" {normalize(text)} "
    found = []
    for e in (_entries() if entries is None else entries):
        if any(f" {form} " in padded for form in e.forms):
            found.append(e)
    # Prefer longer, more specific expressions ("sare le" over a one-word entry).
    found.sort(key=lambda e: -len(e.forms[0]))
    return found[:MAX_HINTS]


def hints(entries: list[Entry]) -> str:
    """The prompt section for the matched entries, or "" if none."""
    if not entries:
        return ""
    lines = []
    for e in entries:
        r = e.raw
        variants = r.get("variants") or []
        head = f'- "{r["term"]}"' + (f' (also spelled {", ".join(variants)})' if variants else "")
        parts = [head]
        if r.get("literal_meaning"):
            parts.append(f'literally "{r["literal_meaning"]}"')
        if r.get("possible_meanings"):
            parts.append("can mean: " + "; ".join(r["possible_meanings"]))
        if r.get("possible_tones"):
            parts.append("tone can be: " + ", ".join(r["possible_tones"]))
        line = ". ".join(parts) + "."
        if r.get("context_required"):
            line += " Which one depends on the conversation."
        for ex in (r.get("examples") or [])[:2]:
            line += (f'\n    e.g. after "{ex["previous_message"]}", "{ex["message"]}" = '
                     f'"{ex["translation"]}" ({ex.get("tone", "neutral")})')
        lines.append(line)
    return ("\n\nCHAT EXPRESSIONS IN THIS MESSAGE, from a hand-made dictionary. They are a "
            "reference, not a rule: pick the meaning that fits this message and conversation, "
            "or none if the word is used differently here. Don't copy the examples.\n"
            + "\n".join(lines))
