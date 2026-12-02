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

Most Telugu speakers type Telugu in Roman script, mixing in English words: `naa order inka raledhu`, `repu exam undi bro`. Spelling is never consistent (`ledu` / `ledhu` / `ledhuu`), and Telangana, coastal Andhra and Rayalaseema use different words. Translation tools expect Telugu script (తెలుగు) and break on this, so in a class or office group where everyone types like this, anyone who doesn't speak Telugu is left out.

## Results at a glance

Measured on 140 held-out test sentences across 20 topics and 3 dialects. Details and method are in **[eval/RESULTS.md](eval/RESULTS.md)**.

| | |
|---|---|
| **Correct meaning** (graded by a separate judge model) | **97.1%** with Gemini Flash-Lite (the default) · 77.1% with GPT-OSS-120B |
| Dialects (Andhra · Telangana · Rayalaseema) | **86% · 100% · 100%** with Gemini · 29% · 57% · 71% with GPT-OSS |
| Telugu-script input | 100% (7/7) |
| Still wrong with Gemini | 4 of 140: two near misses, two misread verbs (`pampava?` as "did you send" instead of "can you send") |
| **Chat summaries** (15 group chats reviewed by a native speaker, 41 must-have facts) | **40/41 facts kept, 0 wrong, 0 invented** · corrected dates, "repu" → real dates, amounts and links exact |
| **Hard chat messages** (typos, one-word replies, slang, sarcasm, mixed script) | **79–82/100**, up from 75 · short replies 13 → 14–18 of 20 · typos 9 → 12–14 of 20 · slang 14 → 17 with the slang dictionary |

**What the evaluation found:**
- **Switching model mattered more than any prompt.** Every prompting strategy left dialect words unfixed; Gemini Flash-Lite raised accuracy from 77.1% to **97.1%** on the same 140 sentences (30 fixed, 2 broken), with the biggest gains on dialects and everyday chat. It's now the default, with GPT-OSS as an automatic fallback.
- **With GPT-OSS, most errors were vocabulary gaps, not slang.** The model doesn't know common verbs in romanized form: `lechaledu` (woke up) became "fell asleep", `vandutunnav` (cooking) became "bringing".
- **Retrieving similar examples was neutral overall** (6 sentences fixed, 6 broken), with small gains on dialects. It's kept for those gains.
- **Converting to Telugu script before translating** (measured with GPT-OSS) raised accuracy from 73.6% to **77.1%** on the full test set (11 sentences fixed, 6 broken). That's smaller than the ~80% a targeted experiment predicted, and close to run-to-run noise, but it held up. **It's on by default**, at the cost of a second model call. Dialect vocabulary stays unfixed by any prompting strategy.
- **Messy chat needs the conversation, not just better rules.** On 100 hard messages, rules for repairing shortened words ("mrchpoya", "petku") changed nothing alone (73 vs 75). With the 5 earlier messages as context they lifted typos from 9 to 14 of 20, and a note beside one-word replies ("sare") lifted those from 13 to 18 of 20. The 140-sentence score stayed at 97.1%.
- **A slang dictionary, given as a reference, fixes slang without hard-coding it.** 20 reviewed expressions ("sare le", "lite teesko", "lolli") with possible meanings and tones go to the model when a message contains one; it picks the meaning that fits the chat. Dialect and slang went from 14 to 17 of 20, and 8 of 9 messages with a dictionary word were right (reported separately, since some entries cover test words).
- **One run is not enough to compare prompts.** The same 20 short replies scored 13 to 18 across runs. Comparing two prompt versions over two runs each showed a "drop" from 18 to 14 was noise. Temperature 0 doesn't remove the noise (3 in 4 answers still change between runs), so comparisons use two or more runs.
- **A model grading its own answers overstated accuracy by 30 points** (80% vs 50% in a pilot), so translations are graded by a different model with a strict, meaning-by-meaning prompt.

## Features

- **Chrome extension (Manifest V3) for WhatsApp Web:** side panel, content script that reads and scrolls the chat, inline Translate buttons, right-click menu
- **Chat summaries** (`/api/summarize`): structured JSON (overview, important details with message references, who said what, action items); long chats are split into parts and merged (map-reduce). Uses Gemini Flash-Lite when a Gemini key is set (large context, best on Telglish in our tests), GPT-OSS otherwise
- **LLM language detection, run in parallel** with each translation: Telglish vs. romanized Telugu vs. Telugu script, the dialect, and a polite refusal for other languages (Hindi, Tamil…)
- **Gemini Flash-Lite by default, GPT-OSS-120B as fallback:** if Gemini's free daily quota runs out or it's overloaded, the same request is answered by GPT-OSS on Groq instead of failing
- **Telugu-script pivot:** the model first writes the message in Telugu script (shown above the English), then translates it. Fixed about a third of the failing translations
- **Retrieval of similar examples (RAG):** the 4 closest sentences from a reviewed example pool are added to every translation prompt
- **Installable web app** (manifest + service worker) with a demo video
- **Rate limiting** per visitor and globally, so the public server can't drain the API quota
- **300-sentence Telglish dataset**, LLM-drafted and reviewed by a native speaker, with a local review tool ([data/README.md](data/README.md))
- **Evaluation pipeline:** detection accuracy, chrF, LLM-as-a-judge, per-category scores, strategy experiments
- **82 Python tests + 6 JavaScript tests** (offline, demo mode), GitHub Actions CI, Docker image, Vercel deploy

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

**Translating a message:**

```
Extension ──POST /api/translate/stream──▶ FastAPI
                                          │ 1. rate limit (per visitor + global)
                                          │ 2. retrieve the 4 most similar pool sentences
                                          │    (character n-gram TF-IDF, <1 ms)
                                          │ 3. ask the model to write the message in
                                          │    Telugu script first (the "pivot")
                                          │ 4. build prompt: Telugu rules (dialects, spelling,
                                          │    slang) + fixed examples + retrieved examples
                                          │    + Telugu script + message
                                          │ 5. stream the answer; language detection runs
                                          │    in parallel the whole time (JSON)
   ◀── event: meta (examples, script) ────┤
   ◀── event: token "What" ───────────────┤ ◀── tokens from Gemini Flash-Lite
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
| **Write it in Telugu script first** | Error analysis showed most mistakes were everyday verbs misread in English letters. Models know Telugu script far better, so a first step writes it out. It fixed 13 of 37 failing sentences and broke none of 10 correct ones. If that step fails, the app translates directly instead of erroring (tested). |
| **The extension reads the page; the server never sees WhatsApp** | No WhatsApp login, API or scraping server: the content script reads only what is already on the user's screen, and only on a click. |
| **Message ids in the summary** | The model cites `m12`-style ids for each detail; the server drops ids that don't exist, and the panel shows the original message behind every detail, so a reader can check the summary. |
| **Dates parsed from all messages at once** | WhatsApp writes dates in the computer's locale. `27/11` vs `11/27` is decided from every date in the chat (a part above 12 must be the day), not message by message. |
| **Gemini Flash-Lite as the default model**, GPT-OSS-120B as fallback | Gemini scored 97.1% against GPT-OSS's 77.1% on the full test set; prompting alone never fixed GPT-OSS's dialect errors. The fallback keeps the app working when Gemini's free daily quota (500 requests) runs out. Both are reached through the same OpenAI-compatible client, so switching was a config change, as it was when the provider retired Llama mid-project. |

## Limitations

- **Summaries are measured on short chats** (15 drafted chats of 6–10 messages, reviewed and revised by a native speaker). Real group chats are longer and messier, so the 98–100% there is an upper bound.
- **WhatsApp Web can change its page structure** at any time, which would break reading messages. The extension relies on one stable attribute (`data-pre-plain-text`) and falls back where it can.
- **Text only:** voice notes, images and stickers aren't summarized.
- **97% is on clean, LLM-drafted test sentences.** Real chat is messier, so real-world accuracy will be lower; real messages from groups are the next thing to add to the test set.
- **The test sentences were LLM-drafted** (then reviewed by a native speaker). They're cleaner than real chat, so the score is an upper bound.
- **Free-tier API limits:** Gemini allows 500 requests a day and each translation uses 2 (Telugu-script step + answer), shared with summaries; after that, GPT-OSS on Groq (about 200k tokens a day) takes over. The public server is rate-limited accordingly.
- **A translation takes about 2–3 s** (the Telugu-script step plus the answer), and Gemini sends the answer in one piece rather than word by word.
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

**4. Run** and open <http://localhost:8000> for the website (API docs at `/docs`):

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
docker build -t bhashify . && docker run -p 8000:8000 --env-file .env bhashify
```

### Deploy

The live site runs on [Vercel](https://vercel.com): import this repo, add `GROQ_API_KEY`, `GEMINI_API_KEY` and `TRUST_PROXY=1` as environment variables, and deploy. Every push to `main` redeploys. [vercel.json](vercel.json) gives the function up to 60 s (long summaries), and [.vercelignore](.vercelignore) keeps docs, tests and eval data out of the upload. The `Dockerfile` runs it on any Docker host instead.

## Project structure

```
├── extension/        # Chrome extension: manifest, side panel, WhatsApp content script
├── app/
│   ├── summarize.py  # chat summaries for the extension (map-reduce, JSON clean-up)
│   ├── prompts.py    # ★ prompt design: Telugu rules, few-shot examples
│   ├── retrieval.py  # similar-example search (TF-IDF over character n-grams)
│   ├── detect.py     # LLM language + dialect detection
│   ├── ratelimit.py  # per-visitor and global rate limits
│   ├── llm.py        # model calls: streaming, JSON mode, demo mode
│   ├── main.py       # FastAPI server + SSE streaming endpoint
│   └── config.py     # settings from environment variables
├── static/           # website (installable web app: manifest + service worker), demo video
├── data/             # Telglish dataset (300 reviewed sentences, held-out test split)
├── eval/             # evaluation, strategy experiments, RESULTS.md
├── tools/            # dataset review tool, icon generator, demo video
├── tests/            # 82 pytest tests + JS tests for the message parser (offline)
└── docs/             # learning notes on every concept used
```

## Roadmap

- [x] WhatsApp Web extension: summaries of any period, who said what, important details, translations
- [x] Measure summaries: 15 drafted group chats with must-have facts, scored for kept, wrong and invented details (100% after an open-question rule)
- [ ] Summaries on real (consented) and longer group chats
- [x] Installable web app and demo video
- [ ] Publish on the Chrome Web Store
- [x] Test a Telugu-script pivot and adopt it (+3.5 points on the full test set; see eval/RESULTS.md)
- [x] Confirm the pivot with a full 140-sentence run (77.1%)
- [x] A separate set of 100 hard chat messages with their earlier messages; use that context when translating (75 → 82)
- [x] A reviewed slang dictionary used as a reference (slang 14 → 17 of 20), and rules for sarcasm and short agreements
- [x] Test temperature 0 for repeatable answers: it doesn't help with Gemini (3 in 4 answers still change between runs), so prompt changes are compared over two or more runs instead
- [ ] Add real (consented) chat messages to the test set and report their score separately
- [x] Full 140-sentence run with Gemini Flash-Lite (97.1%) and make it the default, with a GPT-OSS fallback
- [ ] Compare with a stronger or Indic-specialised model
- [ ] Fine-tune a small model on Telglish → English pairs and compare it with prompting

## License

MIT
