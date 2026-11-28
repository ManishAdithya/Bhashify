"""Grounded support agent: help-centre search, citations, and the support pipeline (offline)."""

import asyncio
import json
import os

os.environ["DEMO_MODE"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from app import config, kb  # noqa: E402
from app.kb import Hit, KnowledgeBase, get_kb, load_kb, rrf, tokens  # noqa: E402
from app.llm import LLMError  # noqa: E402
from app.main import app  # noqa: E402
from app.pipeline import prepare  # noqa: E402
from app.support import cited_ids, declined  # noqa: E402
from eval.support_eval import load_questions  # noqa: E402


def run(coro):
    return asyncio.run(coro)


def test_kb_loads_with_unique_ids():
    articles = load_kb()
    assert len(articles) >= 25
    assert len({a.id for a in articles}) == len(articles)


def test_questions_point_at_real_articles():
    ids = {a.id for a in load_kb()}
    questions = load_questions()
    assert len({q["id"] for q in questions}) == len(questions)
    assert all(set(q["gold"]) <= ids for q in questions)
    assert sum(not q["gold"] for q in questions) >= 10          # enough "I don't know" cases


def test_test_questions_are_not_in_the_prompt():
    """Leakage check: no test question may appear in the support prompt's examples."""
    from app.prompts import MODES
    system = MODES["support"]["system"]
    assert not any(q["text"] in system for q in load_questions())


def test_tokens_drop_stopwords_and_fold_plurals():
    assert tokens("The refunds are in your Wallet") == ["refund", "wallet"]


def test_lexical_finds_english_but_not_raw_telglish():
    k = get_kb()
    assert k.lexical("money debited but order not placed", 3)[0].id == "kb-08"
    assert k.lexical("OTP not arriving", 3)[0].id == "kb-17"


def test_rrf_rewards_articles_both_methods_find():
    a = [Hit("x", "", "", 1), Hit("y", "", "", 1)]
    b = [Hit("y", "", "", 1), Hit("z", "", "", 1)]
    assert [h.id for h in rrf([a, b], 3)][0] == "y"


def test_hybrid_uses_translation_and_embeddings(monkeypatch):
    articles = load_kb()

    async def fake_embed(texts, model=None):
        # One dimension per article: the query vector points at kb-08.
        if len(texts) == len(articles):
            return [[1.0 if i == j else 0.0 for j in range(len(articles))] for i in range(len(articles))]
        return [[1.0 if a.id == "kb-08" else 0.0 for a in articles]]

    async def fake_translate(text, model=None):
        return "money was debited but the order was not placed"

    monkeypatch.setattr(kb, "embed", fake_embed)
    monkeypatch.setattr(kb, "translate_query", fake_translate)
    monkeypatch.setattr(kb, "CACHE_DIR", kb.ROOT / ".pytest_cache" / "kb")
    hits = run(KnowledgeBase(articles).search("dabbulu cut ayyayi kani order place avvaledu", "hybrid", 3))
    assert hits[0].id == "kb-08"


def test_retrieve_falls_back_to_lexical_when_a_model_call_fails(monkeypatch):
    async def broken(text, model=None):
        raise LLMError("quota used up")

    monkeypatch.setattr(config, "DEMO_MODE", False)
    monkeypatch.setattr(config, "SUPPORT_RETRIEVAL", "translate")
    monkeypatch.setattr(kb, "translate_query", broken)
    hits, method, english = run(kb.retrieve("OTP raavatledu"))
    assert method == "lexical (fallback)" and hits[0].id == "kb-17" and english is None


def test_citations_and_declines_are_parsed():
    reply = "Refund 5-7 working days lo vastundi [kb-07]. Wallet ki ayite 24 hours [kb-07][kb-11].\n---\n_Agent notes_ [kb-99]"
    assert cited_ids(reply) == ["kb-07", "kb-11"]            # notes after '---' don't count
    assert not declined(reply)
    assert declined("Sorry andi, aa information naa daggara ledu. Help lo chat cheyandi. [no-source]")


def test_support_mode_puts_articles_in_the_prompt():
    prep = run(prepare("support", "OTP raavatledu login avvadaniki"))
    assert prep.retrieval == "lexical"                        # demo mode: no model calls
    assert prep.sources and prep.sources[0].id == "kb-17"
    assert "HELP-CENTRE ARTICLES" in prep.messages[0]["content"]
    assert "[kb-17]" in prep.messages[0]["content"]


def test_other_modes_get_no_articles():
    prep = run(prepare("translate", "OTP raavatledu"))
    assert prep.sources == [] and "HELP-CENTRE" not in prep.messages[0]["content"]


def test_short_follow_up_is_searched_with_the_previous_question(monkeypatch):
    seen = []

    async def spy(query, model=None, k=None):
        seen.append(query)
        return [], "lexical", None

    monkeypatch.setattr("app.pipeline.retrieve", spy)
    history = [{"role": "user", "content": "return ichi 2 days ayindi"},
               {"role": "assistant", "content": "..."}]
    run(prepare("support", "refund eppudu?", history))
    assert seen == ["return ichi 2 days ayindi refund eppudu?"]


def test_stream_sends_sources_in_meta():
    client = TestClient(app)
    r = client.post("/api/translate/stream", json={"text": "OTP raavatledu", "mode": "support"})
    meta = next(json.loads(block.split("data: ", 1)[1]) for block in r.text.split("\n\n")
                if block.startswith("event: meta"))
    assert meta["sources"][0]["id"] == "kb-17" and meta["retrieval"] == "lexical"


def test_agent_notes_are_ignored_wherever_they_are():
    notes_first = "_Agent notes (English):_ issue = x [kb-99]\n\nRefund 24 hours lo vastundi [kb-07]."
    assert cited_ids(notes_first) == ["kb-07"]


def test_decline_may_cite_the_support_contact_article():
    assert declined("Aa information ledu andi. Help lo chat cheyandi [kb-25]. [no-source]")


def test_embedding_cache_survives_a_read_only_disk(monkeypatch, tmp_path):
    """On Vercel only the temp folder is writable: the cache must fall back, not crash."""
    articles = load_kb()[:3]
    calls = []

    async def fake_embed(texts, model=None):
        calls.append(len(texts))
        return [[float(i)] for i in range(len(texts))]

    blocked = tmp_path / "file-not-folder"
    blocked.write_text("x")                       # mkdir under a file fails with OSError
    monkeypatch.setattr(kb, "embed", fake_embed)
    monkeypatch.setattr(kb, "CACHE_DIR", blocked / "cache")
    monkeypatch.setattr(kb.tempfile, "gettempdir", lambda: str(tmp_path / "tmp"))
    assert run(KnowledgeBase(articles).doc_vectors()) == [[0.0], [1.0], [2.0]]
    assert run(KnowledgeBase(articles).doc_vectors()) == [[0.0], [1.0], [2.0]]
    assert calls == [3]                           # second instance read the /tmp cache
