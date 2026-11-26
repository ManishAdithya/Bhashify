"""Retrieval: similar-example search over the example pool."""

import json
import os
from pathlib import Path

os.environ["DEMO_MODE"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.prompts import MODES, build_messages  # noqa: E402
from app.retrieval import Retriever, get_retriever, normalize, similar_examples  # noqa: E402

DATA = Path(__file__).resolve().parent.parent / "data" / "telglish.jsonl"
ROWS = [json.loads(line) for line in DATA.read_text(encoding="utf-8").splitlines() if line]


def test_normalize_folds_spelling_variants():
    assert normalize("Naaku") == normalize("naku")
    assert normalize("ledhuuu!") == normalize("ledu")
    assert normalize("chesthunna") == normalize("chestunna")
    assert normalize("నేను ఉన్నాను") == "నేను ఉన్నాను"   # Telugu script passes through


def test_spelling_variant_finds_the_right_sentence():
    r = Retriever([
        {"id": "a", "text": "naku aa movie nachaledu", "reference": "I didn't like that movie."},
        {"id": "b", "text": "bus eppudu vastundi", "reference": "When will the bus come?"},
    ])
    assert r.search("naaku aa cinema nachaledhuuu", k=1)[0].id == "a"


def test_retriever_only_ever_returns_pool_rows():
    pool_ids = {r["id"] for r in ROWS if r["split"] == "pool"}
    assert {r["id"] for r in get_retriever().rows} <= pool_ids
    for row in ROWS:
        if row["split"] == "test":
            for match in similar_examples(row["text"], 4):
                assert match.id in pool_ids, f"test row {row['id']} retrieved non-pool {match.id}"


def test_k_zero_disables_retrieval():
    assert similar_examples("nenu repu vastanu", 0) == []


def test_translate_mode_adds_similar_examples_as_turns():
    similar = [("bus eppudu vastundi", "When will the bus come?")]
    msgs = build_messages("translate", "train eppudu vastundi", similar=similar)
    assert {"role": "user", "content": "bus eppudu vastundi"} in msgs
    assert msgs[-3]["content"] == "bus eppudu vastundi"          # placed right before the real input
    assert len(msgs) == 1 + 2 * (len(MODES["translate"]["examples"]) + 1) + 1


def test_other_modes_get_similar_examples_in_system_prompt():
    similar = [("bus eppudu vastundi", "When will the bus come?")]
    msgs = build_messages("explain", "train eppudu vastundi", similar=similar)
    assert "bus eppudu vastundi" in msgs[0]["content"]
    assert len(msgs) == 1 + 2 * len(MODES["explain"]["examples"]) + 1


def test_duplicates_of_fixed_examples_are_skipped():
    fixed_input, fixed_output = MODES["translate"]["examples"][0]
    msgs = build_messages("translate", "x", similar=[(fixed_input, fixed_output)])
    assert sum(m["content"] == fixed_input for m in msgs) == 1


def test_stream_meta_lists_retrieved_examples():
    r = TestClient(app).post("/api/translate/stream", json={"text": "naa order inka raledu"})
    first = r.text.split("\n\n")[0]
    meta = json.loads(first.split("data: ", 1)[1])
    assert meta["examples"] and all("text" in e and "score" in e for e in meta["examples"])
