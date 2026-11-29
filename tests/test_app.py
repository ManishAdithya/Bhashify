"""
Automated tests. Run with:  pytest -q

These run in DEMO mode, so they need no API key and no internet. We test OUR
code (validation, prompt building, streaming format, error handling), not the
LLM itself — LLM quality is measured separately by eval/run_eval.py.
"""

import json
import os

os.environ["DEMO_MODE"] = "1"  # must be set before the app is imported

from fastapi.testclient import TestClient  # noqa: E402

from app import detect as detect_module  # noqa: E402
from app.detect import _from_json  # noqa: E402
from app.llm import LLMError  # noqa: E402
from app.main import app  # noqa: E402
from app.prompts import MODES, UNSUPPORTED_REPLY, build_detect_messages, build_messages  # noqa: E402
from eval.run_eval import chrf  # noqa: E402

client = TestClient(app)


# ---------------------------------------------------------------- detection parsing
def test_detection_label_telglish_with_dialect():
    d = _from_json({"language": "Telugu", "is_telugu": True, "script": "roman",
                    "code_mixed": True, "dialect": "telangana"})
    assert d.is_telugu and d.label == "Telglish · Telangana"


def test_detection_label_not_telugu():
    d = _from_json({"language": "hindi", "is_telugu": False, "script": "roman",
                    "code_mixed": True, "dialect": "unknown"})
    assert not d.is_telugu and d.label == "Hindi (not supported)"


def test_detection_tolerates_messy_json():
    # Small models sometimes skip keys or invent values: we must not crash.
    d = _from_json({"language": "Telugu", "script": "latin", "dialect": "hyderabadi"})
    assert d.is_telugu and d.script == "roman" and d.dialect == "unknown"


def test_detect_prompt_has_examples_and_input_last():
    msgs = build_detect_messages("em ra")
    assert msgs[0]["role"] == "system" and msgs[-1] == {"role": "user", "content": "em ra"}


# ---------------------------------------------------------------- prompts
def test_build_messages_structure():
    msgs = build_messages("translate", "nenu repu vastanu",
                          history=[{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"}])
    assert msgs[0]["role"] == "system"
    assert msgs[-1] == {"role": "user", "content": "nenu repu vastanu"}
    assert {"role": "user", "content": "hi"} in msgs  # history included
    # system + 2 per few-shot example + 2 history + 1 user
    assert len(msgs) == 1 + 2 * len(MODES["translate"]["examples"]) + 2 + 1


def test_every_mode_is_telugu_only():
    for mode, cfg in MODES.items():
        assert build_messages(mode, "test")[-1]["content"] == "test"
        assert UNSUPPORTED_REPLY in cfg["system"], mode  # every mode knows to refuse non-Telugu


# ---------------------------------------------------------------- API
def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["demo_mode"] is True


def test_modes_endpoint():
    ids = [m["id"] for m in client.get("/api/modes").json()]
    assert {"translate", "explain", "native", "assistant", "support"} <= set(ids)


def test_detect_endpoint_demo():
    r = client.post("/api/detect", json={"text": "నేను రేపు వస్తాను"})
    assert r.status_code == 200
    assert r.json()["is_telugu"] is True and r.json()["script"] == "telugu"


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
    assert names.count("detect") == 1                # parallel detection sent exactly once
    detection = next(d for e, d in events if e == "detect")
    assert detection["is_telugu"] is True
    streamed = "".join(d["text"] for e, d in events if e == "token")
    assert streamed == events[-1][1]["text"]         # tokens add up to the final text


def test_stream_survives_detection_failure(monkeypatch):
    async def broken(text):
        raise LLMError("detector down")
    monkeypatch.setattr(detect_module, "detect", broken)
    events = parse_sse(client.post("/api/translate/stream", json={"text": "nenu repu vastanu"}).text)
    names = [e for e, _ in events]
    assert names[-1] == "done" and "error" not in names   # the answer still arrives
    assert next(d for e, d in events if e == "detect")["error"] == "detector down"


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
    assert a["is_telugu"] is True


def test_ui_served():
    r = client.get("/")
    assert r.status_code == 200 and "Bhashify" in r.text


# ---------------------------------------------------------------- metric
def test_chrf():
    assert chrf("hello world", "hello world") == 100
    assert chrf("abc", "xyz") == 0
    assert 0 < chrf("I want a refund", "I need a refund") < 100


# ---------------------------------------------------------------- provider error messages
class _FakeRateLimitError(Exception):
    """Shaped like the OpenAI SDK's error: a short message, details in .body."""
    def __init__(self, body):
        super().__init__("Error code: 429")
        self.body = body


def test_daily_limit_detected_from_error_body():
    from app.llm import _friendly_error
    gemini = _FakeRateLimitError([{"error": {"code": 429, "message":
        "Quota exceeded ... Generate content requests per day limit exceeded on Free Tier."}}])
    assert _friendly_error(gemini).startswith("Daily limit")
    minute = _FakeRateLimitError({"error": {"message": "Rate limit reached for requests per minute"}})
    assert _friendly_error(minute).startswith("Rate limit hit")
