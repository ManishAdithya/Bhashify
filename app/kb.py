"""
Knowledge base for the grounded support agent: find the English help-centre
articles that answer a Telglish question (cross-lingual retrieval).

The help centre (data/kb/shopkart_help.jsonl) is in English, as it is for most
Indian companies, but customers ask in Telglish: "dabbulu cut ayyayi kani order
place avvaledu". Matching words fails: "dabbulu" (money) never appears in an English
article. Four ways to bridge the gap, compared in eval/support_eval.py:

  lexical    BM25 word matching on the raw question. Only works through the English
             words people mix in ("refund", "COD", "OTP"). The baseline.
  translate  the LLM translates the question to English first, then BM25.
             Costs one model call; inherits any translation mistake.
  embed      a multilingual embedding model maps the Telglish question and the
             English articles into the same vector space, so "dabbulu cut ayyayi"
             lands near "money debited". Needs GEMINI_API_KEY.
  hybrid     translate + embed, merged with reciprocal rank fusion (RRF): each
             method votes 1/(60 + rank) for every article it finds; the sum wins.
             If one method misses an article the other can still rank it.

BM25 in one line: an article scores higher the more query words it contains,
rare words count more (IDF), and long articles don't win just by being long.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import math
import re
import tempfile
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from . import config
from .llm import LLMError, embed, stream_chat
from .prompts import build_messages

ROOT = Path(__file__).resolve().parent.parent
KB_PATH = ROOT / "data" / "kb" / "shopkart_help.jsonl"
CACHE_DIR = ROOT / "data" / "cache"

METHODS = ("lexical", "translate", "embed", "hybrid")

STOPWORDS = set("""a an the and or but if of to in on at by for with from is are was were be been
it its this that these those you your we our us i me my can cannot not no do does did have has
had will would should could may might must so as than then there their they them he she his her
what when where which who how why also only any all some more most other into out up down over
after before about until within per""".split())


@dataclass
class Article:
    id: str
    title: str
    text: str


@dataclass
class Hit:
    id: str
    title: str
    text: str
    score: float


def load_kb(path: Path = KB_PATH) -> list[Article]:
    if not path.exists():
        return []
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [Article(r["id"], r["title"], r["text"]) for r in rows]


def tokens(text: str) -> list[str]:
    """Lower-case words without stopwords, with a light plural fold ("refunds" -> "refund")."""
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w
            for w in words if w not in STOPWORDS]


class BM25:
    def __init__(self, docs: list[str], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.tfs = [Counter(tokens(d)) for d in docs]
        self.lens = [sum(tf.values()) for tf in self.tfs]
        self.avg = sum(self.lens) / max(1, len(self.lens))
        df = Counter(w for tf in self.tfs for w in tf)
        n = len(docs)
        self.idf = {w: math.log(1 + (n - f + 0.5) / (f + 0.5)) for w, f in df.items()}

    def scores(self, query: str) -> list[float]:
        q = set(tokens(query))
        out = []
        for tf, length in zip(self.tfs, self.lens):
            s = 0.0
            for w in q:
                if w in tf:
                    f = tf[w]
                    s += self.idf[w] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * length / self.avg))
            out.append(s)
        return out


class KnowledgeBase:
    def __init__(self, articles: list[Article]):
        self.articles = articles
        self.bm25 = BM25([f"{a.title} {a.title} {a.text}" for a in articles])  # title counts double
        self._doc_vectors: list[list[float]] | None = None

    # ------------------------------------------------------------ the four methods
    def _ranked(self, scores: list[float], k: int) -> list[Hit]:
        order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        return [Hit(self.articles[i].id, self.articles[i].title, self.articles[i].text,
                    round(scores[i], 3)) for i in order[:k] if scores[i] > 0]

    def lexical(self, query: str, k: int) -> list[Hit]:
        return self._ranked(self.bm25.scores(query), k)

    async def doc_vectors(self) -> list[list[float]]:
        """Article embeddings, computed once and cached on disk (data/cache/, not in git).

        Serverless hosts like Vercel have a read-only disk except the temp folder, so the
        cache falls back to it; if no folder is writable, the vectors just stay in memory."""
        if self._doc_vectors is None:
            texts = [f"{a.title}\n{a.text}" for a in self.articles]
            digest = hashlib.sha1((config.EMBED_MODEL + "\n".join(texts)).encode()).hexdigest()[:12]
            name = f"kb_embeddings_{digest}.json"
            folders = [CACHE_DIR, Path(tempfile.gettempdir()) / "bhashify"]
            cached = next((d / name for d in folders if (d / name).exists()), None)
            if cached:
                self._doc_vectors = json.loads(cached.read_text(encoding="utf-8"))
            else:
                self._doc_vectors = await embed(texts)
                for folder in folders:
                    try:
                        folder.mkdir(parents=True, exist_ok=True)
                        (folder / name).write_text(json.dumps(self._doc_vectors), encoding="utf-8")
                        break
                    except OSError:
                        continue
        return self._doc_vectors

    async def embedded(self, query: str, k: int) -> list[Hit]:
        docs = await self.doc_vectors()
        q = (await embed([query]))[0]
        return self._ranked([cosine(q, d) for d in docs], k)

    async def search(self, query: str, method: str, k: int = 3,
                     english: str | None = None, model: str | None = None) -> list[Hit]:
        """`english` is the question already translated (saves a call when the caller has it)."""
        if method == "lexical":
            return self.lexical(query, k)
        if method == "translate":
            english = english or await translate_query(query, model)
            return self.lexical(english, k)
        if method == "embed":
            return await self.embedded(query, k)
        if method == "hybrid":
            if english is None:
                english, embedded = await asyncio.gather(translate_query(query, model), self.embedded(query, 10))
            else:
                embedded = await self.embedded(query, 10)
            return rrf([self.lexical(english, 10), embedded], k)
        raise ValueError(f"unknown retrieval method {method!r}; choose from {METHODS}")


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)) or 1.0)


def rrf(rankings: list[list[Hit]], k: int, c: int = 60) -> list[Hit]:
    """Reciprocal rank fusion: robust to the methods' scores being on different scales."""
    votes: dict[str, float] = {}
    hits: dict[str, Hit] = {}
    for ranking in rankings:
        for rank, h in enumerate(ranking):
            votes[h.id] = votes.get(h.id, 0.0) + 1 / (c + rank + 1)
            hits.setdefault(h.id, h)
    best = sorted(votes, key=votes.get, reverse=True)[:k]
    return [Hit(i, hits[i].title, hits[i].text, round(votes[i] * 100, 3)) for i in best]


async def translate_query(text: str, model: str | None = None) -> str:
    """The app's own translate prompt, without the Telugu-script step (one call is enough here)."""
    out = "".join([p async for p in stream_chat(build_messages("translate", text), model)])
    return out.strip()


def default_method() -> str:
    if config.SUPPORT_RETRIEVAL != "auto":
        return config.SUPPORT_RETRIEVAL
    if config.DEMO_MODE:
        return "lexical"
    # Measured (eval/RESULTS.md): embeddings found the right article first 96% of the time,
    # hybrid 91%, translate 81%, and embeddings need no extra LLM call.
    return "embed" if config.GEMINI_API_KEY else "translate"


@lru_cache(maxsize=1)
def get_kb() -> KnowledgeBase:
    return KnowledgeBase(load_kb())


async def retrieve(query: str, model: str | None = None, k: int | None = None) -> tuple[list[Hit], str, str | None]:
    """Used by the app. Returns (hits, method used, English translation if one was made).
    Falls back to plain lexical search if a model call fails, so the agent can still answer."""
    kb, k, method = get_kb(), k or config.SUPPORT_K, default_method()
    english = None
    try:
        if method in ("translate", "hybrid"):   # translated once, also shown to the agent
            english = await translate_query(query, model)
        return await kb.search(query, method, k, english=english, model=model), method, english
    except LLMError:
        return kb.lexical(english or query, k), "lexical (fallback)", english
