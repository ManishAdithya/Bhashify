"""
Evaluate Bhashify on the held-out TEST split of data/telglish.jsonl. Needs a real API key.

    python -m eval.run_eval                       # detection + translation (test split)
    python -m eval.run_eval --judge               # + "LLM-as-a-judge" scores (1-5)
    python -m eval.run_eval --native 50           # + Telugu-script mode on 50 public-dataset pairs
    python -m eval.run_eval --limit 20            # quick run on the first 20 rows
    python -m eval.run_eval --model qwen/qwen3.8-27b
    python -m eval.run_eval --retrieval-k 0       # without similar examples, for comparison
    python -m eval.run_eval --model gemini-2.5-flash --judge --only-failing eval/results/<run>.json
                                                  # another model, on the rows an earlier run got wrong

What gets measured (see docs/06-evaluation.md):
  1. Detection accuracy — does the detector say "Telugu" for every Telglish test row
                          and "not Telugu" for data/negatives.jsonl (Hindi, Tamil, ...)?
  2. chrF               — character n-gram overlap between our English and the human
                          reference (0-100, higher = closer). Cheap, but punishes
                          correct paraphrases.
  3. LLM judge          — a DIFFERENT model (default Qwen) grades meaning from 1 to 5.
                          Understands paraphrases, but can be biased; that's why we
                          report both. A model grading its own output tends to be
                          lenient (self-preference bias), hence the separate judge.
  4. Telugu-script chrF — for the "Convert to Telugu script" mode.

Only the TEST split is used here. The POOL split feeds the app's examples, so
scoring on it would be cheating (data leakage).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import statistics
import time
from collections import Counter, defaultdict
from pathlib import Path

from app import config
from app.detect import detect
from app.llm import LLMError, complete_json, stream_chat
from app.pipeline import prepare

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data"


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def load_test_rows(path: Path = DATA / "telglish.jsonl") -> list[dict]:
    """Test split only, minus anything a reviewer rejected."""
    return [r for r in load_jsonl(path) if r["split"] == "test" and r["status"] != "rejected"]


def failing_ids(results_path: Path) -> set[str]:
    """Ids of the rows an earlier run got wrong (judge score of 3 or less, or not judged)."""
    rows = json.loads(results_path.read_text(encoding="utf-8"))["rows"]
    return {r["id"] for r in rows if "hypothesis" in r
            and not (isinstance(r.get("judge_score"), (int, float)) and r["judge_score"] >= 4)}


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
TRANSIENT = ("Rate limit", "overloaded", "timed out")


async def with_retry(make_call, tries: int = 8):
    """Free tiers rate-limit quickly (Groq: 8,000 tokens/minute) and Gemini is sometimes
    overloaded (503); wait and retry instead of losing the row."""
    for attempt in range(tries):
        try:
            return await make_call()
        except LLMError as exc:
            if not any(s in str(exc) for s in TRANSIENT) or attempt == tries - 1:
                raise
            await asyncio.sleep(min(60, 10 * (attempt + 1)))


async def run_mode(mode: str, text: str, model: str) -> tuple[str, float]:
    start = time.perf_counter()
    prep = await prepare(mode, text, model=model)   # same pipeline as the web app, incl. the pivot
    out = "".join([p async for p in stream_chat(prep.messages, model)])
    return out.strip(), time.perf_counter() - start


JUDGE_PROMPT = """You are a strict grader of translations from romanized, code-mixed Telugu (Telglish) into English.
The reference translation was checked by a native speaker: treat it as the correct meaning.

Source: {src}
Reference translation: {ref}
Candidate translation: {hyp}

Compare the candidate with the REFERENCE, idea by idea: who does what, to whom, when, negation, and tense.
- 5: same meaning as the reference (wording may differ; a correct paraphrase is a 5)
- 4: same meaning, with a small nuance lost (tone, politeness, a minor detail)
- 3: mostly right, but one detail is wrong or missing
- 2: a key action, person, place or fact differs (e.g. "sent" vs "received", "my brother" vs
     "your brother", "at the station" vs "at home", "teach me" vs "learn")
- 1: unrelated or opposite meaning
Do not reward fluency if the meaning differs. Return JSON: {{"score": <1-5>, "reason": "<short>"}}"""


async def judge(src: str, ref: str, hyp: str, model: str) -> dict:
    msg = [{"role": "user", "content": JUDGE_PROMPT.format(src=src, ref=ref, hyp=hyp)}]
    return await complete_json(msg, model)


def mean(xs: list[float]) -> float | None:
    return round(statistics.mean(xs), 2) if xs else None


# ---------------------------------------------------------------- the three evaluations
async def eval_detection(rows: list[dict], negatives: list[dict]) -> dict:
    print(f"\n1) Language detection with {config.DETECT_MODEL} "
          f"({len(rows)} Telugu + {len(negatives)} non-Telugu rows)")
    items = [(r, True) for r in rows] + [(n, False) for n in negatives]
    correct, misses = 0, []
    for row, expected in items:
        try:
            det = await with_retry(lambda: detect(row["text"]))
        except LLMError as exc:
            print(f"  {row['id']}: ERROR {exc}")
            continue
        row["detected"] = det.label
        if det.is_telugu == expected:
            correct += 1
        else:
            misses.append(row)
        await asyncio.sleep(0.3)
    acc = correct / len(items)
    print(f"   accuracy: {correct}/{len(items)} = {acc:.0%}")
    for m in misses:
        print(f"   ✗ {m['id']}: got {m['detected']}  «{m['text']}»")
    return {"accuracy": round(acc, 3), "n": len(items), "misses": [m["id"] for m in misses]}


RESULT_KEYS = ("hypothesis", "seconds", "chrf", "judge_score", "judge_reason")


def load_checkpoint(path: Path | None) -> dict[str, dict]:
    """Rows finished in an earlier run, keyed by id (one JSON object per line; later lines win)."""
    if not path or not path.exists():
        return {}
    lines = path.read_text(encoding="utf-8").splitlines()
    return {d["id"]: d for d in (json.loads(line) for line in lines if line.strip())}


def save_row(path: Path | None, row: dict) -> None:
    if path:
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"id": row["id"], **{k: row[k] for k in RESULT_KEYS if k in row}},
                               ensure_ascii=False) + "\n")


async def eval_translation(rows: list[dict], model: str, use_judge: bool, judge_model: str,
                           checkpoint: Path | None = None, max_new: int = 0) -> dict:
    """With a checkpoint, every finished row is saved at once, so a run stopped by the
    free tier's daily token limit continues where it left off when started again."""
    done = load_checkpoint(checkpoint)
    for r in rows:
        if r["id"] in done:
            r.update({k: v for k, v in done[r["id"]].items() if k in RESULT_KEYS})
    print(f"\n2) Translation with {model} ({len(rows)} test rows"
          + (f", {sum('hypothesis' in r for r in rows)} already done in {checkpoint.name}" if done else "") + ")")
    new = 0
    for r in rows:
        needs_translation = "hypothesis" not in r
        needs_judge = use_judge and not isinstance(r.get("judge_score"), (int, float))
        if not (needs_translation or needs_judge):
            continue
        if max_new and new >= max_new:
            print(f"   stopping after {max_new} new rows (--max-new); run again to continue")
            break
        if needs_translation:
            try:
                hyp, secs = await with_retry(lambda: run_mode("translate", r["text"], model))
            except LLMError as exc:
                if "Daily limit" in str(exc):
                    print(f"   {r['id']}: daily token limit reached; run again later to continue")
                    break
                print(f"   {r['id']}: ERROR {exc}")
                continue
            r.update(hypothesis=hyp, seconds=round(secs, 2), chrf=round(chrf(hyp, r["reference"]), 1))
            new += 1
        if needs_judge:
            try:
                j = await with_retry(lambda: judge(r["text"], r["reference"], r["hypothesis"], judge_model))
                r.update(judge_score=j.get("score"), judge_reason=j.get("reason"))
            except LLMError as exc:
                print(f"   {r['id']}: judge failed ({exc}); it will be re-judged next run")
        save_row(checkpoint, r)
        flag = "  ⚠" if isinstance(r.get("judge_score"), (int, float)) and r["judge_score"] <= 3 else ""
        print(f"   {r['id']:9} chrF={r['chrf']:5.1f}"
              f"{'  judge=' + str(r.get('judge_score')) if use_judge else ''}{flag}  → {r['hypothesis']}")
        await asyncio.sleep(0.3)

    remaining = sum("hypothesis" not in r for r in rows)
    if remaining:
        print(f"\n   PARTIAL: {remaining} of {len(rows)} rows not translated yet")

    scored = [r for r in rows if "chrf" in r]
    judged = [r for r in scored if isinstance(r.get("judge_score"), (int, float))]
    by_cat: dict[str, dict] = defaultdict(lambda: {"chrf": [], "judge": []})
    for r in scored:
        by_cat[r["category"]]["chrf"].append(r["chrf"])
        if r in judged:
            by_cat[r["category"]]["judge"].append(r["judge_score"])
    summary = {
        "n": len(scored),
        "chrf": mean([r["chrf"] for r in scored]),
        "judge": mean([r["judge_score"] for r in judged]),
        # "Correct" = the judge gave 4 or 5: meaning preserved.
        "judge_correct_rate": round(sum(r["judge_score"] >= 4 for r in judged) / len(judged), 3) if judged else None,
        "latency_s": mean([r["seconds"] for r in scored]),
        "by_category": {c: {"chrf": mean(v["chrf"]), "judge": mean(v["judge"]), "n": len(v["chrf"])}
                        for c, v in sorted(by_cat.items())},
    }
    print(f"\n   average chrF: {summary['chrf']}   average latency: {summary['latency_s']} s")
    if judged:
        print(f"   average judge: {summary['judge']} / 5   correct (judge ≥ 4): {summary['judge_correct_rate']:.0%}")
    print("   by category:")
    for c, v in summary["by_category"].items():
        print(f"     {c:18} chrF={v['chrf']:5.1f}" + (f"  judge={v['judge']}" if v["judge"] is not None else ""))
    return summary


async def eval_native(n: int, model: str) -> dict:
    from .native_sample import load_native_sample  # imported lazily: it downloads data

    pairs = load_native_sample(n)
    print(f"\n3) Telugu-script mode with {model} ({len(pairs)} public-dataset pairs)")
    scores = []
    for p in pairs:
        try:
            out, _ = await with_retry(lambda: run_mode("native", p["input"], model))
        except LLMError as exc:
            print(f"   {p['id']}: ERROR {exc}")
            continue
        telugu = out.split("\n")[0].strip()          # first line is the script, then "— English"
        score = round(chrf(telugu, p["reference"]), 1)
        scores.append(score)
        p.update(output=telugu, chrf=score)
        print(f"   chrF={score:5.1f}  {p['input']}  →  {telugu}")
        await asyncio.sleep(0.3)
    print(f"   average Telugu-script chrF: {mean(scores)}")
    return {"n": len(scores), "chrf": mean(scores), "rows": pairs}


# ---------------------------------------------------------------- main
async def main() -> None:
    ap = argparse.ArgumentParser(description="Evaluate Bhashify on the held-out test split")
    ap.add_argument("--model", default=config.DEFAULT_MODEL)
    ap.add_argument("--judge", action="store_true", help="also score with LLM-as-a-judge")
    ap.add_argument("--judge-model", default="qwen/qwen3.8-27b",
                    help="a DIFFERENT model from the one being graded avoids self-preference bias "
                         "(and on Groq it has its own rate-limit quota)")
    ap.add_argument("--native", type=int, default=0, metavar="N", help="also test Telugu-script mode on N pairs")
    ap.add_argument("--limit", type=int, default=0, help="only use the first N test rows (quick runs)")
    ap.add_argument("--ids", default="", help="only these test rows, comma-separated (e.g. frn-04,tg-04)")
    ap.add_argument("--skip-detection", action="store_true")
    ap.add_argument("--no-pivot", action="store_true", help="translate directly, without the Telugu-script step")
    ap.add_argument("--checkpoint", type=Path, default=None,
                    help="save each finished row to this .jsonl file and skip rows already in it")
    ap.add_argument("--only-failing", type=Path, default=None, metavar="RESULTS_JSON",
                    help="only the rows that this earlier results file got wrong (judge <= 3)")
    ap.add_argument("--max-new", type=int, default=0, help="translate at most N new rows this run")
    ap.add_argument("--retrieval-k", type=int, default=config.RETRIEVAL_K,
                    help="similar pool examples per message (0 = off, to measure retrieval's effect)")
    args = ap.parse_args()
    config.FALLBACK_MODEL = ""   # measure the model asked for: never swap in another one on errors
    if config.use_eval_key():
        print("(Gemini calls use GEMINI_EVAL_KEY, not the live site's key)")
    config.RETRIEVAL_K = args.retrieval_k
    config.TRANSLATE_PIVOT = not args.no_pivot

    if config.DEMO_MODE:
        print("Demo mode (no API key): nothing to evaluate. Add GROQ_API_KEY to .env.")
        return

    rows = load_test_rows()
    negatives = load_jsonl(DATA / "negatives.jsonl")
    if args.only_failing:
        wanted = failing_ids(args.only_failing)
        rows = [r for r in rows if r["id"] in wanted]
        print(f"Only the {len(rows)} rows that {args.only_failing.name} got wrong.")
    if args.limit:
        rows, negatives = rows[: args.limit], negatives[: max(3, args.limit // 5)]
    if args.ids:
        wanted_ids = {i.strip() for i in args.ids.split(",") if i.strip()}
        rows = [r for r in rows if r["id"] in wanted_ids]
        print(f"Only the {len(rows)} rows asked for with --ids.")
    drafts = sum(not r.get("reviewed") for r in rows)
    if drafts:
        print(f"Note: {len(rows) - drafts}/{len(rows)} test references were checked by a native speaker; "
              f"the other {drafts} were accepted without review (tools/review_app.py).")

    report: dict = {"model": args.model, "detect_model": config.DETECT_MODEL,
                    "reasoning_effort": config.REASONING_EFFORT, "retrieval_k": config.RETRIEVAL_K, "pivot": config.TRANSLATE_PIVOT, "judge_model": args.judge_model if args.judge else None, "only_failing": args.only_failing.name if args.only_failing else None, "human_reviewed": len(rows) - drafts, "not_reviewed": drafts,
                    "date": time.strftime("%Y-%m-%d %H:%M")}
    if not args.skip_detection:
        report["detection"] = await eval_detection(rows, negatives)
    report["translation"] = await eval_translation(rows, args.model, args.judge, args.judge_model,
                                                   args.checkpoint, args.max_new)
    report["translation"]["complete"] = all("hypothesis" in r for r in rows)
    if args.native:
        report["native"] = await eval_native(args.native, args.model)
    report["rows"] = rows

    out_dir = HERE / "results"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / f"results_{args.model.replace('/', '_')}_{time.strftime('%Y%m%d-%H%M%S')}.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved detailed results to {out.relative_to(HERE.parent)}")


if __name__ == "__main__":
    asyncio.run(main())
