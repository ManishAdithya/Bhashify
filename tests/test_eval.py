"""eval/run_eval.py checkpointing: a run stopped by the daily token limit resumes where it left off."""

import asyncio
import json
import os

os.environ["DEMO_MODE"] = "1"

from eval import run_eval  # noqa: E402
from app.llm import LLMError  # noqa: E402

ROWS = [{"id": f"t{i}", "text": f"msg {i}", "reference": f"reply {i}", "category": "daily_chat"}
        for i in range(4)]


def fresh_rows():
    return [dict(r) for r in ROWS]


def fake(monkeypatch, translated, judged, fail_on=None, judge_fail=False):
    async def run_mode(mode, text, model):
        if text == fail_on:
            raise LLMError("Daily limit reached")
        translated.append(text)
        return text.replace("msg", "reply"), 0.1

    async def judge(src, ref, hyp, model):
        if judge_fail:
            raise LLMError("judge down")
        judged.append(src)
        return {"score": 5, "reason": "same"}

    async def no_sleep(_):
        pass

    monkeypatch.setattr(run_eval, "run_mode", run_mode)
    monkeypatch.setattr(run_eval, "judge", judge)
    monkeypatch.setattr(run_eval.asyncio, "sleep", no_sleep)


def evaluate(rows, ckpt, **kw):
    return asyncio.run(run_eval.eval_translation(rows, "m", True, "j", ckpt, **kw))


def test_daily_limit_stops_and_resume_skips_done_rows(tmp_path, monkeypatch):
    ckpt = tmp_path / "ckpt.jsonl"
    translated, judged = [], []
    fake(monkeypatch, translated, judged, fail_on="msg 2")
    rows = fresh_rows()
    evaluate(rows, ckpt)
    assert translated == ["msg 0", "msg 1"]            # stopped at the daily limit
    assert len(ckpt.read_text(encoding="utf-8").splitlines()) == 2

    translated.clear(), judged.clear()
    fake(monkeypatch, translated, judged)
    rows = fresh_rows()
    result = evaluate(rows, ckpt)
    assert translated == ["msg 2", "msg 3"]            # only the unfinished rows
    assert judged == ["msg 2", "msg 3"]
    assert all(r["judge_score"] == 5 for r in rows)    # earlier rows restored from the checkpoint
    assert result["n"] == 4


def test_failed_judge_is_retried_without_retranslating(tmp_path, monkeypatch):
    ckpt = tmp_path / "ckpt.jsonl"
    translated, judged = [], []
    fake(monkeypatch, translated, judged, judge_fail=True)
    evaluate(fresh_rows(), ckpt)
    assert len(translated) == 4 and judged == []

    translated.clear()
    fake(monkeypatch, translated, judged)
    rows = fresh_rows()
    evaluate(rows, ckpt)
    assert translated == []                            # hypotheses came from the checkpoint
    assert len(judged) == 4


def test_max_new_limits_rows_per_run(tmp_path, monkeypatch):
    translated, judged = [], []
    fake(monkeypatch, translated, judged)
    evaluate(fresh_rows(), tmp_path / "c.jsonl", max_new=3)
    assert len(translated) == 3


def test_checkpoint_later_lines_win(tmp_path):
    ckpt = tmp_path / "c.jsonl"
    ckpt.write_text(json.dumps({"id": "a", "judge_score": None}) + "\n"
                    + json.dumps({"id": "a", "judge_score": 4}) + "\n\n", encoding="utf-8")
    assert run_eval.load_checkpoint(ckpt) == {"a": {"id": "a", "judge_score": 4}}
    assert run_eval.load_checkpoint(None) == {}


def test_failing_ids_picks_low_or_unjudged_rows(tmp_path):
    path = tmp_path / "r.json"
    rows = [{"id": "ok", "hypothesis": "x", "judge_score": 4},
            {"id": "bad", "hypothesis": "x", "judge_score": 2},
            {"id": "unjudged", "hypothesis": "x"},
            {"id": "never_run"}]
    path.write_text(json.dumps({"rows": rows}), encoding="utf-8")
    assert run_eval.failing_ids(path) == {"bad", "unjudged"}
