# AIRomanizer 🇮🇳 → 🇬🇧

**Understands Indian languages the way people actually type them online:** Telugu, Hindi, Tamil, Kannada, Malayalam, Marathi and Bengali written in English letters and mixed with English ("Telglish", "Hinglish", "Tanglish" …).

> *"nenu ninna order chesanu kani inka delivery raledu"* → **"I placed an order yesterday, but it still hasn't been delivered."**

![AIRomanizer UI (demo mode)](docs/screenshot-demo.png)

## Why this matters

Hundreds of millions of Indian users type their own language in Roman script, mixing in English words, with no fixed spelling. Classic translation tools expect native script (తెలుగు, हिन्दी) and break on this. Customer support, social media moderation and chatbots in India all need to handle it. This project uses a large language model (LLM) plus careful prompt design to handle it.

## Features

| Feature | What it shows you know |
|---|---|
| **5 modes**: Translate · Explain (word by word) · Native script (తెలుగు/हिन्दी/தமிழ்…) · Chat assistant (replies in *your* style) · Customer-support agent | Prompt engineering, role prompting, few-shot examples, output formats |
| **Token-by-token streaming** over Server-Sent Events, with time-to-first-token stats | Streaming APIs, async Python, latency vs. user experience |
| **Instant rule-based language detection** (shown while you type), passed to the LLM as a hint | Baselines, simple classifiers, combining rules with ML |
| **Structured "Insights"**: intent, sentiment, urgency, entities, suggested reply as **JSON** | JSON mode / structured output, using LLMs as classifiers |
| **Multi-turn chat memory** | The API is stateless, so the app sends the conversation history each time |
| **Pick any model**: Llama 3.3 70B, Llama 4 Maverick/Scout, GPT-OSS-120B, … or a local model via Ollama | Provider-agnostic design (OpenAI-compatible API) |
| **Evaluation script**: detector accuracy, chrF score, LLM-as-a-judge | Measuring quality instead of guessing |
| **Offline demo mode + 13 automated tests** | Testing without paying for API calls |
| **Dockerfile** | Deployment |

## Quick start (5 minutes)

**1. Get a free API key** at [console.groq.com/keys](https://console.groq.com/keys). Groq runs Llama models very fast and has a free tier.

**2. Install** (you need Python 3.10 or newer):

```bash
cd ai-romanizer
```

```bash
python -m venv .venv
```

```bash
source .venv/bin/activate
```

(On Windows, run `.venv\Scripts\activate` instead.)

```bash
pip install -r requirements.txt
```

**3. Add your key:**

```bash
cp .env.example .env
```

Then open `.env` and paste your key after `GROQ_API_KEY=`.

**4. Run the web app:**

```bash
uvicorn app.main:app --reload
```

Open <http://localhost:8000>. Interactive API docs are at <http://localhost:8000/docs>.

> No key yet? The app still runs in **demo mode**, with a fake offline "model", so you can explore the UI and run the tests.

### Other ways to run it

Terminal chat, so you can watch tokens stream:

```bash
python cli.py
```

```bash
python cli.py --mode support "na payment cut ayindi kani order confirm kaledu"
```

Run the tests:

```bash
pytest -q
```

Evaluate quality (use `--judge` for LLM-as-a-judge scores):

```bash
python -m eval.run_eval --llm --judge
```

Run with Docker:

```bash
docker build -t airomanizer .
```

```bash
docker run -p 8000:8000 --env-file .env airomanizer
```

## How it works

```
Browser ──POST /api/translate/stream──▶ FastAPI
                                          │ 1. rule-based detector → "Telugu (100%)"
                                          │ 2. build prompt: system rules + few-shot examples
                                          │                  + chat history + user text
                                          │ 3. call LLM with stream=True
   ◀── event: meta  (detected language) ──┤
   ◀── event: token "I"  ─────────────────┤ ◀── tokens from Llama on Groq
   ◀── event: token " placed" ────────────┤
   ◀── ...                                │
   ◀── event: done  (timings) ────────────┘
```

## Project structure

```
ai-romanizer/
├── app/
│   ├── config.py     # settings from .env (model, provider, limits)
│   ├── detect.py     # rule-based romanized-language detector (the baseline)
│   ├── prompts.py    # ★ all prompt design: modes, rules, few-shot examples
│   ├── llm.py        # talks to the LLM: streaming, JSON mode, demo mode
│   └── main.py       # FastAPI server + SSE streaming endpoint
├── static/           # web UI (plain HTML/CSS/JS, no framework)
├── cli.py            # terminal chat
├── eval/             # test set + evaluation script (accuracy, chrF, LLM judge)
├── tests/            # pytest tests (run offline)
└── docs/             # 📚 learning notes, start with docs/00-START-HERE.md
```

## Learning material

New to AI? Start at **[docs/00-START-HERE.md](docs/00-START-HERE.md)**. It's a guided path through every concept used here, from "what is an LLM" to evaluation and deployment, with curated free resources and interview prep.

## Resume bullets

- Built **AIRomanizer**, a FastAPI + Llama 3.3 70B app that translates and understands romanized, code-mixed Indian languages (Telugu, Hindi, Tamil + 4 more) into English, native script, or structured JSON (intent, sentiment, entities).
- Designed few-shot prompts for 5 task modes and **streamed responses token by token** over Server-Sent Events, with time-to-first-token around a few hundred ms on Groq.
- Added a rule-based language-detection baseline (92% on a 25-sentence test set) and an evaluation harness (chrF + LLM-as-a-judge) to compare models like Llama 3.3 and Llama 4.
- Targets how Indian users actually type online, a key need for vernacular customer support.

*(Replace the numbers with your own once you've run the eval with a real key.)*

## License

MIT. Use it, learn from it, build on it.
