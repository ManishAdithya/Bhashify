"""
Evaluate AIRomanizer on a small labelled test set.

    python -m eval.run_eval                 # detector accuracy only (offline, free)
    python -m eval.run_eval --llm           # + translation quality with the LLM
    python -m eval.run_eval --llm --judge   # + "LLM-as-a-judge" scores (1-5)
    python -m eval.run_eval --llm --model meta-llama/llama-4-maverick-17b-128e-instruct

Three kinds of metrics (see docs/06-evaluation.md):
  1. Accuracy  — did the rule-based detector guess the right language?
  2. chrF      — automatic overlap score between our translation and a human
                 reference (character n-grams; 0-100, higher = closer).
  3. LLM judge — a second LLM call grades meaning preservation from 1 to 5.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import time
from collections import Counter
from pathlib import Path

from app import config
from app.detect import detect_language
from app.llm import LLMError, complete_json, stream_chat
from app.prompts import build_messages

HERE = Path(__file__).resolve().parent


def load_testset(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


# ---------------------------------------------------------------- chrF (no dependencies)
def _char_ngrams(text: str, n: int) -> Counter:
    text = re.sub(r"\s+", " ", text.lower().strip())
    return Counter(text[i : i + n] for i in range(len(text) - n + 1))


def chrf(hypothesis: str, reference: str, max_n: int = 6, beta: float = 2.0) -> float:
    """Character n-gram F-score (Popović, 2015). beta=2 weights recall twice as much as precision."""
    precisions, recalls = [], []
    for n in range(1, max_n + 1):
        hyp, ref = _char_ngrams(hypothesis, n), _char_ngrams(reference, n)
        if not hyp or not ref:
            continue
        overlap = sum((hyp & ref).values())
        precisions.append(overlap / sum(hyp.values()))
        recalls.append(overlap / sum(ref.values()))
    if not precisions:
        return 0.0
    p, r = sum(precisions) / len(precisions), sum(recalls) / len(recalls)
    if p + r == 0:
        return 0.0
    return 100 * (1 + beta**2) * p * r / (beta**2 * p + r)


# ---------------------------------------------------------------- LLM helpers
async def translate(text: str, model: str) -> tuple[str, float]:
    det = detect_language(text)
    start = time.perf_counter()
    out = "".join([p async for p in stream_chat(build_messages("translate", text, det.language), model)])
    return out.strip(), time.perf_counter() - start


JUDGE_PROMPT = """You are grading a translation from romanized code-mixed Indian text into English.
Source: {src}
Reference translation: {ref}
Candidate translation: {hyp}
Score the candidate from 1 (wrong meaning) to 5 (perfect meaning and natural English).
Return JSON: {{"score": <1-5>, "reason": "<short>"}}"""


async def judge(src: str, ref: str, hyp: str, model: str) -> dict:
    msg = [{"role": "user", "content": JUDGE_PROMPT.format(src=src, ref=ref, hyp=hyp)}]
    return await complete_json(msg, model)


# ---------------------------------------------------------------- main
async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--testset", default=str(HERE / "testset.jsonl"))
    ap.add_argument("--llm", action="store_true", help="also run translations through the LLM")
    ap.add_argument("--judge", action="store_true", help="also score with LLM-as-a-judge")
    ap.add_argument("--model", default=config.DEFAULT_MODEL)
    args = ap.parse_args()

    rows = load_testset(Path(args.testset))
    results = []
    correct = 0
    for row in rows:
        det = detect_language(row["input"])
        ok = det.language == row["language"]
        correct += ok
        results.append({**row, "detected": det.language, "detect_ok": ok})

    print(f"\nRule-based language detection: {correct}/{len(rows)} = {correct / len(rows):.0%}")
    for r in results:
        if not r["detect_ok"]:
            print(f"  ✗ {r['id']}: expected {r['language']}, got {r['detected']}  «{r['input']}»")

    if args.llm:
        if config.DEMO_MODE:
            print("\n(demo mode — no API key, skipping LLM evaluation)")
        else:
            print(f"\nTranslating {len(rows)} sentences with {args.model} …")
            for r in results:
                try:
                    hyp, secs = await translate(r["input"], args.model)
                except LLMError as exc:
                    print(f"  {r['id']}: ERROR {exc}")
                    continue
                r.update(hypothesis=hyp, seconds=round(secs, 2), chrf=round(chrf(hyp, r["reference"]), 1))
                if args.judge:
                    try:
                        j = await judge(r["input"], r["reference"], hyp, args.model)
                        r.update(judge_score=j.get("score"), judge_reason=j.get("reason"))
                    except LLMError as exc:
                        r["judge_error"] = str(exc)
                print(f"  {r['id']:6} chrF={r['chrf']:5.1f} "
                      f"{'judge=' + str(r.get('judge_score')) if args.judge else ''}  → {hyp}")
                await asyncio.sleep(0.3)  # be gentle with free-tier rate limits

            scored = [r for r in results if "chrf" in r]
            if scored:
                print(f"\nAverage chrF: {sum(r['chrf'] for r in scored) / len(scored):.1f}")
                print(f"Average latency: {sum(r['seconds'] for r in scored) / len(scored):.2f}s")
                js = [r["judge_score"] for r in scored if isinstance(r.get("judge_score"), (int, float))]
                if js:
                    print(f"Average judge score: {sum(js) / len(js):.2f} / 5")

    out_dir = HERE / "results"
    out_dir.mkdir(exist_ok=True)
    safe_model = args.model.replace("/", "_")
    out = out_dir / f"results_{safe_model}_{time.strftime('%Y%m%d-%H%M%S')}.json"
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved detailed results to {out.relative_to(HERE.parent)}")


if __name__ == "__main__":
    asyncio.run(main())
