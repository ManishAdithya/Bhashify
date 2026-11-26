# Bhashify

**Understands Telugu the way people actually type it online:** in English letters, mixed with English ("Telglish"), with no fixed spelling, in any dialect.

> *"repu office ki late avtundi, manager ki chpu plz"* → **"I'll be late to the office tomorrow; please inform the manager."**

![Bhashify UI (demo mode)](docs/screenshot-demo.png)

## Why this matters

Most Telugu speakers type Telugu in Roman script on their phones, mixing in English words: `naa order inka raledhu`, `repu exam undi bro`. Spelling is never consistent (`ledu` / `ledhu` / `ledhuu`), and Telangana, coastal Andhra and Rayalaseema all use different words. Classic translation tools expect Telugu script (తెలుగు) and break on this. Support teams, chatbots and moderation tools in Andhra Pradesh and Telangana all need to understand it.

Bhashify uses a large language model (LLM) plus a Telugu-specific prompt to handle it: **no word lists, no hard-coded rules.**

## Features

- **5 modes:** translate to English · explain word by word (with dialect) · convert to Telugu script (తెలుగు) · chat assistant that replies in *your* Telglish style · customer-support agent
- **Retrieval of similar examples (RAG):** for every message, the 4 most similar sentences from a checked example pool are added to the prompt. Matching uses character n-gram TF-IDF with phonetic normalisation, so `ledhu`, `ledu` and `ledhuuu` all match
- **LLM-based language detection** that runs *in parallel* with the answer. It tells Telglish, romanized Telugu and Telugu script apart, spots the dialect (Telangana / Andhra / Rayalaseema), and politely rejects other languages (Hindi, Tamil…)
- **Token-by-token streaming** over Server-Sent Events, with time-to-first-token stats
- **Structured insights** as JSON: intent, sentiment, urgency, entities, suggested reply
- **Multi-turn chat memory**
- **Any OpenAI-compatible provider:** GPT-OSS-120B on Groq by default, or a local model via Ollama
- **Telglish dataset:** 300 sentences across 20 categories and 3 dialects, drafted with an LLM and reviewed by a native speaker, split into an example pool and a held-out test set, with a leakage check ([data/README.md](data/README.md))
- **Evaluation script:** detection accuracy, chrF, a strict LLM-as-a-judge, per-category scores, and Telugu-script accuracy on a public dataset
- **Offline demo mode** and **31 automated tests**, so it runs without an API key
- **Dockerfile** for deployment

## Quick start

**1. Get a free API key** at [console.groq.com/keys](https://console.groq.com/keys).

**2. Install** (Python 3.10+):

```bash
python -m venv .venv
```

```bash
source .venv/bin/activate
```

(On Windows: `.venv\Scripts\activate`)

```bash
pip install -r requirements.txt
```

**3. Add your key:** copy `.env.example` to `.env` and paste your key after `GROQ_API_KEY=`.

**4. Run:**

```bash
uvicorn app.main:app --reload
```

Open <http://localhost:8000>. API docs are at <http://localhost:8000/docs>. Without a key, the app runs in **demo mode** with a fake offline model.

### Other ways to run it

```bash
python cli.py --mode support "na payment cut ayindi kani order confirm kaledu"
```

```bash
pytest -q
```

```bash
python -m eval.run_eval --judge --native 50
```

```bash
docker build -t bhashify . && docker run -p 8000:8000 --env-file .env bhashify
```

## How it works

```
Browser ──POST /api/translate/stream──▶ FastAPI
                                          │ 1. retrieve the 4 most similar pool sentences
                                          │    (character n-gram TF-IDF, ~1 ms)
                                          │ 2. build prompt: Telugu rules (dialects, spelling,
                                          │    slang) + fixed examples + retrieved examples
                                          │    + chat history + text
                                          │ 3. start TWO model calls at the same time:
                                          │      a) the answer (streamed)
                                          │      b) language detection (JSON)
   ◀── event: meta ───────────────────────┤
   ◀── event: token "What" ───────────────┤ ◀── tokens from GPT-OSS-120B on Groq
   ◀── event: detect "Telglish · Telangana"┤ ◀── arrives between tokens, whenever ready
   ◀── event: token " are" ───────────────┤
   ◀── event: done (timings) ─────────────┘
```

Running detection in parallel means the language label costs no extra waiting time. If detection fails, the answer still arrives (there's a test for this).

## Project structure

```
├── app/
│   ├── config.py     # settings from .env (models, provider, limits)
│   ├── prompts.py    # ★ all prompt design: Telugu rules, modes, few-shot examples
│   ├── detect.py     # LLM-based language + dialect detection
│   ├── retrieval.py  # finds similar examples in the pool (TF-IDF over character n-grams)
│   ├── llm.py        # talks to the LLM: streaming, JSON mode, demo mode
│   └── main.py       # FastAPI server + SSE streaming endpoint
├── static/           # web UI (plain HTML/CSS/JS, no framework)
├── cli.py            # terminal chat
├── data/             # Telglish dataset: example pool + held-out test set
├── eval/             # evaluation script (detection, chrF, LLM judge, Telugu script)
├── tools/            # local review tool for the dataset
├── tests/            # pytest tests (run offline)
└── docs/             # learning notes
```

## License

MIT
