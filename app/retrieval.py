"""
Retrieval: find the example-pool sentences most similar to the user's message,
so the prompt can show the model *relevant* examples instead of fixed ones.
(This is the "R" in RAG — retrieval-augmented generation.)

How similarity is measured
--------------------------
Telglish has no fixed spelling, so comparing whole words fails ("ledu" ≠ "ledhu").
Instead we compare CHARACTER n-grams (pieces of 2-4 letters), weighted by TF-IDF:

  * TF  (term frequency): how often a piece appears in this sentence.
  * IDF (inverse document frequency): pieces that appear in almost every sentence
    ("a", "nu") carry little information, rare ones ("ethat") carry a lot.

Each sentence becomes a vector of piece weights, and similarity is the cosine of
the angle between two vectors (1 = same pieces, 0 = nothing in common).

Before that, a light *phonetic* normalisation folds common spelling variants:
"naaku" → "naku", "ledhuuu" → "ledu", "chesthunna" → "chestunna". These are rules
about how people romanize sounds, not a list of words.

Why not neural embeddings? For 160 short sentences this is instant, needs no model
download or API call, and handles spelling variation well. Embeddings would capture
synonyms better ("cash" ≈ "money") — a good upgrade once the pool is much larger.

The retriever only ever reads the POOL split. The TEST split stays unseen, otherwise
evaluation would be cheating (data leakage) — tests/test_retrieval.py checks this.
"""

from __future__ import annotations

import json
import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data" / "telglish.jsonl"


def _strip_punctuation(text: str) -> str:
    # Keep letters (L), combining marks (M) and digits (N). Telugu vowel signs like "ే" are
    # combining marks, NOT \w in Python's regex, so r"[^\w\s]" would wrongly delete them.
    return "".join(ch if unicodedata.category(ch)[0] in "LMN" or ch.isspace() else " " for ch in text)


def normalize(text: str) -> str:
    text = _strip_punctuation(text.lower())             # drop punctuation, keep letters (any script)
    text = re.sub(r"(\w)\1{2,}", r"\1", text)             # "ledhuuu" -> "ledhu" (stretched letters)
    text = re.sub(r"([aeiou])\1", r"\1", text)            # "naaku" -> "naku" (long vowels typed twice)
    text = re.sub(r"([bcdgkpt])h", r"\1", text)           # "ledhu" -> "ledu", "chesthunna" -> "chestunna"
    return " ".join(text.split())


def char_ngrams(text: str, sizes: tuple[int, ...] = (2, 3, 4)) -> Counter:
    grams: Counter = Counter()
    for word in normalize(text).split():
        padded = f" {word} "                              # spaces mark word starts and ends
        for n in sizes:
            grams.update(padded[i : i + n] for i in range(max(1, len(padded) - n + 1)))
    return grams


@dataclass
class Match:
    id: str
    text: str
    reference: str
    score: float


class Retriever:
    def __init__(self, rows: list[dict]):
        self.rows = rows
        counts = [char_ngrams(r["text"]) for r in rows]
        n_docs = len(rows)
        doc_freq: Counter = Counter()
        for c in counts:
            doc_freq.update(c.keys())
        # Smoothed IDF: +1 so pieces seen in every sentence still count a little.
        self.idf = {g: math.log((1 + n_docs) / (1 + df)) + 1 for g, df in doc_freq.items()}
        self.vectors = [self._vector(c) for c in counts]

    def _vector(self, counts: Counter) -> dict[str, float]:
        vec = {g: (1 + math.log(tf)) * self.idf.get(g, 0.0) for g, tf in counts.items()}
        norm = math.sqrt(sum(w * w for w in vec.values())) or 1.0
        return {g: w / norm for g, w in vec.items()}       # unit length, so dot product = cosine

    def search(self, text: str, k: int = 4, min_score: float = 0.1) -> list[Match]:
        query = self._vector(char_ngrams(text))
        scored = []
        for row, vec in zip(self.rows, self.vectors):
            small, big = (query, vec) if len(query) < len(vec) else (vec, query)
            score = sum(w * big.get(g, 0.0) for g, w in small.items())
            if score >= min_score:
                scored.append(Match(row["id"], row["text"], row["reference"], round(score, 3)))
        scored.sort(key=lambda m: m.score, reverse=True)
        return scored[:k]


def load_pool(path: Path = DATA) -> list[dict]:
    if not path.exists():
        return []
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [r for r in rows if r["split"] == "pool" and r["status"] != "rejected"]


@lru_cache(maxsize=1)
def get_retriever() -> Retriever:
    """Built once, on first use (~10 ms for 160 sentences)."""
    return Retriever(load_pool())


def similar_examples(text: str, k: int) -> list[Match]:
    if k <= 0:
        return []
    return get_retriever().search(text, k)
