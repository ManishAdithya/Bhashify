# 📚 Start Here: Your learning path

You built (or are about to build) an AI project. These notes explain **every idea used in it**, assuming you're new to AI. Read them in order. Each one takes 15–30 minutes, and each ends with a small exercise you can do in *this* codebase.

## The big picture in one paragraph

A **Large Language Model (LLM)** like GPT-OSS or Llama is a program that has read a huge amount of text and learned to predict the next piece of text. If you give it the right instructions (**prompt engineering**), it can translate, explain, classify or chat. We don't train the model ourselves. We **call it over the internet through an API** (Groq hosts the model for us), **stream** its answer back to a web page piece by piece so it feels fast, and **measure** how good the answers are. That's what most real-world "AI engineering" jobs are today.

## Reading order

| # | Doc | You'll learn | Code to look at |
|---|---|---|---|
| 1 | [01-llm-basics.md](01-llm-basics.md) | What an LLM is, tokens, temperature, context window, open vs. closed models, reasoning models, why GPT-OSS | `app/config.py` |
| 2 | [02-prompt-engineering.md](02-prompt-engineering.md) | System prompts, few-shot, output formats, JSON mode, common mistakes | `app/prompts.py` ★ |
| 3 | [03-streaming-and-sse.md](03-streaming-and-sse.md) | Why streaming feels faster, async generators, Server-Sent Events | `app/llm.py`, `app/main.py`, `static/app.js` |
| 4 | [04-backend-fastapi.md](04-backend-fastapi.md) | APIs, HTTP, JSON, FastAPI, Pydantic validation, env vars and secrets | `app/main.py` |
| 5 | [05-code-mixing-and-transliteration.md](05-code-mixing-and-transliteration.md) | The actual NLP problem: romanization, code-mixing, dialects; LLM detection and retrieval | `app/detect.py`, `app/retrieval.py` |
| 6 | [06-evaluation.md](06-evaluation.md) | How to measure quality: test splits, chrF, LLM-as-a-judge and its biases, data leakage | `eval/run_eval.py`, `eval/RESULTS.md` |
| 7 | [07-deployment.md](07-deployment.md) | Docker, hosting, rate limits, CI, security basics | `vercel.json`, `Dockerfile`, `app/ratelimit.py` |
| 8 | [08-code-walkthrough.md](08-code-walkthrough.md) | Follow one request through every file, line by line | everything |
| 9 | [09-glossary.md](09-glossary.md) | Every buzzword in one place | — |
| 10 | [10-resources.md](10-resources.md) | Hand-picked free courses, videos, papers | — |
| 11 | [11-interview-and-next-steps.md](11-interview-and-next-steps.md) | How to present this project, likely interview questions, ideas to extend it | — |
| 12 | [12-chrome-extension.md](12-chrome-extension.md) | How the WhatsApp extension works: Manifest V3, content scripts, side panel, messaging, chat summaries | `extension/`, `app/summarize.py` |

## Suggested 2-week plan

| Days | Do this |
|---|---|
| 1–2 | Get the app running (README quick start). Play with every mode. Read docs 1–2. |
| 3–4 | Edit `app/prompts.py`: add an example, change a rule, see what changes. Read doc 3. |
| 5–6 | Read doc 4 and doc 8. Open `http://localhost:8000/docs` and call each endpoint by hand. |
| 7–8 | Read doc 5. Try `similar_examples()` in a Python shell and test spelling variants in the UI. |
| 9–10 | Read doc 6 and `eval/RESULTS.md`. Run `python -m eval.run_eval --limit 20 --judge` and read the failures. |
| 11–12 | Read doc 7. Deploy it on Vercel so you have a live link for your resume. |
| 13–14 | Read doc 11. Pick one extension idea and build it. Practise explaining the project out loud. |

## Prerequisites (and where to get them fast)

- **Python basics** (functions, lists, dicts, classes): if shaky, do the first half of *Python for Everybody* (see [10-resources.md](10-resources.md)).
- **Terminal basics**: `cd`, `ls`, running commands.
- **Git basics**: `git add`, `git commit`, `git push`, so you can put this on GitHub.

You do **not** need calculus, linear algebra, or a GPU to build LLM applications. Those matter if you later want to *train* models, and the resources list covers that path too.
