# Bhashify

[![tests](https://github.com/ManishAdithya/Bhashify/actions/workflows/tests.yml/badge.svg)](https://github.com/ManishAdithya/Bhashify/actions/workflows/tests.yml)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

**Live: [bhashify.vercel.app](https://bhashify.vercel.app)**, where you can download the extension.

**A Chrome extension for WhatsApp Web that tells people who don't speak Telugu what their Telugu group chat said.** Pick a start and end time and get an English summary: the important details (deadlines, exams, payments, links), who said what, and what you need to do. Any single message can be translated too.

Behind it is an LLM backend that understands Telugu the way people actually type it: in English letters, mixed with English ("Telglish"), with no fixed spelling, in any dialect. It comes with a hand-reviewed dataset and an evaluation pipeline that measures how well it really works.

> *"repu jarigalsina mid exam monday ki postpone ayindi"* → **"Saturday's mid exam is postponed to Monday, 30 Nov."**

![Demo: the Bhashify side panel summarizes a Telugu class group in English (a postponed exam, a payment deadline, what you need to do), shows the messages it left out, then translates a message inside the chat](docs/demo.gif)

*A made-up class group; the summary and translations are real output from Bhashify. [Higher-quality video](https://bhashify.vercel.app/#demo) · regenerate it with [tools/demo](tools/demo/README.md).*

## The WhatsApp extension

**Who it's for:** students from other states in Telugu-speaking colleges and hostels, new joiners in Telugu-speaking teams, and anyone in a group where everyone types Telglish.

**What it does:**
- **Summary of any period.** Presets (last hour, today, yesterday, last 24 h, last 7 days) or exact start and end times. The extension scrolls up in WhatsApp Web to load older messages until it reaches the start.
- **The important details,** most important first, tagged as deadline, event, announcement, decision, request or link. Relative dates ("repu" = tomorrow) are turned into the actual weekday and date. Each detail opens the original messages behind it.
- **Who said what,** only for people who said something that matters.
- **Left out:** laughs, greetings and small talk the summary skipped, grouped by topic ("Sai Teja reacting to the exam postponement"). Every group opens to the original messages, which can be translated, and any message the summary didn't mention lands under "Other messages", so nothing is hidden.
- **"For you":** the payments, submissions and exams the reader has to act on.
- **Translate any message:** a Translate button on every incoming message, right-click on selected text, or paste into the panel. Shows the Telugu-script reading too.

**Install:** download the zip from the website (it is set up for the server you download it from), unzip it, open `chrome://extensions`, turn on Developer mode, click **Load unpacked** and choose the folder. Then open WhatsApp Web and click the అ icon. Works in Chrome, Edge and Brave 116+.

**Or install the website as an app:** on [bhashify.vercel.app](https://bhashify.vercel.app), click **Install app** (Chrome, Edge, Android) or use Share → **Add to Home Screen** (iPhone). It opens in its own window and works offline (a web app manifest plus a service worker).

**Privacy:** nothing is read until you click Summarize or Translate, only the open chat and the chosen period are read, and the server doesn't store messages. Group members' names are sent so the summary can say who said what.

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

- **Chrome extension (Manifest V3) for WhatsApp Web:** side panel, content script that reads and scrolls the chat, inline Translate buttons, right-click menu
- **Chat summaries** (`/api/summarize`): structured JSON (overview, important details with message references, who said what, action items); long chats are split into parts and merged (map-reduce). Uses Gemini Flash-Lite when a Gemini key is set (large context, best on Telglish in our tests), GPT-OSS otherwise
- **5 modes:** translate to English · explain word by word (with dialect) · convert to Telugu script · chat assistant that replies in *your* Telglish style · **grounded customer-support agent** (below)
- **LLM language detection, run in parallel** with the answer: Telglish vs. romanized Telugu vs. Telugu script, the dialect, and a polite refusal for other languages (Hindi, Tamil…)
- **Telugu-script pivot:** in Translate mode the model first writes the message in Telugu script (shown above the answer), then translates it. Fixed about a third of the failing translations
- **Retrieval of similar examples (RAG):** the 4 closest sentences from a reviewed example pool are added to every prompt
- **Token-by-token streaming** over Server-Sent Events
- **Structured insights** as JSON: intent, sentiment, urgency, entities, suggested reply
- **Rate limiting** per visitor and globally, so a public demo can't drain the API quota
- **300-sentence Telglish dataset**, LLM-drafted and reviewed by a native speaker, with a local review tool ([data/README.md](data/README.md))
- **Evaluation pipeline:** detection accuracy, chrF, LLM-as-a-judge, per-category scores, strategy experiments
- **77 Python tests + 6 JavaScript tests** (offline, demo mode), GitHub Actions CI, Docker image, Vercel deploy

## How it works

**Summaries (the extension):**

```
WhatsApp Web tab                 Side panel                     FastAPI
content.js reads every message   ──POST /api/summarize──▶  1. rate limit
(sender, time from WhatsApp's       {chat, start, end,      2. keep only messages in the period
 data-pre-plain-text attribute),     messages[]}            3. split into parts if the chat is long
scrolls up until it reaches                                 4. per part: JSON summary from the model
the start time                                              5. merge the parts; drop references to
                                 ◀── overview, important,      message ids that don't exist
                                     who_said_what, action_items
```

**Translation (streamed):**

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
| **The extension reads the page; the server never sees WhatsApp** | No WhatsApp login, API or scraping server: the content script reads only what is already on the user's screen, and only on a click. |
| **Message ids in the summary** | The model cites `m12`-style ids for each detail; the server drops ids that don't exist, and the panel shows the original message behind every detail, so a reader can check the summary. |
| **Dates parsed from all messages at once** | WhatsApp writes dates in the computer's locale. `27/11` vs `11/27` is decided from every date in the chat (a part above 12 must be the day), not message by message. |
| **GPT-OSS-120B** as the default model | It handled Telglish slang best in side-by-side tests (Qwen translated `bey` as "girl"). Llama models were retired by the provider mid-project, so the provider-agnostic design paid off. |

## Limitations

- **Summaries aren't measured yet** the way translations are. They were checked by hand on sample chats; a labelled set of real group chats is on the roadmap.
- **WhatsApp Web can change its page structure** at any time, which would break reading messages. The extension relies on one stable attribute (`data-pre-plain-text`) and falls back where it can.
- **Text only:** voice notes, images and stickers aren't summarized.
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
node --test tests/extension_parse.test.mjs
```

**Try the extension locally:** with the server running, download <http://localhost:8000/download/bhashify-extension.zip> (or load the `extension/` folder directly), load it unpacked in Chrome and open WhatsApp Web.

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

The live site runs on [Vercel](https://vercel.com): import this repo, add `GROQ_API_KEY`, `GEMINI_API_KEY` and `TRUST_PROXY=1` as environment variables, and deploy. Every push to `main` redeploys. [vercel.json](vercel.json) gives the function up to 60 s (long summaries), and [.vercelignore](.vercelignore) keeps docs, tests and eval data out of the upload. The `Dockerfile` runs it on any Docker host instead.

## Project structure

```
├── extension/        # Chrome extension: manifest, side panel, WhatsApp content script
├── app/
│   ├── summarize.py  # chat summaries for the extension (map-reduce, JSON clean-up)
│   ├── prompts.py    # ★ prompt design: Telugu rules, modes, few-shot examples
│   ├── retrieval.py  # similar-example search (TF-IDF over character n-grams)
│   ├── kb.py         # help-centre search: Telglish question → English article
│   ├── support.py    # reading the agent's citations and "I don't know" replies
│   ├── detect.py     # LLM language + dialect detection
│   ├── ratelimit.py  # per-visitor and global rate limits
│   ├── llm.py        # model calls: streaming, JSON mode, demo mode
│   ├── main.py       # FastAPI server + SSE streaming endpoint
│   └── config.py     # settings from environment variables
├── static/           # website (installable web app: manifest + service worker), demo video
├── data/             # Telglish dataset, help-centre articles, support questions
├── eval/             # evaluation, strategy experiments, RESULTS.md
├── tools/            # local dataset review tool, icon generator
├── tests/            # 77 pytest tests + JS tests for the message parser (offline)
└── docs/             # learning notes on every concept used
```

## Roadmap

- [x] WhatsApp Web extension: summaries of any period, who said what, important details, translations
- [ ] Measure summaries: a labelled set of real (consented) group chats, scored for missed and invented details
- [ ] Publish on the Chrome Web Store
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
