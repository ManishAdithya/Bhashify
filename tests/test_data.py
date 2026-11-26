"""
Dataset sanity checks — above all, NO DATA LEAKAGE.

If a test sentence also appears in the example pool or in a prompt's few-shot
examples, the model has effectively seen the answer and the accuracy score is
inflated. These tests fail loudly if that ever happens (e.g. after someone
edits a sentence in the review tool or adds a prompt example).
"""

import json
import os
from pathlib import Path

os.environ["DEMO_MODE"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from app.prompts import DETECT_EXAMPLES, MODES  # noqa: E402
from tools import review_app  # noqa: E402

DATA = Path(__file__).resolve().parent.parent / "data"
ROWS = [json.loads(line) for line in (DATA / "telglish.jsonl").read_text(encoding="utf-8").splitlines() if line]
NEGATIVES = [json.loads(line) for line in (DATA / "negatives.jsonl").read_text(encoding="utf-8").splitlines() if line]


def norm(text: str) -> str:
    return " ".join(text.lower().replace("?", "").replace(",", "").split())


def prompt_examples() -> set[str]:
    texts = {norm(u) for cfg in MODES.values() for u, _ in cfg["examples"]}
    return texts | {norm(u) for u, _ in DETECT_EXAMPLES}


def test_rows_are_well_formed():
    ids = [r["id"] for r in ROWS]
    assert len(ids) == len(set(ids)), "duplicate ids"
    for r in ROWS:
        assert r["text"].strip() and r["reference"].strip(), r["id"]
        assert r["split"] in {"pool", "test"}, r["id"]
        assert r["status"] in {"draft", "ok", "fixed", "rejected"}, r["id"]
        assert r["dialect"] in {"neutral", "telangana", "andhra", "rayalaseema"}, r["id"]
        assert isinstance(r["reviewed"], bool), r["id"]


def test_pool_and_test_do_not_overlap():
    pool = {norm(r["text"]) for r in ROWS if r["split"] == "pool"}
    test = {norm(r["text"]) for r in ROWS if r["split"] == "test"}
    assert not pool & test, f"leaked: {pool & test}"


def test_no_test_sentence_is_a_prompt_example():
    examples = prompt_examples()
    leaked = [r["id"] for r in ROWS if r["split"] == "test" and norm(r["text"]) in examples]
    leaked += [n["id"] for n in NEGATIVES if norm(n["text"]) in examples]
    assert not leaked, f"test rows copied into prompts: {leaked}"


def test_every_category_is_in_both_splits():
    cats = {r["category"] for r in ROWS if r["source"] == "drafted"}
    for c in cats:
        splits = {r["split"] for r in ROWS if r["category"] == c}
        assert splits == {"pool", "test"}, c


def test_negatives_are_not_telugu():
    assert NEGATIVES and all(n["language"] != "Telugu" for n in NEGATIVES)


# ---------------------------------------------------------------- review tool
def make_client(tmp_path, monkeypatch):
    copy = tmp_path / "telglish.jsonl"
    copy.write_text((DATA / "telglish.jsonl").read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(review_app, "DATA", copy)  # never touch the real file in tests
    return TestClient(review_app.app), copy


def test_review_fix_is_saved(tmp_path, monkeypatch):
    client, copy = make_client(tmp_path, monkeypatch)
    first = client.get("/api/rows").json()[0]
    r = client.post(f"/api/rows/{first['id']}", json={"status": "fixed", "reference": "  New English.  "})
    assert r.status_code == 200
    saved = json.loads(copy.read_text(encoding="utf-8").splitlines()[0])
    assert saved["status"] == "fixed" and saved["reference"] == "New English." and saved["reviewed"] is True


def test_review_add_goes_to_test_split_and_blocks_duplicates(tmp_path, monkeypatch):
    client, _ = make_client(tmp_path, monkeypatch)
    body = {"text": "ivala chala busy ga unna", "reference": "I'm very busy today.", "dialect": "neutral"}
    row = client.post("/api/rows", json=body).json()
    assert row["split"] == "test" and row["source"] == "user" and row["id"] == "real-01"
    assert client.post("/api/rows", json=body).status_code == 409


def test_review_rejects_bad_input(tmp_path, monkeypatch):
    client, _ = make_client(tmp_path, monkeypatch)
    assert client.post("/api/rows/nope", json={"status": "ok"}).status_code == 404
    first = client.get("/api/rows").json()[0]["id"]
    assert client.post(f"/api/rows/{first}", json={"status": "maybe"}).status_code == 422
