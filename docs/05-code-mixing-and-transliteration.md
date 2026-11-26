# 5. The NLP problem: romanized, code-mixed Telugu

This is the *domain* of your project. Knowing it well makes you sound like someone who understands the problem, not just someone who called an API.

## 5.1 Key terms

- **Script**: the writing system. Telugu script (తెలుగు), Latin/Roman (abc).
- **Romanization / transliteration**: writing a language in another script. "nenu" = నేను. *Transliteration* changes the script; *translation* changes the language.
- **Code-mixing / code-switching**: mixing two languages in one sentence. "nenu **order** chesanu kani **delivery** raledu" mixes Telugu grammar with English nouns.
- **Telglish / Tenglish**: the informal name for Telugu mixed with English (like Hinglish for Hindi).
- **Dialect**: a regional variety of a language. Telugu has three big ones: **Telangana** (`em chestunnav bey`, `ethatledu`, `gitla`), **coastal Andhra** (`emandi`, `vellaru`, `babu`) and **Rayalaseema** (`yaad poyinav`, `buvva`).
- **NLP (Natural Language Processing)**: the field of getting computers to work with human language.
- **Low-resource language**: a language with little digital training data. *Romanized* Telugu is low-resource even though Telugu has 80+ million speakers.

## 5.2 Why is this hard?

1. **No standard spelling.** "not there": `ledu`, `ledhu`, `ledhuu`. "is": `undi`, `undhi`. "I'm doing": `chestunna`, `chesthunna`, `chestuna`. Every user invents their own spelling.
2. **Dialects use different words.** "Where did you go?" is `ekkadiki vellav` in one region and `yaad poyinav` in Rayalaseema.
3. **Lost information.** Roman letters can't distinguish sounds that Telugu script does (short vs. long vowels, త vs ట both become "t").
4. **English words with Telugu grammar**: "order chesanu" (= "I ordered"), "phone ethatledu" (= "isn't picking up the phone"). The English word must be understood inside Telugu grammar.
5. **Slang and SMS-speak**: `ra`, `bey`, `mama`, `plz`, dropped vowels (`chpu` = `cheppu`).
6. **Look-alike languages.** Kannada `naanu naale barthini` ("I'll come tomorrow") looks a lot like Telugu `nenu repu vastanu` in English letters.
7. **Little labelled data.** Few datasets of "romanized Telugu → English" pairs exist compared to French → English.

## 5.3 How people solved it before LLMs, and now

| Era | Approach | Problem |
|---|---|---|
| Rules + dictionaries | Word lists, transliteration rules | Breaks on spelling variants |
| Statistical / classic ML | Train classifiers on n-gram features | Needs labelled data per language pair |
| Neural seq2seq | Train a translation model (e.g. AI4Bharat's IndicTrans2, IndicXlit for transliteration) | Usually expects native script; needs a pipeline: transliterate → translate |
| **LLMs (this project)** | One general model + a good prompt | Can hallucinate; costs per token; knowledge of romanized Telugu varies |

## 5.4 This project's story: from word lists to the LLM

**Version 1** had a rule-based detector: a list of ~80 "marker words" per language (`nenu`, `ledu`, `kavali`…). It counted matches and picked the language with the most. It was instant and free, but **any spelling not in the list was invisible.** `ledhu` didn't match `ledu`, and colloquial forms were missed.

**Version 2 (now)** asks the LLM to classify the message (`app/detect.py`): language, script, whether English is mixed in, and dialect. The model understands grammar and word endings, so unusual spellings work. Two details worth explaining in an interview:

- **It runs in parallel** with the answer (`asyncio.create_task`), so the label costs no extra waiting time.
- **The script is checked in code, not by the LLM.** Whether a message contains Telugu letters is a fact you can read from the Unicode characters, so there's no reason to ask a model and risk a wrong guess.

The model choice mattered. GPT-OSS-20B accepted Tamil and Kannada as Telugu; GPT-OSS-120B rejected them. Kannada `naanu naale barthini` still fooled it, because it's genuinely close to Telugu.

## 5.5 Retrieval: showing the model similar examples

`app/retrieval.py` finds the 4 sentences in the example pool most similar to the user's message and adds them to the prompt (the "R" in **RAG**, retrieval-augmented generation).

Similarity uses **character n-grams** (pieces of 2–4 letters) weighted with **TF-IDF**, after a light phonetic normalisation (`naaku` → `naku`, `ledhuuu` → `ledu`). Comparing pieces of words instead of whole words is what makes spelling variants match.

**Result:** retrieval was neutral overall (see `eval/RESULTS.md`). It can only help when the pool contains the words the model is missing, and the pool has only 160 sentences.

## 5.6 Why this matters for business

- Andhra Pradesh and Telangana have tens of millions of internet users, and many type Telugu in Roman script because English keyboards are the default.
- **Vernacular customer support**: banks, e-commerce, food delivery and telecom get thousands of messages like "na payment cut ayindi kani order raledu". Routing them correctly (intent + urgency) saves money. That's what the *Insights* panel shows.
- Also: content moderation, social-media analytics, and accessibility for users who aren't comfortable in English.

## 5.7 Exercises

1. Type the same sentence with three different spellings (`nenu chesanu` / `nenu chesaanu` / `nen chesa`) and check whether the detection label and translation stay the same.
2. In a Python shell, run `from app.retrieval import similar_examples` and try `similar_examples("naaku aa cinema nachaledhu", 4)`. Why did it pick those sentences?
3. Try the *Convert to Telugu script* mode on 5 sentences and check the output yourself as a native speaker. Note which errors happen. This is **human evaluation**.
