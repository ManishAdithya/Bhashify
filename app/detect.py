"""
A tiny, rule-based language detector for *romanized* Indian languages.

Why bother, when the LLM can detect the language itself?
  1. It's instant and free — we can show "Detected: Telugu" before the first
     token from the LLM even arrives.
  2. It's a BASELINE. In ML you always compare a fancy model against a simple
     baseline. If the simple thing is 90% as good, that's important to know.
  3. We pass the guess to the LLM as a *hint*, which helps it on short inputs.

How it works: each language has a list of very common "marker" words
(pronouns, verbs, question words). We tokenize the input, count how many
markers of each language appear, and pick the highest score. This is
basically a bag-of-words classifier with hand-picked features.

Limitations (good to mention in interviews!): spelling varies a lot
("ela"/"yela", "enti"/"yenti"), some words are shared between languages
("illa" is Tamil, Kannada AND Malayalam), and very short inputs are ambiguous.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# Marker words per language. Keep them lowercase. Words shared by several
# languages are fine — they just add a point to each.
LEXICON: dict[str, set[str]] = {
    "Telugu": {
        "nenu", "nuvvu", "meeru", "memu", "manam", "vaadu", "aame", "enti", "yenti",
        "ela", "yela", "ekkada", "eppudu", "enduku", "endhuku", "evaru", "unnav",
        "unnavu", "unnaru", "unnanu", "undi", "ledu", "kaadu", "cheppu", "cheppandi",
        "kavali", "kaavali", "chesanu", "chesav", "chesaru", "cheyyali", "cheyandi",
        "vachindi", "vachanu", "raledu", "raaledu", "vellu", "velthunna", "andi",
        "garu", "baagundi", "bagundi", "bagunnara", "baagunnava", "inka", "emaina",
        "emi", "chala", "chaala", "kooda", "kuda", "ippudu", "repu", "ninna",
        "naaku", "naku", "neeku", "meeku", "mana", "naa", "nee", "ayindi", "aindi",
        "avvaledu", "pampandi", "pampu", "telusu", "teliyadu", "ante", "kani",
        "matladu", "matladandi", "dabbulu", "konnanu", "anna", "akka", "ra", "babu",
        "unda", "ledhu", "vastundi", "vasthundi", "chusanu", "chudu", "chustanu",
    },
    "Hindi": {
        "hai", "hain", "kya", "nahi", "nahin", "mera", "meri", "mere", "mujhe",
        "tum", "tumhara", "aap", "aapka", "kaise", "kab", "kyun", "kyon", "kahan",
        "hoon", "hu", "tha", "thi", "bhai", "yaar", "karo", "kar", "raha", "rahi",
        "chahiye", "abhi", "kal", "aaj", "kuch", "bahut", "accha", "acha", "theek",
        "thik", "haan", "nai", "gaya", "gayi", "mila", "nahi", "paisa", "paise",
        "batao", "bataiye", "kijiye", "karna", "hoga", "wala", "wali", "ko", "se",
        "liya", "diya", "aaya", "aayi", "kitna", "kaun", "jaldi", "matlab",
    },
    "Tamil": {
        "enna", "epdi", "eppadi", "illa", "illai", "irukku", "iruku", "naan", "nee",
        "neenga", "vandhu", "vanthu", "panna", "pannunga", "sollu", "sollunga",
        "romba", "seri", "sari", "venum", "vendum", "enga", "eppo", "da", "di",
        "iruken", "irukken", "paaru", "paarunga", "aachu", "aagala", "varala",
        "ungalukku", "enakku", "unakku", "konjam", "inniki", "naalaiku", "nethu",
        "theriyala", "theriyum", "vaanga", "ponga", "machan", "macha", "kaasu",
        "pannala", "kedaikala", "vanakkam",
    },
    "Kannada": {
        "nanu", "naanu", "neenu", "neevu", "yenu", "enu", "hegidiya", "hegiddira",
        "illa", "beku", "beda", "gottilla", "gottu", "maadi", "maadu", "banni",
        "swalpa", "yaake", "elli", "guru", "hogu", "baa", "aaytu", "aagilla",
        "nange", "nimge", "nimma", "nanna", "ide", "ivattu", "naale", "ninne",
        "sakkath", "kodi", "helri", "heli", "barlilla", "duddu", "maga",
    },
    "Malayalam": {
        "njan", "ningal", "nee", "entha", "enthu", "enthanu", "alle", "illa",
        "ningalude", "cheyyam", "venam", "venda", "poyi", "sheri", "ariyilla",
        "ariyam", "kollam", "undo", "undu", "aanu", "ano", "evide", "eppo",
        "enikku", "ninakku", "innu", "naale", "innale", "paisa", "kittiyilla",
        "vannilla", "chetta", "chechi", "mone", "pinne", "ippo",
    },
    "Marathi": {
        "mi", "mee", "tumhi", "tu", "kay", "ahe", "aahe", "nahi", "kasa", "kashi",
        "kuthe", "kevha", "majha", "majhi", "mala", "tula", "pahije", "zala",
        "zali", "karto", "karte", "ahes", "hoto", "hoti", "aaj", "udya", "kal",
        "kiti", "ka", "bagh", "sang", "sanga", "re", "bara", "paise",
    },
    "Bengali": {
        "ami", "tumi", "apni", "ki", "kemon", "achho", "acho", "bhalo", "ache",
        "achhe", "korbo", "korchi", "kothay", "keno", "amar", "tomar", "hobe",
        "na", "nei", "chai", "bolo", "bolun", "khub", "ekhon", "kal", "aaj",
        "dada", "didi", "taka", "pelam", "pai", "gelo", "eshechhe", "korechi",
    },
}

# Common English words — used to estimate how "code-mixed" the sentence is.
ENGLISH_HINTS = {
    "the", "is", "my", "order", "please", "refund", "delivery", "payment", "account",
    "phone", "app", "not", "and", "but", "why", "when", "money", "bank", "card",
    "help", "issue", "problem", "today", "tomorrow", "yesterday", "late", "status",
    "cancel", "booking", "ticket", "otp", "number", "customer", "care", "product",
    "a", "to", "of", "in", "it", "for", "on", "with", "this", "that", "working",
}

TOKEN_RE = re.compile(r"[a-zA-Z]+")


@dataclass
class Detection:
    language: str            # best guess, or "Unknown"
    confidence: float        # 0..1, how far ahead the winner is
    scores: dict[str, int]   # raw marker counts per language
    english_ratio: float     # fraction of tokens that look English

    def to_dict(self) -> dict:
        return {
            "language": self.language,
            "confidence": round(self.confidence, 2),
            "scores": self.scores,
            "english_ratio": round(self.english_ratio, 2),
        }


def tokenize(text: str) -> list[str]:
    return [t.lower() for t in TOKEN_RE.findall(text)]


def detect_language(text: str) -> Detection:
    tokens = tokenize(text)
    if not tokens:
        return Detection("Unknown", 0.0, {}, 0.0)

    scores = {lang: sum(1 for t in tokens if t in words) for lang, words in LEXICON.items()}
    english_ratio = sum(1 for t in tokens if t in ENGLISH_HINTS) / len(tokens)

    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    best_lang, best = ranked[0]
    second = ranked[1][1] if len(ranked) > 1 else 0

    if best == 0:
        lang = "English" if english_ratio > 0.5 else "Unknown"
        return Detection(lang, 0.5 if lang == "English" else 0.0, scores, english_ratio)

    # Confidence = winner's share of the top-two scores. A tie gives 0.5.
    confidence = best / (best + second)
    return Detection(best_lang, confidence, {k: v for k, v in ranked if v}, english_ratio)
