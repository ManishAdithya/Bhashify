"""Chat summaries (app/summarize.py), the /api/summarize endpoint and the extension download."""

import asyncio
import io
import json
import os
import zipfile
from datetime import datetime

os.environ["DEMO_MODE"] = "1"  # must be set before the app is imported

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import config, summarize as summarize_module  # noqa: E402
from app.llm import LLMError  # noqa: E402
from app.main import app  # noqa: E402
from app.summarize import ChatLine, _clean, split_parts  # noqa: E402

client = TestClient(app)


def line(i: int, text: str = "repu lab cancel anta", sender: str = "Ravi") -> ChatLine:
    return ChatLine(f"m{i}", datetime(2026, 11, 27, 9, i), sender, text)


# ---------------------------------------------------------------- pure functions
def test_render_has_id_weekday_and_sender():
    assert line(5).render() == "[m5 | Fri 27 Nov 2026 09:05] Ravi: repu lab cancel anta"


def test_split_parts_respects_size_and_order():
    lines = [line(i, "x" * 40) for i in range(10)]
    parts = split_parts(lines, max_chars=200)
    assert all(len(p) >= 1 for p in parts) and len(parts) > 1
    assert [l.id for p in parts for l in p] == [l.id for l in lines]          # nothing lost or reordered
    assert all(sum(len(l.render()) + 1 for l in p) <= 200 for p in parts)


def test_split_parts_keeps_a_long_message_whole():
    parts = split_parts([line(1, "y" * 500)], max_chars=100)
    assert len(parts) == 1 and len(parts[0]) == 1


def test_clean_drops_unknown_refs_kinds_and_bad_items():
    raw = {
        "overview": "  Lab   cancelled. ",
        "important": [
            {"detail": "Lab cancelled", "kind": "EVENT", "who": "Ravi", "when": "Fri", "refs": ["m1", "m99", 3]},
            {"detail": "Odd kind", "kind": "gossip", "refs": []},
            {"detail": ""},
            "not a dict",
        ],
        "who_said_what": [{"sender": "Ravi", "points": ["a", "b", "c", "d"]}, {"sender": "", "points": ["x"]}],
        "action_items": ["Submit record", ""],
    }
    out = _clean(raw, {"m1", "m2"})
    assert out["overview"] == "Lab cancelled."
    assert out["important"][0] == {"detail": "Lab cancelled", "kind": "event", "who": "Ravi", "when": "Fri", "refs": ["m1"]}
    assert out["important"][1]["kind"] == "other"
    assert len(out["important"]) == 2
    assert out["who_said_what"] == [{"sender": "Ravi", "points": ["a", "b", "c"]}]
    assert out["action_items"] == ["Submit record"]
    assert out["chatter"] == ""
    assert out["left_out"] == []


def test_clean_left_out_groups_keep_only_real_messages():
    raw = {"left_out": [
        {"topic": " Jokes about the   canteen ", "refs": ["m2", "m77"]},
        {"topic": "Only unknown ids", "refs": ["m99"]},
        {"topic": "", "refs": ["m1"]},
        "junk",
    ]}
    assert _clean(raw, {"m1", "m2"})["left_out"] == [{"topic": "Jokes about the canteen", "refs": ["m2"]}]


def test_summarize_merges_parts(monkeypatch):
    """Several parts: one call per part, then one merge call."""
    calls = []

    async def fake_json(messages, model=None, max_tokens=None, fallback=True):
        calls.append(messages[0]["content"][:20])
        return {"overview": f"call {len(calls)}", "important": [{"detail": "d", "kind": "event", "refs": ["m1"]}]}

    monkeypatch.setattr(config, "DEMO_MODE", False)
    monkeypatch.setattr(config, "SUMMARY_CHUNK_CHARS", 120)
    monkeypatch.setattr(config, "SUMMARY_MAX_PARTS", 10)
    monkeypatch.setattr(summarize_module, "complete_json", fake_json)
    result = asyncio.run(summarize_module.summarize([line(i, "z" * 60) for i in range(3)], model="openai/gpt-oss-120b"))
    assert result["parts"] == 3 and len(calls) == 4             # 3 parts + 1 merge
    assert calls[-1] == summarize_module.MERGE_SYSTEM[:20]
    assert result["overview"] == "call 4" and result["messages"] == 3


def test_summarize_refuses_too_many_parts(monkeypatch):
    monkeypatch.setattr(config, "DEMO_MODE", False)
    monkeypatch.setattr(config, "SUMMARY_CHUNK_CHARS", 100)
    monkeypatch.setattr(config, "SUMMARY_MAX_PARTS", 2)
    with pytest.raises(LLMError, match="shorter time range"):
        asyncio.run(summarize_module.summarize([line(i, "z" * 80) for i in range(5)], model="openai/gpt-oss-120b"))


# ---------------------------------------------------------------- endpoint
def payload(**extra):
    msgs = [
        {"id": "m1", "time": "2026-11-27T08:00", "sender": "Ravi", "text": "early"},
        {"id": "m2", "time": "2026-11-27T09:12", "sender": "Ravi", "text": "repu lab cancel anta"},
        {"id": "m3", "time": "2026-11-27T10:02", "sender": "Priya", "text": "fee last date 30th"},
        {"id": "m4", "time": "2026-11-27T10:30", "sender": "Kiran", "text": "   "},
    ]
    return {"chat": "CSE-B", "messages": msgs, **extra}


def test_summarize_endpoint_filters_by_period():
    r = client.post("/api/summarize", json=payload(start="2026-11-27T09:00", end="2026-11-27T11:00"))
    assert r.status_code == 200
    body = r.json()
    assert body["messages"] == 2 and body["senders"] == 2      # m1 too early, m4 empty
    assert body["important"][0]["refs"] == ["m3"]              # demo: the latest message
    assert set(body) >= {"overview", "important", "who_said_what", "action_items", "chatter", "left_out", "latency_ms"}
    assert body["left_out"] == [{"topic": "(demo mode) the other messages", "refs": ["m2"]}]


def test_summarize_endpoint_empty_period():
    r = client.post("/api/summarize", json=payload(start="2026-11-28T00:00", end="2026-11-28T23:59"))
    assert r.status_code == 200 and r.json()["overview"] == "No messages in this period."


def test_summarize_endpoint_validates_input():
    bad = payload()
    bad["messages"][0]["time"] = "yesterday"
    assert client.post("/api/summarize", json=bad).status_code == 422
    assert client.post("/api/summarize", json=payload(model="nope")).status_code == 400


# ---------------------------------------------------------------- extension download
def test_extension_zip_points_at_this_server():
    r = client.get("/download/bhashify-extension.zip")
    assert r.status_code == 200 and r.headers["content-type"] == "application/zip"
    z = zipfile.ZipFile(io.BytesIO(r.content))
    names = set(z.namelist())
    for f in ("manifest.json", "background.js", "content.js", "parse.js", "sidepanel.html",
              "sidepanel.js", "api.js", "config.js", "icons/icon128.png"):
        assert f in names
    # TestClient's host is "testserver": the zip must call it and be allowed to.
    assert 'DEFAULT_SERVER = "https://testserver"' in z.read("config.js").decode()
    manifest = json.loads(z.read("manifest.json"))
    assert "https://testserver/*" in manifest["host_permissions"]
    assert manifest["manifest_version"] == 3


def test_landing_page_has_install_steps():
    html = client.get("/").text
    assert "/download/bhashify-extension.zip" in html and "Load unpacked" in html
    assert 'id="messages"' not in html                        # the chat UI is gone
