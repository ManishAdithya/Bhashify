"""
Experiment: which prompting strategy fixes the translation errors?

Re-runs a set of test rows (by default: the ones a previous eval got wrong, plus a
few it got right, to catch regressions) under several strategies, and grades each
answer with the separate judge model.

    python -m eval.compare_strategies eval/results/<baseline>.json
    python -m eval.compare_strategies <baseline>.json --strategies pivot --passing-strategies baseline,pivot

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

import argparse
import asyncio
import json
import random

import time
from pathlib import Path

from app import config
from app.llm import LLMError, stream_chat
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


def summarize(results: dict[str, list[dict]]) -> None:
    print("\nSummary (correct = judge score ≥ 4):")
    for s, items in results.items():
        if not items:
            continue
        f = [x for x in items if x["group"] == "failing"]
        p = [x for x in items if x["group"] == "passing"]
        secs = sum(x["secs"] for x in items) / len(items)
        print(f"  {s:12} fixed {sum(x['score'] >= 4 for x in f):2}/{len(f)} failing   "
              f"kept {sum(x['score'] >= 4 for x in p):2}/{len(p)} passing   avg {secs:.2f}s")


async def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("baseline", help="results JSON from run_eval.py --judge")
    ap.add_argument("--strategies", default="baseline,script_hint,medium,pivot")
    ap.add_argument("--passing-strategies", default=None,
                    help="strategies for the passing rows (default: same as --strategies)")
    ap.add_argument("--passing", type=int, default=10, help="how many currently-correct rows to re-check")
    ap.add_argument("--skip", default="", help="comma-separated row ids already done in an earlier run")
    args = ap.parse_args()
    config.FALLBACK_MODEL = ""   # measure the model asked for: never swap in another one on errors
    if config.use_eval_key():
        print("(Gemini calls use GEMINI_EVAL_KEY, not the live site's key)")

    base = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
    rows = [r for r in base["rows"] if "judge_score" in r]
    skip = {s.strip() for s in args.skip.split(",") if s.strip()}
    failing = [r for r in rows if r["judge_score"] <= 3 and r["id"] not in skip]
    passing = random.Random(0).sample([r for r in rows if r["judge_score"] >= 4], args.passing)
    plan = {"failing": args.strategies.split(","),
            "passing": (args.passing_strategies or args.strategies).split(",")}
    print(f"{len(failing)} failing rows × {plan['failing']} + {len(passing)} passing rows × {plan['passing']} "
          f"(model {config.DEFAULT_MODEL}, judge {JUDGE_MODEL})\n")

    out = Path(args.baseline).with_name(f"strategies_{time.strftime('%Y%m%d-%H%M%S')}.json")
    results: dict[str, list[dict]] = {s: [] for s in dict.fromkeys(plan["failing"] + plan["passing"])}
    try:
        for group, items in (("failing", failing), ("passing", passing)):
            for r in items:
                line = [f"{r['id']:9}"]
                for s in plan[group]:
                    hyp, secs = await with_retry(lambda: generate(r["text"], s))
                    j = await with_retry(lambda: judge(r["text"], r["reference"], hyp, JUDGE_MODEL))
                    score = j.get("score") if isinstance(j.get("score"), (int, float)) else 0
                    results[s].append({"id": r["id"], "group": group, "score": score, "hyp": hyp, "secs": secs})
                    line.append(f"{s}={score}")
                print("  ".join(line), f"  [{group}] {r['text']}", flush=True)
                # Save after every row: a quota error mid-run must not lose what's already done.
                out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    except LLMError as exc:
        print(f"\nStopped early: {exc}")

    summarize(results)
    print(f"\nSaved to {out}")


if __name__ == "__main__":
    asyncio.run(main())
