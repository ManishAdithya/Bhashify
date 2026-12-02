import json

from app import slang

ENTRY = {
    "term": "sare le", "variants": ["sarele", "sre le"], "literal_meaning": "Alright",
    "possible_meanings": ["Okay", "Never mind"], "possible_tones": ["neutral", "disappointed"],
    "context_required": True,
    "examples": [{"previous_message": "Repu nenu ralenu", "message": "Sare le",
                  "translation": "Alright, never mind.", "tone": "disappointed"}],
    "reviewed": True,
}
DRAFT = {"term": "mama", "variants": ["mava"], "possible_meanings": ["Dude"], "reviewed": False}


def entries(tmp_path, include_drafts=False):
    f = tmp_path / "slang.jsonl"
    f.write_text("\n".join(json.dumps(e) for e in (ENTRY, DRAFT)) + "\n", encoding="utf-8")
    return slang.load(f, include_drafts=include_drafts)


def test_finds_spelling_variants_and_stretched_letters(tmp_path):
    e = entries(tmp_path)
    for text in ("Sare le", "sareee le ra", "sarele", "ok sre le!"):
        assert [x.term for x in slang.find(text, e)] == ["sare le"], text


def test_whole_words_only(tmp_path):
    e = entries(tmp_path)
    assert slang.find("sare", e) == []
    assert slang.find("sare lekunda", e) == []


def test_only_reviewed_entries_are_used(tmp_path):
    assert slang.find("mama vastava", entries(tmp_path)) == []
    assert [x.term for x in slang.find("mama vastava", entries(tmp_path, include_drafts=True))] == ["mama"]


def test_hints_offer_meanings_not_replacements(tmp_path):
    text = slang.hints(slang.find("sare le", entries(tmp_path)))
    assert "reference, not a rule" in text and "depends on the conversation" in text
    assert "Okay; Never mind" in text and "Alright, never mind." in text
    assert slang.hints([]) == ""


def test_shipped_dictionary_loads():
    all_entries = slang.load(include_drafts=True)
    assert all_entries and all(e.forms for e in all_entries)
    assert any(e.term == "sare le" for e in slang.load())          # the reviewed starter entry


def test_pipeline_gives_hints_to_both_steps(monkeypatch, tmp_path):
    from tests.test_pipeline import live, run
    from app import pipeline
    monkeypatch.setattr(slang, "_entries", lambda: tuple(entries(tmp_path)))
    calls = []
    live(monkeypatch, calls)
    prep = run(pipeline.prepare("translate", "sare le", context=["A: repu nenu ralenu"]))
    assert "CHAT EXPRESSIONS" in calls[0][1]                     # the Telugu-script step
    assert "CHAT EXPRESSIONS" in prep.messages[0]["content"]      # the translation
    assert prep.slang_terms == ["sare le"]
    plain = run(pipeline.prepare("translate", "naa order inka raledu"))
    assert plain.slang_terms == [] and "CHAT EXPRESSIONS" not in plain.messages[0]["content"]
