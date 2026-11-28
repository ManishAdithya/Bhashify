# Bhashify

[![tests](https://github.com/ManishAdithya/Bhashify/actions/workflows/tests.yml/badge.svg)](https://github.com/ManishAdithya/Bhashify/actions/workflows/tests.yml)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

**An LLM app that understands Telugu the way people actually type it:** in English letters, mixed with English ("Telglish"), with no fixed spelling, in any dialect. It comes with a hand-reviewed dataset and an evaluation pipeline that measures how well it really works.

> *"naa delivery inka raledhu, tracking lo delivered ani undi"* → **"My delivery still hasn't arrived, even though the tracking says it's delivered."**  ·  detected: *Telglish*

![Bhashify translating "ATM lo card irukkupoyindi, em cheyali?": the model first writes it in Telugu script, then translates it](docs/screenshot.jpg)

## The problem

Most Telugu speakers type Telugu in Roman script, mixing in English words: `naa order inka raledhu`, `repu exam undi bro`. Spelling is never consistent (`ledu` / `ledhu` / `ledhuu`), and Telangana, coastal Andhra and Rayalaseema use different words. Translation tools expect Telugu script (తెలుగు) and break on this, yet support teams, chatbots and moderation tools in Andhra Pradesh and Telangana all need to understand it.

## Results at a glance

Measured on 140 held-out test sentences across 20 topics and 3 dialects. Details and method are in **[eval/RESULTS.md](eval/RESULTS.md)**.

| | |
|---|---|
| **Correct meaning** (graded by a separate judge model) | **77.1%** with the Telugu-script step (the default) · 73.6% translating directly |
| Telugu-script input | 100% (7/7) |
| Weakest areas | dialects (Andhra 3.0/5, Telangana 3.3/5), everyday chat and college slang (3.3/5) |
| Time to first word | ~1.6 s with the Telugu-script step (~0.8 s without) |

**What the evaluation found:**
- **Most errors are vocabulary gaps, not slang.** The model doesn't know common verbs in romanized form: `lechaledu` (woke up) became "fell asleep", `vandutunnav` (cooking) became "bringing".
- **Retrieving similar examples was neutral overall** (6 sentences fixed, 6 broken), with small gains on dialects. It's kept for those gains.
- **Converting to Telugu script before translating** raised accuracy from 73.6% to **77.1%** on the full test set (11 sentences fixed, 6 broken). That's smaller than the ~80% a targeted experiment predicted, and close to run-to-run noise, but it held up. **It's on by default in Translate mode**, at the cost of a second model call. Dialect vocabulary stays unfixed by any prompting strategy.
- **A different model fixed what prompting couldn't.** Gemini Flash-Lite got all 32 sentences GPT-OSS still fails right, dialect words included. A full 140-sentence comparison is pending.
- **A model grading its own answers overstated accuracy by 30 points** (80% vs 50% in a pilot), so translations are graded by a different model with a strict, meaning-by-meaning prompt.

## Grounded support agent

Support mode answers customer questions **only from a help centre**, cites every fact, and says *"I don't have that information"* instead of guessing.

> **Customer:** *dabbulu cut ayyayi kani order place avvaledu, malli pay cheyyala?*
> **Agent:** *…malli ade order ki ventane pay cheyyakandi andi* `kb-08`*. Oka vela order 30 minutes lo confirm avvakapothe, aa amount automatic ga 5 to 7 working days lo mee original payment method ke refund avtundi andi* `kb-08`*.*
> Sources: **kb-08** Payment deducted but order not placed

The help centre is in **English** and the questions are in **Telglish**, so finding the right article is a cross-lingual problem: `dabbulu cut ayyayi` shares no words with "money debited". Measured on 65 questions (53 answerable, 12 not), with a fictional shop's 28 help articles:

| | |
|---|---|
| Right article found first | **96%** with multilingual embeddings · 81% with word matching |
| Answerable questions answered correctly | **100%** (53/53), every claim supported by an article |
| Unanswerable questions: said it doesn't know | **92%** (11/12), invented nothing |

The first run found real failure modes: answers cut off by hidden model "thinking", and one invented policy ("we don't ship to the US"). Both are fixed and covered by tests. Details: [eval/RESULTS.md section 7](eval/RESULTS.md). The test questions are drafted and still need a native speaker's review.

## Features

- **5 modes:** translate to English · explain word by word (with dialect) · convert to Telugu script · chat assistant that replies in *your* Telglish style · **grounded customer-support agent** (below)
- **LLM language detection, run in parallel** with the answer: Telglish vs. romanized Telugu vs. Telugu script, the dialect, and a polite refusal for other languages (Hindi, Tamil…)
- **Telugu-script pivot:** in Translate mode the model first writes the message in Telugu script (shown above the answer), then translates it. Fixed about a third of the failing translations
- **Retrieval of similar examples (RAG):** the 4 closest sentences from a reviewed example pool are added to every prompt
- **Token-by-token streaming** over Server-Sent Events
- **Structured insights** as JSON: intent, sentiment, urgency, entities, suggested reply
- **Rate limiting** per visitor and globally, so a public demo can't drain the API quota
- **300-sentence Telglish dataset**, LLM-drafted and reviewed by a native speaker, with a local review tool ([data/README.md](data/README.md))
- **Evaluation pipeline:** detection accuracy, chrF, LLM-as-a-judge, per-category scores, strategy experiments
- **65 automated tests** (run offline in demo mode), GitHub Actions CI, Docker image, one-click Render deploy

## How it works

```
Browser ──POST /api/translate/stream──▶ FastAPI
                                          │ 1. rate limit (per visitor + global)
                                          │ 2. retrieve the 4 most similar pool sentences
                                          │    (character n-gram TF-IDF, <1 ms)
                                          │ 3. Translate mode: ask the model to write the
                                          │    message in Telugu script first (the "pivot")
                                          │ 4. build prompt: Telugu rules (dialects, spelling,
                                          │    slang) + fixed examples + retrieved examples
                                          │    + Telugu script + chat history + message
                                          │ 5. stream the answer; language detection runs
                                          │    in parallel the whole time (JSON)
   ◀── event: meta (examples, script) ────┤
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
| **Write it in Telugu script first** (translate mode) | Error analysis showed most mistakes were everyday verbs misread in English letters. Models know Telugu script far better, so a first step writes it out. It fixed 13 of 37 failing sentences and broke none of 10 correct ones. If that step fails, the app translates directly instead of erroring (tested). |
| **GPT-OSS-120B** as the default model | It handled Telglish slang best in side-by-side tests (Qwen translated `bey` as "girl"). Llama models were retired by the provider mid-project, so the provider-agnostic design paid off. |

## Limitations

- **77% means about 1 in 4–5 translations loses meaning**, mostly on everyday verbs and dialect words.
- **The test sentences were LLM-drafted** (then reviewed by a native speaker). They're cleaner than real chat, so the score is an upper bound.
- **Free-tier API limits:** about 200k tokens/day, and each translation now takes 3 model calls (script, answer, detection), so that's roughly 40 messages a day. The public demo is rate-limited accordingly.
- **The support agent's test questions are LLM-drafted and not yet reviewed**, and lean on English words. Real customer messages would be harder.
- **The Telugu-script step adds latency** (~0.8 s before the first word) and doesn't fix dialect words the model has never learned.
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
│   ├── kb.py         # help-centre search: Telglish question → English article
│   ├── support.py    # reading the agent's citations and "I don't know" replies
│   ├── detect.py     # LLM language + dialect detection
│   ├── ratelimit.py  # per-visitor and global rate limits
│   ├── llm.py        # model calls: streaming, JSON mode, demo mode
│   ├── main.py       # FastAPI server + SSE streaming endpoint
│   └── config.py     # settings from environment variables
├── static/           # web UI (plain HTML/CSS/JS)
├── data/             # Telglish dataset, help-centre articles, support questions
├── eval/             # evaluation, strategy experiments, RESULTS.md
├── tools/            # local dataset review tool
├── tests/            # 65 pytest tests (offline)
└── docs/             # learning notes on every concept used
```

## Roadmap

- [x] Test a Telugu-script pivot and adopt it (+3.5 points on the full test set; see eval/RESULTS.md)
- [x] Confirm the pivot with a full 140-sentence run (77.1%)
- [ ] Add real chat messages to the test set and report their score separately
- [x] Grounded support agent: cross-lingual retrieval, citations, "I don't know" (eval/RESULTS.md section 7)
- [ ] Review the 65 support questions; add real customer messages
- [ ] Run the support eval with GPT-OSS too
- [ ] Full 140-sentence translation run with Gemini Flash-Lite (it fixed 32/32 of GPT-OSS's failures)
- [ ] Compare with a stronger or Indic-specialised model
- [ ] Fine-tune a small model on Telglish → English pairs and compare it with prompting

## License

MIT
