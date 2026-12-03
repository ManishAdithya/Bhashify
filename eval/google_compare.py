"""
Grade Google Translate on the same test sets, with the same judge, and compare with Bhashify.

    python -m eval.google_compare --google DIR

DIR holds one file per set, made by pasting each message on its own into
translate.google.com (auto-detect, or Telugu with --tag te -> English): test140.google.jsonl, hard100.google.jsonl,
user14.google.jsonl, each line {"id", "text", "google"}. Google's answers are graded exactly
like Bhashify's: the same judge model and prompt, the same reference meanings, and (for chat
messages) the same earlier messages shown to the judge. Google itself never sees them: a
person pasting one message into Google Translate doesn't give it the chat either.

Bhashify's scores come from its saved runs (--bhashify-*), so both are graded the same way.
"""

from __future__ import annotations

import argparse
import asyncio
import json
from collections import defaultdict
from pathlib import Path

from app import config
from app.llm import LLMError

from .real_eval import judge_source, load_rows
from .run_eval import judge, load_test_rows, with_retry

ROOT = Path(__file__).resolve().parent.parent


def load_jsonl(p: Path) -> dict[str, dict]:
    rows = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    return {r["id"]: r for r in rows}


async def grade(set_name: str, google: dict[str, dict], out: Path, judge_model: str) -> dict[str, dict]:
    if set_name == "test140":
        rows = {r["id"]: {"src": r["text"], "ref": r["reference"], "cat": r["category"]} for r in load_test_rows()}
    else:
        path = ROOT / "data" / "cache" / ("real_messages.txt" if set_name == "hard100" else "user_chats.txt")
        rows = {r["id"]: {"src": judge_source(r), "ref": r["reference"], "cat": r["category"]} for r in load_rows(path)}
    done = load_jsonl(out) if out.exists() else {}
    for i, g in google.items():
        if i in done or i not in rows:
            continue
        hyp = g["google"] or "(no translation)"
        try:
            j = await with_retry(lambda: judge(rows[i]["src"], rows[i]["ref"], hyp, judge_model))
        except LLMError as exc:
            print(f"   {i}: ERROR {exc}")
            if "Daily limit" in str(exc):
                break
            continue
        rec = {"id": i, "category": rows[i]["cat"], "text": g["text"], "google": hyp,
               "judge_score": j.get("score"), "judge_reason": j.get("reason")}
        done[i] = rec
        with out.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return done


def ok(r: dict) -> bool:
    return isinstance(r.get("judge_score"), (int, float)) and r["judge_score"] >= 4


def report(name: str, google: dict[str, dict], bhashify: dict[str, dict]) -> None:
    ids = [i for i in google if i in bhashify]
    if not ids:
        print(f"\n{name}: nothing graded yet")
        return
    g, b = sum(ok(google[i]) for i in ids), sum(ok(bhashify[i]) for i in ids)
    print(f"\n{name}: Google {g}/{len(ids)} = {g / len(ids):.0%}   Bhashify {b}/{len(ids)} = {b / len(ids):.0%}")
    cats = defaultdict(lambda: [0, 0, 0])
    for i in ids:
        c = cats[google[i]["category"]]
        c[0] += ok(google[i]); c[1] += ok(bhashify[i]); c[2] += 1
    for cat, (gc, bc, n) in sorted(cats.items()):
        print(f"   {cat:18} Google {gc:>3}/{n}   Bhashify {bc:>3}/{n}")
    only_b = [i for i in ids if ok(bhashify[i]) and not ok(google[i])]
    only_g = [i for i in ids if ok(google[i]) and not ok(bhashify[i])]
    print(f"   right only with Bhashify: {len(only_b)}   right only with Google: {len(only_g)}")


async def main() -> None:
    ap = argparse.ArgumentParser(description="Google Translate vs Bhashify on the same tests")
    ap.add_argument("--google", type=Path, required=True, help="folder with the *.google.jsonl files")
    ap.add_argument("--tag", default="", help="e.g. te: grades go to google_te_*.jsonl (Google run with Telugu selected)")
    ap.add_argument("--judge-model", default="qwen/qwen3.8-27b")
    ap.add_argument("--bhashify-test140", type=Path, default=ROOT / "eval/results/full_v3.jsonl")
    ap.add_argument("--bhashify-hard100", type=Path, default=ROOT / "eval/results/real_v4_context.jsonl")
    ap.add_argument("--bhashify-user14", type=Path, default=ROOT / "eval/results/user_v4.jsonl")
    args = ap.parse_args()
    config.FALLBACK_MODEL = ""
    for name in ("test140", "hard100", "user14"):
        src = args.google / f"{name}.google.jsonl"
        if not src.exists():
            continue
        graded = await grade(name, load_jsonl(src), ROOT / f"eval/results/google_{args.tag + '_' if args.tag else ''}{name}.jsonl", args.judge_model)
        report(name, graded, load_jsonl(getattr(args, f"bhashify_{name}")))


if __name__ == "__main__":
    asyncio.run(main())
