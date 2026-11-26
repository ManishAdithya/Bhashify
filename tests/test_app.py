"""
Automated tests. Run with:  pytest -q

These run in DEMO mode, so they need no API key and no internet. We test OUR
code (validation, prompt building, streaming format), not the LLM itself —
LLM quality is measured separately by eval/run_eval.py.
"""

import json
import os

os.environ["DEMO_MODE"] = "1"  # must be set before the app is imported

from fastapi.testclient import TestClient  # noqa: E402

from app.detect import detect_language  # noqa: E402
from app.main import app  # noqa: E402
from app.prompts import MODES, build_messages  # noqa: E402
from eval.run_eval import chrf  # noqa: E402

client = TestClient(app)


# ---------------------------------------------------------------- detector
def test_detects_telugu():
    assert detect_language("nenu ninna order chesanu kani inka raledu").language == "Telugu"


def test_detects_hindi():
    assert detect_language("bhai mera refund abhi tak nahi aaya").language == "Hindi"


def test_detects_tamil():
    assert detect_language("enna da romba late, eppo varuva").language == "Tamil"


def test_empty_and_english():
    assert detect_language("").language == "Unknown"
    assert detect_language("please cancel my order today").language == "English"


# ---------------------------------------------------------------- prompts
def test_build_messages_structure():
    msgs = build_messages("translate", "nenu repu vastanu", "Telugu",
                          history=[{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"}])
    assert msgs[0]["role"] == "system"
    assert "Telugu" in msgs[0]["content"]          # detector hint included
    assert msgs[-1] == {"role": "user", "content": "nenu repu vastanu"}
    assert {"role": "user", "content": "hi"} in msgs  # history included
    # system + 2 per few-shot example + 2 history + 1 user
    assert len(msgs) == 1 + 2 * len(MODES["translate"]["examples"]) + 2 + 1


def test_every_mode_builds():
    for mode in MODES:
        assert build_messages(mode, "test")[-1]["content"] == "test"


# ---------------------------------------------------------------- API
def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["demo_mode"] is True


def test_modes_endpoint():
    ids = [m["id"] for m in client.get("/api/modes").json()]
    assert {"translate", "explain", "native", "assistant", "support"} <= set(ids)


def parse_sse(body: str) -> list[tuple[str, dict]]:
    events = []
    for block in body.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.split("\n"))
        events.append((lines["event"], json.loads(lines["data"])))
    return events


def test_stream_event_order():
    r = client.post("/api/translate/stream", json={"text": "nenu repu vastanu", "mode": "translate"})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")
    events = parse_sse(r.text)
    names = [e for e, _ in events]
    assert names[0] == "meta" and names[-1] == "done"
    assert names.count("token") > 3                  # streamed in several pieces
    assert events[0][1]["detection"]["language"] == "Telugu"
    streamed = "".join(d["text"] for e, d in events if e == "token")
    assert streamed == events[-1][1]["text"]         # tokens add up to the final text


def test_validation_errors():
    assert client.post("/api/translate/stream", json={"text": "   "}).status_code == 422
    assert client.post("/api/translate/stream", json={"text": "x" * 5000}).status_code == 422
    assert client.post("/api/translate/stream", json={"text": "hi", "mode": "nope"}).status_code == 400
    assert client.post("/api/translate/stream", json={"text": "hi", "model": "gpt-9000"}).status_code == 400


def test_analyze_demo():
    r = client.post("/api/analyze", json={"text": "naaku refund kavali"})
    assert r.status_code == 200
    a = r.json()["analysis"]
    assert a["intent"] == "refund"
    assert a["language"] == "Telugu"


def test_ui_served():
    r = client.get("/")
    assert r.status_code == 200 and "AIRomanizer" in r.text


# ---------------------------------------------------------------- metric
def test_chrf():
    assert chrf("hello world", "hello world") == 100
    assert chrf("abc", "xyz") == 0
    assert 0 < chrf("I want a refund", "I need a refund") < 100
