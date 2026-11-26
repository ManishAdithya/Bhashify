# Bhashify

[![tests](https://github.com/ManishAdithya/Bhashify/actions/workflows/tests.yml/badge.svg)](https://github.com/ManishAdithya/Bhashify/actions/workflows/tests.yml)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

**An LLM app that understands Telugu the way people actually type it:** in English letters, mixed with English ("Telglish"), with no fixed spelling, in any dialect. It comes with a hand-reviewed dataset and an evaluation pipeline that measures how well it really works.

> *"naa delivery inka raledhu, tracking lo delivered ani undi"* → **"My delivery still hasn't arrived, even though the tracking says it's delivered."**  ·  detected: *Telglish*

## The problem

Most Telugu speakers type Telugu in Roman script, mixing in English words: `naa order inka raledhu`, `repu exam undi bro`. Spelling is never consistent (`ledu` / `ledhu` / `ledhuu`), and Telangana, coastal Andhra and Rayalaseema use different words. Translation tools expect Telugu script (తెలుగు) and break on this, yet support teams, chatbots and moderation tools in Andhra Pradesh and Telangana all need to understand it.

## Results at a glance

Measured on 140 held-out test sentences across 20 topics and 3 dialects. Details and method are in **[eval/RESULTS.md](eval/RESULTS.md)**.

| | |
|---|---|
| **Correct meaning** (graded by a separate judge model) | **73.6%** |
| Telugu-script input | 100% (7/7) |
| Weakest areas | dialects (Andhra 2.9/5, Telangana 3.0/5) and everyday chat |
| Average response time | 0.67 s |

**What the evaluation found:**
- **Most errors are vocabulary gaps, not slang.** The model doesn't know common verbs in romanized form: `lechaledu` (woke up) became "fell asleep", `vandutunnav` (cooking) became "bringing".
- **Retrieving similar examples was neutral overall** (6 sentences fixed, 6 broken), with small gains on dialects. It's kept for those gains.
- **Converting to Telugu script before translating** fixed the most errors in a first experiment (+6 net of 20 failing sentences). Confirmation is in progress.
- **A model grading its own answers overstated accuracy by 30 points** (80% vs 50% in a pilot), so translations are graded by a different model with a strict, meaning-by-meaning prompt.

## Features

- **5 modes:** translate to English · explain word by word (with dialect) · convert to Telugu script · chat assistant that replies in *your* Telglish style · customer-support agent
- **LLM language detection, run in parallel** with the answer: Telglish vs. romanized Telugu vs. Telugu script, the dialect, and a polite refusal for other languages (Hindi, Tamil…)
- **Retrieval of similar examples (RAG):** the 4 closest sentences from a reviewed example pool are added to every prompt
- **Token-by-token streaming** over Server-Sent Events
- **Structured insights** as JSON: intent, sentiment, urgency, entities, suggested reply
- **Rate limiting** per visitor and globally, so a public demo can't drain the API quota
- **300-sentence Telglish dataset**, LLM-drafted and reviewed by a native speaker, with a local review tool ([data/README.md](data/README.md))
- **Evaluation pipeline:** detection accuracy, chrF, LLM-as-a-judge, per-category scores, strategy experiments
- **37 automated tests** (run offline in demo mode), GitHub Actions CI, Docker image, one-click Render deploy

## How it works

```
Browser ──POST /api/translate/stream──▶ FastAPI
                                          │ 1. rate limit (per visitor + global)
                                          │ 2. retrieve the 4 most similar pool sentences
                                          │    (character n-gram TF-IDF, <1 ms)
                                          │ 3. build prompt: Telugu rules (dialects, spelling,
                                          │    slang) + fixed examples + retrieved examples
                                          │    + chat history + message
                                          │ 4. start TWO model calls at the same time:
                                          │      a) the answer (streamed)
                                          │      b) language detection (JSON)
   ◀── event: meta (retrieved examples) ──┤
   ◀── event: token "What" ───────────────┤ ◀── tokens from GPT-OSS-120B on Groq
   ◀── event: detect "Telglish · Telangana"┤ ◀── arrives between tokens, whenever ready
   ◀── event: token " are" ───────────────┤
   ◀── event: done (timings) ─────────────┘
```

## Key design decisions

| Decision | Why |
|---|---|
| **No word lists; the LLM detects the language** | Romanized Telugu has no fixed spelling, so any word list misses most real messages. An early keyword detector was replaced. |
| **Detection runs in parallel** with the answer | The label costs no extra waiting time. If detection fails, the answer still arrives (tested). |
| **Character n-gram TF-IDF for retrieval**, not neural embeddings | It handles spelling variants (`ledhu` ≈ `ledu`), is instant, and needs no model download. Embeddings become worthwhile once the pool is much larger. |
| **A held-out test split with automated leakage checks** | Tests fail if any test sentence appears in the example pool or in a prompt. Leakage was caught (and fixed) several times during development. |
| **A different model as judge** (Qwen grades GPT-OSS) | Avoids self-preference bias, which inflated scores by 30 points in a pilot. |
| **GPT-OSS-120B** as the default model | It handled Telglish slang best in side-by-side tests (Qwen translated `bey` as "girl"). Llama models were retired by the provider mid-project, so the provider-agnostic design paid off. |

## Limitations

- **73.6% means about 1 in 4 translations loses meaning**, mostly on everyday verbs and dialect words.
- **The test sentences were LLM-drafted** (then reviewed by a native speaker). They're cleaner than real chat, so the score is an upper bound.
- **Free-tier API limits:** about 200k tokens/day, enough for roughly 60 messages. The public demo is rate-limited accordingly.
- **One reviewer**, so dialect judgments reflect one native speaker.

## Run it locally

**1. Get a free API key** at [console.groq.com/keys](https://console.groq.com/keys). Without one, the app runs in an offline demo mode.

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

**3. Add your key:** copy `.env.example` to `.env` and paste it after `GROQ_API_KEY=`.

**4. Run** and open <http://localhost:8000> (API docs at `/docs`):

```bash
uvicorn app.main:app --reload
```

### More commands

```bash
pytest -q
```

```bash
python -m eval.run_eval --judge
```

```bash
python cli.py --mode support "na payment cut ayindi kani order confirm kaledu"
```

```bash
docker build -t bhashify . && docker run -p 8000:8000 --env-file .env bhashify
```

### Deploy

On [Render](https://render.com), choose **New → Blueprint**, pick this repo, and paste your Groq key when asked. [render.yaml](render.yaml) sets up the Docker service, health check and rate limits.

## Project structure

```
├── app/
│   ├── prompts.py    # ★ prompt design: Telugu rules, modes, few-shot examples
│   ├── retrieval.py  # similar-example search (TF-IDF over character n-grams)
│   ├── detect.py     # LLM language + dialect detection
│   ├── ratelimit.py  # per-visitor and global rate limits
│   ├── llm.py        # model calls: streaming, JSON mode, demo mode
│   ├── main.py       # FastAPI server + SSE streaming endpoint
│   └── config.py     # settings from environment variables
├── static/           # web UI (plain HTML/CSS/JS)
├── data/             # Telglish dataset: example pool + held-out test set
├── eval/             # evaluation, strategy experiments, RESULTS.md
├── tools/            # local dataset review tool
├── tests/            # 37 pytest tests (offline)
└── docs/             # learning notes on every concept used
```

## Roadmap

- [ ] Finish the Telugu-script pivot experiment and adopt it if it holds up
- [ ] Add real chat messages to the test set and report their score separately
- [ ] Compare with a stronger or Indic-specialised model
- [ ] Fine-tune a small model on Telglish → English pairs and compare it with prompting

## License

MIT
