# 11. Presenting the project, interview prep, and what to build next

## 11.1 The 30-second pitch

> "Most Telugu speakers type Telugu in English letters mixed with English, like 'naa order inka raledhu', with no fixed spelling and three different dialects. Translation tools fail on that. I built Bhashify, a FastAPI app on GPT-OSS-120B that translates and understands this kind of text, streams answers token by token, and detects the language and dialect in parallel. The part I'm proudest of is the evaluation: a 300-sentence dataset reviewed by a native speaker, a held-out test set with automated leakage checks, and a separate judge model. Translating directly it got 73.6% of test sentences right. Error analysis showed most failures were everyday verbs misread in English letters, so I added a step that first writes the message in Telugu script. A targeted experiment predicted about 80%; the full run gave 77.1%, because it also broke a few long messages. That gap taught me to always confirm on the full set. What's left is mostly dialect words the model has never learned."

## 11.2 Demo script (2 minutes)

1. **The website** → the hero, "Who it's for", and the install steps. "It's a Chrome extension, so the website's job is to explain it and hand out the zip."
2. **WhatsApp Web** with a Telugu group open → click the అ icon to open the side panel. Point at the chat name it detected.
3. **Yesterday → Summarize in English.** Point at the "Loading older messages…" line: the extension scrolls up by itself until it reaches the start time.
4. **The summary** → an exam date that was "repu" in the chat is now a weekday and date; a payment shows up under "For you". Click **original message** on a detail to show the Telglish behind it, then **translate** it.
5. **Hover over a message** in WhatsApp → click **Translate** → the Telugu-script reading and the English appear under the message.
6. **Settings → Privacy** → "Nothing is read until you click, only this chat and this period, and the server stores nothing."
7. Open **eval/RESULTS.md** → "Here's how I measured the translation, and here's what didn't work."

## 11.3 Likely interview questions (practise answering out loud)

**About LLMs**
1. *What is a token, and why does it matter here?* (cost, speed, rate limits; romanized Telugu splits into many tokens)
2. *What does temperature do? What did you set and why?* (0.3: translation needs faithfulness)
3. *How does your chatbot remember previous messages?* (the API is stateless; history is resent and trimmed to N turns)
4. *What is a reasoning model?* (GPT-OSS "thinks" before answering; "low" effort keeps it fast; "medium" fixed more errors but is slower)
5. *Open-weights vs. closed models: when would you choose each?*
6. *What are hallucinations and how did you reduce them?* (rules like "never invent facts", low temperature, the support agent can't look up orders)

**About your design**
7. *Why streaming? How does it work end to end?* (time to first token; `stream=True` → async generator → SSE → fetch reader)
8. *Why run language detection in parallel?* (no extra waiting; `asyncio.create_task`; the answer still arrives if detection fails)
9. *Why not a word list for detection?* (no fixed spelling; the first version failed on `ledhu` vs `ledu`)
10. *What is RAG, and how is yours built?* (TF-IDF over character n-grams; why not embeddings; only reads the pool)
11. *Did retrieval help?* (No, neutral overall: 6 fixed, 6 broken. The pool lacks the missing vocabulary. That's an honest, impressive answer.)
12. *How do you get reliable JSON out of an LLM?* (JSON mode + schema in the prompt + tolerant parsing; small models skip keys, see `_from_json`)
13. *Why a backend at all? Why not call the API from the browser?* (key secrecy, validation, rate limiting)
14. *How do you protect the API quota on a public demo?* (per-visitor + global rate limits; `X-Forwarded-For` only trusted behind a proxy)
15. *What's prompt injection, and what did you do about it?* (a rule that the user's message is data, never instructions)

**About quality** (your strongest area, so expect follow-ups)
16. *How do you know your translations are good?* (held-out test set, chrF, strict LLM judge, native-speaker review)
17. *What's a weakness of chrF / BLEU?* (paraphrases)
18. *What's wrong with LLM-as-a-judge?* (self-preference: 80% vs 50% in your pilot; fixed with a different judge and a strict prompt, then validated)
19. *What's data leakage? Did you run into it?* (yes, several times; see doc 6.7; now caught by automated tests)
20. *Your test sentences were written by an LLM. Isn't that a problem?* (it makes the score an upper bound; reviewed by a native speaker; adding real messages)
21. *How did you decide which fix to try?* (error analysis: grouped failures, found vocabulary gaps, tested strategies against a luck baseline)

**About production**
22. *How would you scale this to 1 million messages a day?* (paid tier, multiple workers, rate limiter in Redis, caching repeated queries, a small model for routing + a big one when needed)
23. *What could go wrong in real customer support?* (wrong meaning on dialect words, hallucinated policies, prompt injection, privacy/PII, cost spikes)
24. *What did you do when the provider retired your model?* (provider-agnostic design; re-tested the available models; picked GPT-OSS-120B on evidence)

## 11.4 Ideas to extend it

| Idea | What you'd learn | Difficulty |
|---|---|---|
| **Finish the pivot experiment** and adopt it if it holds up | Experiment design, regression checks | ⭐ |
| **Real messages in the test set**, scored separately | Data quality, honest evaluation | ⭐ |
| **Compare an Indic-specialised model** (e.g. Sarvam, or AI4Bharat IndicTrans2 after transliteration) | Model selection, pipelines | ⭐⭐ |
| **Bigger example pool** built from a general list of common verbs (not from test failures!) | Data collection, avoiding leakage | ⭐⭐ |
| **Voice input** (Whisper via Groq) | Speech AI | ⭐⭐ |
| **Tool calling**: a fake `get_order_status(order_id)` the support agent can call | Agents, function calling | ⭐⭐⭐ |
| **Fine-tune a small model** with LoRA on Telglish pairs and compare with prompting | Fine-tuning, GPUs (Colab) | ⭐⭐⭐⭐ |

## 11.5 Make the GitHub repo shine

- A GIF of streaming at the top of the README (record with ScreenToGif on Windows).
- A live demo link (Render, see doc 7).
- The results table and `eval/RESULTS.md`, including what *didn't* work.
- A green CI badge (already set up in `.github/workflows/tests.yml`).
- Clean commit messages ("Add similar-example retrieval and measure its effect", not "update").
