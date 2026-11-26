"""
Experiment: which prompting strategy fixes the translation errors?

Re-runs a set of test rows (by default: the ones a previous eval got wrong, plus a
few it got right, to catch regressions) under several strategies, and grades each
answer with the separate judge model.

    python -m eval.compare_strategies eval/results/<baseline>.json

Strategies
  baseline     current setup, re-run. Shows how many "fixes" are just luck: the model
               is not deterministic, so a second try sometimes gets it right anyway.
  script_hint  ask the model to rewrite the message in Telugu script in its HIDDEN
               reasoning before translating (no extra call, no extra wait).
  medium       same prompt as baseline, but reasoning effort "medium" (thinks longer).
  pivot        two calls: first convert to Telugu script, then translate with that
               script added to the prompt. Slower: the user waits for both.
"""

from __future__ import annotations

import asyncio
import json
import random
import sys
import time
from pathlib import Path

from app import config
from app.llm import stream_chat
from app.prompts import build_messages
from app.retrieval import similar_examples

from .run_eval import judge, with_retry

JUDGE_MODEL = "qwen/qwen3.8-27b"


async def generate(text: str, strategy: str) -> tuple[str, float]:
    similar = [(e.text, e.reference) for e in similar_examples(text, config.RETRIEVAL_K)]
    start = time.perf_counter()
    effort = config.REASONING_EFFORT
    try:
        if strategy == "medium":
            config.REASONING_EFFORT = "medium"
        script = None
        if strategy == "pivot":
            native = "".join([p async for p in stream_chat(build_messages("native", text, similar=similar))])
            script = native.strip().split("\n")[0]
        msgs = build_messages("translate", text, similar=similar,
                              script_hint=strategy == "script_hint", telugu_script=script)
        out = "".join([p async for p in stream_chat(msgs)])
    finally:
        config.REASONING_EFFORT = effort
    return out.strip(), time.perf_counter() - start


async def main(baseline_path: str, n_passing: int = 10) -> None:
    base = json.loads(Path(baseline_path).read_text(encoding="utf-8"))
    rows = [r for r in base["rows"] if "judge_score" in r]
    failing = [r for r in rows if r["judge_score"] <= 3]
    passing = random.Random(0).sample([r for r in rows if r["judge_score"] >= 4], n_passing)
    strategies = ["baseline", "script_hint", "medium", "pivot"]
    print(f"{len(failing)} failing + {len(passing)} passing rows × {len(strategies)} strategies "
          f"(model {config.DEFAULT_MODEL}, judge {JUDGE_MODEL})\n")

    results: dict[str, list[dict]] = {s: [] for s in strategies}
    for group, items in (("failing", failing), ("passing", passing)):
        for r in items:
            line = [f"{r['id']:9}"]
            for s in strategies:
                hyp, secs = await with_retry(lambda: generate(r["text"], s))
                j = await with_retry(lambda: judge(r["text"], r["reference"], hyp, JUDGE_MODEL))
                score = j.get("score") if isinstance(j.get("score"), (int, float)) else 0
                results[s].append({"id": r["id"], "group": group, "score": score, "hyp": hyp, "secs": secs})
                line.append(f"{s}={score}")
            print("  ".join(line), f"  [{group}] {r['text']}")

    print("\nSummary (correct = judge score ≥ 4):")
    for s in strategies:
        f = [x for x in results[s] if x["group"] == "failing"]
        p = [x for x in results[s] if x["group"] == "passing"]
        secs = sum(x["secs"] for x in results[s]) / len(results[s])
        print(f"  {s:12} fixed {sum(x['score'] >= 4 for x in f):2}/{len(f)} failing   "
              f"kept {sum(x['score'] >= 4 for x in p):2}/{len(p)} passing   avg {secs:.2f}s")

    out = Path(baseline_path).with_name(f"strategies_{time.strftime('%Y%m%d-%H%M%S')}.json")
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved to {out}")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))
