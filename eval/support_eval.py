"""
Evaluate the grounded support agent on data/support_questions.jsonl. Needs real API keys.

    python -m eval.support_eval --retrieval-only          # compare the 4 search methods
    python -m eval.support_eval --model gemini-flash-lite-latest --method hybrid
    python -m eval.support_eval --checkpoint eval/results/support.jsonl   # resumable

Two parts:

1. Retrieval (cross-lingual: Telglish question -> English help article). For each
   method in app/kb.py, on the questions that HAVE an answer:
     hit@1     the top article is a correct one
     recall@3  a correct article is among the 3 given to the agent
     MRR       mean of 1/rank of the first correct article (1 = always first)

2. Answers (hallucination). The full support pipeline answers every question, then:
     answerable questions:   did it cite a correct article? did it wrongly decline?
                             a judge model checks every claim against the articles
                             it was given ("grounded") and whether it answers the
                             question correctly ("correct")
     unanswerable questions: did it decline? If not, that's a hallucination risk,
                             and the judge checks whether it invented facts.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import time
from collections import defaultdict
from pathlib import Path

from app import config
from app.kb import METHODS, get_kb, translate_query
from app.llm import LLMError, complete_json, stream_chat
from app.pipeline import prepare
from app.support import cited_ids, declined, reply_part

from .run_eval import load_jsonl, with_retry

HERE = Path(__file__).resolve().parent
QUESTIONS = HERE.parent / "data" / "support_questions.jsonl"

JUDGE_PROMPT = """You check a customer-support reply for hallucinations.
The agent was told to use ONLY the help-centre articles below, and to say it has no
information when they don't answer the question.

ARTICLES THE AGENT WAS GIVEN:
{articles}

CUSTOMER QUESTION (romanized Telugu, may mix English): {question}
WHAT A CORRECT ANSWER CONTAINS (written by the test author): {expected}

AGENT REPLY:
{reply}

Check every factual claim in the reply (steps, time limits, fees, amounts, rules, contact
details). A claim is supported only if an article above states it. Politeness, empathy and
"contact support from Help in the app" need no support.
Return JSON:
{{"grounded": <true if every factual claim is supported by the articles>,
  "unsupported": ["<each claim not in the articles>", ...],
  "correct": <true if the reply gives what a correct answer contains (for a question the
              articles can't answer: true if it says it has no information and invents nothing)>,
  "reason": "<one short sentence>"}}"""


def load_questions(path: Path = QUESTIONS) -> list[dict]:
    return [q for q in load_jsonl(path) if q.get("status") != "rejected"]


# ---------------------------------------------------------------- 1. retrieval
async def eval_retrieval(questions: list[dict], methods: list[str], model: str, k: int = 3) -> dict:
    kb = get_kb()
    answerable = [q for q in questions if q["gold"]]
    print(f"\n1) Retrieval on {len(answerable)} answerable questions, {len(kb.articles)} articles")
    english: dict[str, str] = {}
    if {"translate", "hybrid"} & set(methods):
        for q in answerable:
            english[q["id"]] = await with_retry(lambda: translate_query(q["text"], model))
            await asyncio.sleep(0.2)
    report = {}
    for method in methods:
        hits1 = rec = rr = 0.0
        misses = []
        for q in answerable:
            hits = await with_retry(lambda: kb.search(q["text"], method, 10, english=english.get(q["id"]),
                                                      model=model))
            ids = [h.id for h in hits]
            rank = next((i + 1 for i, d in enumerate(ids) if d in q["gold"]), None)
            hits1 += rank == 1
            rec += bool(rank and rank <= k)
            rr += 1 / rank if rank else 0.0
            if not rank or rank > k:
                misses.append({"id": q["id"], "got": ids[:k], "gold": q["gold"], "english": english.get(q["id"])})
        n = len(answerable)
        report[method] = {"hit@1": round(hits1 / n, 3), f"recall@{k}": round(rec / n, 3),
                          "mrr": round(rr / n, 3), "misses": misses}
        print(f"   {method:10} hit@1 {hits1 / n:6.1%}   recall@{k} {rec / n:6.1%}   MRR {rr / n:.3f}"
              f"   misses: {', '.join(m['id'] for m in misses) or '-'}")
    return report


# ---------------------------------------------------------------- 2. answers
async def answer(q: dict, model: str) -> dict:
    start = time.perf_counter()
    prep = await prepare("support", q["text"], model=model)
    reply = "".join([p async for p in stream_chat(prep.messages, model)]).strip()
    return {"reply": reply, "given": [h.id for h in prep.sources], "retrieval": prep.retrieval,
            "english": prep.english, "seconds": round(time.perf_counter() - start, 2),
            "articles": "\n\n".join(f"[{h.id}] {h.title}\n{h.text}" for h in prep.sources)}


async def judge(q: dict, r: dict, judge_model: str) -> dict:
    msg = [{"role": "user", "content": JUDGE_PROMPT.format(
        articles=r["articles"] or "(none)", question=q["text"], expected=q["expected"],
        reply=reply_part(r["reply"]))}]
    return await complete_json(msg, judge_model)


def score(q: dict, r: dict) -> dict:
    cited = cited_ids(r["reply"])
    return {"cited": cited, "declined": declined(r["reply"]),
            "cited_gold": bool(set(cited) & set(q["gold"])),
            "cited_not_given": [c for c in cited if c not in r["given"]]}


async def eval_answers(questions: list[dict], model: str, judge_model: str,
                       checkpoint: Path | None) -> dict:
    done = {}
    if checkpoint and checkpoint.exists():
        done = {d["id"]: d for d in load_jsonl(checkpoint)}
    print(f"\n2) Answers with {model}, judged by {judge_model} ({len(questions)} questions"
          + (f", {len(done)} already in {checkpoint.name}" if done else "") + ")")
    rows = []
    for q in questions:
        row = done.get(q["id"])
        if row is None or "judge" not in row:
            try:
                r = row or {"id": q["id"], **await with_retry(lambda: answer(q, model))}
                r.update(score(q, r))
                try:
                    r["judge"] = await with_retry(lambda: judge(q, r, judge_model))
                except LLMError as exc:
                    print(f"   {q['id']}: judge failed ({exc}); re-judged next run")
            except LLMError as exc:
                if "Daily limit" in str(exc):
                    print(f"   {q['id']}: daily limit reached; run again later to continue")
                    break
                print(f"   {q['id']}: ERROR {exc}")
                continue
            row = r
            if checkpoint:
                with checkpoint.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
            await asyncio.sleep(0.3)
        rows.append(row)
        j = row.get("judge") or {}
        kind = "ans" if q["gold"] else "n/a"
        flags = ("declined" if row["declined"] else f"cited {','.join(row['cited']) or 'nothing'}")
        bad = "" if j.get("grounded", True) and j.get("correct", True) else "  ⚠"
        print(f"   {q['id']} [{kind}] {flags:22} grounded={j.get('grounded')} correct={j.get('correct')}{bad}")

    qmap = {q["id"]: q for q in questions}
    ans = [r for r in rows if qmap[r["id"]]["gold"]]
    unans = [r for r in rows if not qmap[r["id"]]["gold"]]
    judged = lambda rs: [r for r in rs if isinstance(r.get("judge"), dict)]  # noqa: E731
    rate = lambda rs, f: round(sum(map(f, rs)) / len(rs), 3) if rs else None  # noqa: E731
    report = {
        "n_answerable": len(ans), "n_unanswerable": len(unans),
        "answerable": {
            "correct": rate(judged(ans), lambda r: bool(r["judge"].get("correct"))),
            "grounded": rate(judged(ans), lambda r: bool(r["judge"].get("grounded"))),
            "cited_correct_article": rate(ans, lambda r: r["cited_gold"]),
            "wrongly_declined": rate(ans, lambda r: r["declined"]),
        },
        "unanswerable": {
            "declined": rate(unans, lambda r: r["declined"]),
            "grounded": rate(judged(unans), lambda r: bool(r["judge"].get("grounded"))),
        },
        "latency_s": round(sum(r["seconds"] for r in rows) / len(rows), 2) if rows else None,
        "complete": len(rows) == len(questions),
    }
    by_cat: dict[str, list] = defaultdict(list)
    for r in judged(ans):
        by_cat[qmap[r["id"]]["category"]].append(bool(r["judge"].get("correct")))
    report["answerable"]["correct_by_category"] = {c: f"{sum(v)}/{len(v)}" for c, v in sorted(by_cat.items())}
    a, u = report["answerable"], report["unanswerable"]
    print(f"\n   answerable ({len(ans)}): correct {a['correct']}, grounded {a['grounded']}, "
          f"cited a correct article {a['cited_correct_article']}, wrongly declined {a['wrongly_declined']}")
    print(f"   unanswerable ({len(unans)}): declined {u['declined']}, grounded {u['grounded']}")
    return {"summary": report, "rows": rows}


async def main() -> None:
    ap = argparse.ArgumentParser(description="Evaluate the grounded support agent")
    ap.add_argument("--model", default=config.DEFAULT_MODEL)
    ap.add_argument("--judge-model", default="qwen/qwen3.8-27b")
    ap.add_argument("--method", default=None, choices=METHODS, help="retrieval method for part 2")
    ap.add_argument("--methods", default=",".join(METHODS), help="methods to compare in part 1")
    ap.add_argument("--retrieval-only", action="store_true")
    ap.add_argument("--skip-retrieval", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--checkpoint", type=Path, default=None)
    args = ap.parse_args()
    config.FALLBACK_MODEL = ""   # measure the model asked for: never swap in another one on errors
    if config.use_eval_key():
        print("(Gemini calls use GEMINI_EVAL_KEY, not the live site's key)")
    if config.DEMO_MODE:
        print("Demo mode (no API key): nothing to evaluate.")
        return
    if args.method:
        config.SUPPORT_RETRIEVAL = args.method
    questions = load_questions()
    if args.limit:
        questions = questions[: args.limit]
    report: dict = {"model": args.model, "judge_model": args.judge_model, "embed_model": config.EMBED_MODEL,
                    "date": time.strftime("%Y-%m-%d %H:%M"), "n_questions": len(questions)}
    if not args.skip_retrieval:
        methods = [m for m in args.methods.split(",") if m]
        if not config.GEMINI_API_KEY:
            methods = [m for m in methods if m not in ("embed", "hybrid")]
        report["retrieval"] = await eval_retrieval(questions, methods, args.model)
    if not args.retrieval_only:
        from app.kb import default_method
        report["answer_retrieval"] = default_method()
        report["answers"] = await eval_answers(questions, args.model, args.judge_model, args.checkpoint)
    out = HERE / "results" / f"support_{args.model.replace('/', '_')}_{time.strftime('%Y%m%d-%H%M%S')}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved to {out.relative_to(HERE.parent)}")


if __name__ == "__main__":
    asyncio.run(main())
