"""
Romanized → Telugu-script test pairs, sampled from a public dataset.

Source: huggingface.co/datasets/indiehackers/tenglish_dataset (config `telugu_asr`),
~209k short Telugu sentences paired with a romanized version.

  * Its Telugu-script side is correct, so it works as a REFERENCE for our
    "Convert to Telugu script" mode.
  * Its romanized side was machine-generated and is often unnatural ("roeju"),
    so this sample is NOT used to judge English translation.
  * The dataset has no license on its card, so we don't copy it into this repo:
    rows are downloaded when you run the eval and cached in data/cache/ (gitignored).

    python -m eval.native_sample 50      # fetch and print 50 pairs
"""

from __future__ import annotations

import json
import random
import sys
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://datasets-server.huggingface.co/rows"
DATASET, CONFIG, TOTAL_ROWS = "indiehackers/tenglish_dataset", "telugu_asr", 209_270
CACHE = Path(__file__).resolve().parent.parent / "data" / "cache"


def _fetch(offset: int, length: int) -> list[dict]:
    query = urllib.parse.urlencode({"dataset": DATASET, "config": CONFIG, "split": "train",
                                    "offset": offset, "length": length})
    with urllib.request.urlopen(f"{API}?{query}", timeout=30) as resp:
        return [r["row"] for r in json.load(resp)["rows"]]


def _usable(row: dict) -> bool:
    """Keep short, clean sentences: 3-10 words, one word on each side per word on the other."""
    text, translit = " ".join(row["text"].split()), " ".join(row["translit"].split())
    words = text.split()
    return 3 <= len(words) <= 10 and len(translit.split()) == len(words)


def load_native_sample(n: int = 50, seed: int = 42) -> list[dict]:
    """Return n {id, input, reference} pairs. Same seed → same sentences every run."""
    CACHE.mkdir(parents=True, exist_ok=True)
    cache = CACHE / f"native_{n}_{seed}.jsonl"
    if cache.exists():
        return [json.loads(line) for line in cache.read_text(encoding="utf-8").splitlines()]

    rng = random.Random(seed)
    pairs: list[dict] = []
    while len(pairs) < n:
        offset = rng.randrange(0, TOTAL_ROWS - 100)       # random pages spread over the dataset
        for row in _fetch(offset, 100):
            if _usable(row) and len(pairs) < n:
                pairs.append({"id": f"asr-{offset}-{len(pairs):03d}",
                              "input": " ".join(row["translit"].split()),
                              "reference": " ".join(row["text"].split())})
                break                                        # one per page = more variety
    cache.write_text("".join(json.dumps(p, ensure_ascii=False) + "\n" for p in pairs), encoding="utf-8")
    return pairs


if __name__ == "__main__":
    for p in load_native_sample(int(sys.argv[1]) if len(sys.argv) > 1 else 10):
        print(f"{p['input']}\n  → {p['reference']}\n")
