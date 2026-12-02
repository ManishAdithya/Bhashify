"""
Evaluate translation on a "hard" set of chat messages with their conversation context.

    python -m eval.real_eval data/cache/real_messages.txt --checkpoint eval/results/real_alone.jsonl
    python -m eval.real_eval data/cache/real_messages.txt --context --checkpoint eval/results/real_context.jsonl

Input: a tab-separated file with a header row
    id  category  previous_1 ... previous_n  target  reference_english
Every row has its earlier messages ("A: ...", "B: ..."), then the message to translate, then
the correct English meaning. The number of earlier messages may vary per row.

Without --context the app translates the message alone, as the extension does today. With
--context it also gets the earlier messages. The judge always sees them, because many
references ("sare" = "Okay, I'll give it back") only make sense with the conversation.
Each finished row is saved to --checkpoint, so a run stopped by a rate limit can resume.
The data file stays out of git (data/cache/); only scores go in RESULTS.md.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import time
from collections import defaultdict
from pathlib import Path

from app import config, slang
from app.llm import LLMError, stream_chat
from app.pipeline import prepare

from .run_eval import chrf, judge, with_retry

SPEAKER = re.compile(r"^[A-Z]:\s*")


def load_rows(path: Path) -> list[dict]:
    lines = [l for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    rows = []
    for line in lines[1:]:                                   # skip the header
        cells = [c.strip() for c in line.split("\t")]
        if len(cells) < 4:
            continue
        rid, category, *rest = cells
        *previous, target, reference = rest
        rows.append({"id": rid, "category": category, "previous": [p for p in previous if p],
                     "target": target, "text": SPEAKER.sub("", target), "reference": reference})
    return rows


async def translate(row: dict, model: str, use_context: bool) -> tuple[str, float]:
    start = time.perf_counter()
    prep = await prepare("translate", row["text"], model=model,
                         context=row["previous"] if use_context else None)
    out = "".join([p async for p in stream_chat(prep.messages, model)])
    return out.strip(), time.perf_counter() - start


def judge_source(row: dict) -> str:
    earlier = "\n".join(row["previous"])
    return f"(earlier messages, for context)\n{earlier}\n(message to translate)\n{row['target']}"


async def main() -> None:
    ap = argparse.ArgumentParser(description="Translation accuracy on a hard set with chat context")
    ap.add_argument("data", type=Path)
    ap.add_argument("--model", default=config.DEFAULT_MODEL)
    ap.add_argument("--judge-model", default="qwen/qwen3.8-27b")
    ap.add_argument("--context", action="store_true", help="give the app the earlier messages too")
    ap.add_argument("--checkpoint", type=Path, required=True)
    ap.add_argument("--category", default=None, help="only rows of this category, e.g. short_reply")
    ap.add_argument("--short-note", choices=["current", "v1"], default="current",
                    help="which note goes next to short replies (to compare versions)")
    ap.add_argument("--temperature", type=float, default=None, help="override LLM_TEMPERATURE for this run")
    args = ap.parse_args()
    if args.temperature is not None:
        config.TEMPERATURE = args.temperature
        print(f"(temperature {config.TEMPERATURE})")
    if args.short_note == "v1":
        from app import pipeline
        pipeline.SHORT_REPLY_NOTE = pipeline.SHORT_REPLY_NOTE_V1
        print("(short replies use the first version of the note)")
    config.FALLBACK_MODEL = ""   # measure the model asked for: never swap in another one on errors
    if config.use_eval_key():
        print("(Gemini calls use GEMINI_EVAL_KEY, not the live site's key)")

    rows = load_rows(args.data)
    if args.category:
        rows = [r for r in rows if r["category"] == args.category]
    done = {}
    if args.checkpoint.exists():
        done = {d["id"]: d for d in map(json.loads, args.checkpoint.read_text(encoding="utf-8").splitlines()) if d}
    print(f"{len(rows)} messages, model {args.model}, context {'ON' if args.context else 'off'}, "
          f"{len(done)} already done")

    for row in rows:
        if row["id"] in done and isinstance(done[row["id"]].get("judge_score"), (int, float)):
            continue
        try:
            hyp, secs = await with_retry(lambda: translate(row, args.model, args.context))
            j = await with_retry(lambda: judge(judge_source(row), row["reference"], hyp, args.judge_model))
        except LLMError as exc:
            print(f"   {row['id']}: ERROR {exc}")
            if "Daily limit" in str(exc):
                print("   daily limit reached; run again later to continue")
                break
            continue
        rec = {"id": row["id"], "category": row["category"], "hypothesis": hyp, "seconds": round(secs, 2),
               "chrf": round(chrf(hyp, row["reference"]), 1), "judge_score": j.get("score"),
               "judge_reason": j.get("reason")}
        done[row["id"]] = rec
        with args.checkpoint.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        flag = "  ⚠" if isinstance(rec["judge_score"], (int, float)) and rec["judge_score"] <= 3 else ""
        print(f"   {row['id']} {row['category']:13} judge={rec['judge_score']}{flag}  {row['text']}  →  {hyp}")

    scored = [done[r["id"]] for r in rows if r["id"] in done and isinstance(done[r["id"]].get("judge_score"), (int, float))]
    if not scored:
        return
    by_cat = defaultdict(list)
    for r in scored:
        by_cat[r["category"]].append(r["judge_score"])
    correct = sum(r["judge_score"] >= 4 for r in scored)
    print(f"\ncorrect (judge >= 4): {correct}/{len(scored)} = {correct / len(scored):.1%}"
          + ("" if len(scored) == len(rows) else f"   (PARTIAL: {len(rows) - len(scored)} not done)"))
    for cat, scores in sorted(by_cat.items()):
        ok = sum(s >= 4 for s in scores)
        print(f"   {cat:14} {ok}/{len(scores)} = {ok / len(scores):.0%}   avg {sum(scores) / len(scores):.2f}")
    # A dictionary entry written for a word in this test set makes that row easy: the answer is
    # in the prompt. So rows with a dictionary hit are reported apart from the rest.
    hit = {r["id"] for r in rows if slang.find(r["text"])}
    for name, part in (("with a dictionary hit", [r for r in scored if r["id"] in hit]),
                       ("without", [r for r in scored if r["id"] not in hit])):
        if part:
            ok = sum(r["judge_score"] >= 4 for r in part)
            print(f"   {name:22} {ok}/{len(part)} = {ok / len(part):.0%}")


if __name__ == "__main__":
    asyncio.run(main())
