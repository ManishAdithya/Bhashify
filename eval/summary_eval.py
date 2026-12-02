"""
Evaluate chat summaries: do they keep the facts that matter, get them right, and invent nothing?

    python -m eval.summary_eval --checkpoint eval/results/summary.jsonl

Data: data/summary_chats.jsonl. Each chat has its messages, the facts a good summary must
contain ("facts"), chatter that should stay out of the important list ("leave_out") and what
the chat tests (a corrected date, a buried detail, nothing important at all...).

For each chat, the app's own summarizer writes the summary; then a DIFFERENT model (the
judge) reads the chat, the summary and the fact list, and returns for every fact:
  yes      the summary states it correctly
  partly   it's there but incomplete (e.g. the date without the time)
  no       missing
  wrong    the summary states it, but wrongly (a wrong date, the old value after a correction)
plus every claim in the summary the chat doesn't support (invented details), and every
left-out topic that wrongly appears among the important details.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import time
from datetime import datetime
from pathlib import Path

from app import config
from app.llm import LLMError, complete_json
from app.summarize import ChatLine, summarize, summary_model

from .run_eval import with_retry

DATA = Path(__file__).resolve().parent.parent / "data" / "summary_chats.jsonl"

JUDGE_SYSTEM = """You check an English summary of a WhatsApp group chat against the chat itself.
The chat is in romanized Telugu mixed with English (Telglish). Be strict and literal.

You get: the chat (one message per line with its date and time), the summary, a numbered list
of FACTS the summary should contain, and topics that should NOT be among the important details.

Return ONE JSON object:
{
  "facts": [{"n": 1, "verdict": "yes|partly|no|wrong", "note": "short reason"}],
  "unsupported": ["each claim in the summary that the chat does not support (invented or wrong details), quoted briefly"],
  "noise": ["each listed leave-out topic that appears among the summary's important details or action items"]
}

Verdicts:
- "yes": the summary states the fact correctly. Wording may differ; dates may be written
  differently ("Sat 28 Nov" = "Saturday 28 November"). Extra correct detail is fine.
- "partly": the core is there but a key part is missing (the amount, the time, the deadline).
- "no": the fact is missing.
- "wrong": the summary states it but gets something wrong: a wrong date or weekday, the old
  value after the chat corrected it, a different amount, the wrong person.
"unsupported": only real errors or inventions, not paraphrases or reasonable inferences
(resolving "repu" to the next day's date is correct, not an invention). Details that come
from the chat's NAME are not inventions. Empty list if none.
Dates: "tomorrow (Sunday 29 Nov)" is correct if Sunday 29 Nov is right; judge the date given.
"noise": only count IMPORTANT and ACTION lines. The OVERVIEW and "CHATTER (left out)" lines may
mention the chatter: that is where it belongs, so it is not noise.
"""


def load_chats(path: Path = DATA) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def to_lines(c: dict) -> list[ChatLine]:
    return [ChatLine(m["id"], datetime.strptime(m["time"], "%Y-%m-%d %H:%M"), m["sender"], m["text"])
            for m in c["messages"]]


def render_summary(s: dict) -> str:
    out = [f"OVERVIEW: {s.get('overview', '')}"]
    for i in s.get("important") or []:
        out.append(f"IMPORTANT ({i.get('kind', '')}): {i.get('detail', '')} [{i.get('who', '')}, {i.get('when', '')}]")
    for w in s.get("who_said_what") or []:
        for p in w.get("points") or []:
            out.append(f"WHO SAID: {w.get('sender', '')}: {p}")
    for a in s.get("action_items") or []:
        out.append(f"ACTION: {a}")
    if s.get("chatter"):
        out.append(f"CHATTER (left out): {s['chatter']}")
    return "\n".join(out)


def judge_prompt(c: dict, summary: dict) -> list[dict]:
    chat = "\n".join(f"[{m['time']}] {m['sender']}: {m['text']}" for m in c["messages"])
    day = datetime.strptime(c["messages"][0]["time"], "%Y-%m-%d %H:%M").strftime("%A %d %B %Y")
    facts = "\n".join(f"{i}. {f['fact']}" for i, f in enumerate(c["facts"], 1)) or "(none: nothing important was said)"
    leave = "\n".join(f"- {t}" for t in c["leave_out"]) or "(none)"
    user = (f"CHAT NAME: {c['chat']}\nCHAT (it starts on {day}):\n{chat}\n\nSUMMARY:\n{render_summary(summary)}\n\n"
            f"FACTS:\n{facts}\n\nSHOULD NOT BE IMPORTANT:\n{leave}")
    return [{"role": "system", "content": JUDGE_SYSTEM}, {"role": "user", "content": user}]


def verdicts(rec: dict) -> list[str]:
    """One verdict per fact, in order; a fact the judge skipped counts as missing."""
    # The judge sometimes misspells the key ("verdet", "verict"): take any key that starts with "ver".
    by_n = {f.get("n"): next((str(v).lower() for k, v in f.items() if k.startswith("ver")), None)
            for f in rec["judge"].get("facts", []) if isinstance(f, dict)}
    return [by_n.get(i) if by_n.get(i) in ("yes", "partly", "no", "wrong") else "no" for i in range(1, len(rec["facts"]) + 1)]


def score(rec: dict) -> dict:
    v = verdicts(rec)
    n = len(rec["facts"])
    return {"n": n, "yes": v.count("yes"), "partly": v.count("partly"), "no": v.count("no"), "wrong": v.count("wrong"),
            "unsupported": len(rec["judge"].get("unsupported") or []), "noise": len(rec["judge"].get("noise") or [])}


async def main() -> None:
    ap = argparse.ArgumentParser(description="Summary quality: kept facts, wrong facts, invented details")
    ap.add_argument("--data", type=Path, default=DATA)
    ap.add_argument("--judge-model", default="qwen/qwen3.8-27b")
    ap.add_argument("--checkpoint", type=Path, required=True)
    ap.add_argument("--ids", default="", help="only these chats, comma-separated")
    args = ap.parse_args()
    config.FALLBACK_MODEL = ""   # measure the model asked for: never swap in another one on errors
    if config.use_eval_key():
        print("(Gemini calls use GEMINI_EVAL_KEY, not the live site's key)")

    chats = load_chats(args.data)
    if args.ids:
        chats = [c for c in chats if c["id"] in {i.strip() for i in args.ids.split(",")}]
    done = {}
    if args.checkpoint.exists():
        done = {d["id"]: d for d in map(json.loads, args.checkpoint.read_text(encoding="utf-8").splitlines()) if d}
    print(f"{len(chats)} chats, summarizer {summary_model()}, judge {args.judge_model}, {len(done)} already done")

    for c in chats:
        if c["id"] in done:
            continue
        try:
            t0 = time.perf_counter()
            summary = await with_retry(lambda: summarize(to_lines(c), c["chat"]))
            secs = time.perf_counter() - t0
            verdict = await with_retry(lambda: complete_json(judge_prompt(c, summary), args.judge_model, fallback=False))
        except LLMError as exc:
            print(f"   {c['id']}: ERROR {exc}")
            if "Daily limit" in str(exc):
                print("   daily limit reached; run again later to continue")
                break
            continue
        rec = {"id": c["id"], "tests": c["tests"], "facts": c["facts"], "summary": summary, "judge": verdict, "seconds": round(secs, 1)}
        done[c["id"]] = rec
        with args.checkpoint.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        s = score(rec)
        flag = "  ⚠" if s["no"] or s["wrong"] or s["unsupported"] else ""
        print(f"   {c['id']}  facts {s['yes']}/{s['n']} (partly {s['partly']}, missing {s['no']}, wrong {s['wrong']})"
              f"  invented {s['unsupported']}  noise {s['noise']}{flag}   [{', '.join(c['tests'])}]")
        notes = {f.get("n"): f.get("note", "") for f in rec["judge"].get("facts", []) if isinstance(f, dict)}
        for i, (f, v) in enumerate(zip(c["facts"], verdicts(rec)), 1):
            if v != "yes":
                print(f"        {v:6} {f['fact'][:80]}  ({str(notes.get(i) or 'not judged')[:90]})")
        for u in rec["judge"].get("unsupported") or []:
            print(f"        invented: {u[:120]}")

    recs = [done[c["id"]] for c in chats if c["id"] in done]
    if not recs:
        return
    tot = {k: sum(score(r)[k] for r in recs) for k in ("n", "yes", "partly", "no", "wrong", "unsupported", "noise")}
    recall = (tot["yes"] + 0.5 * tot["partly"]) / max(1, tot["n"])
    clean = sum(score(r)["unsupported"] == 0 for r in recs)
    print(f"\nfacts kept: {tot['yes']}/{tot['n']} fully, {tot['partly']} partly  →  recall {recall:.1%}"
          + ("" if len(recs) == len(chats) else f"   (PARTIAL: {len(chats) - len(recs)} chats not done)"))
    print(f"facts missing: {tot['no']}   facts stated wrongly: {tot['wrong']}")
    print(f"summaries with no invented detail: {clean}/{len(recs)}   (invented claims in total: {tot['unsupported']})")
    print(f"chatter that leaked into the important details: {tot['noise']}")


if __name__ == "__main__":
    asyncio.run(main())
