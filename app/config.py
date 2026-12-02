"""
Central configuration.

Every setting is read from environment variables (or a `.env` file), so you can
switch LLM providers or models WITHOUT touching code. This is the
"12-factor app" idea: config lives in the environment, code lives in git.
"""

import os

from dotenv import load_dotenv

load_dotenv()  # reads a .env file in the project root, if one exists


# --- LLM provider -----------------------------------------------------------
# We talk to the model through the *OpenAI-compatible* Chat Completions API.
# Groq, Together, OpenRouter, Fireworks and a local Ollama server all speak this
# same "dialect", so changing provider = changing these two values.
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1")
LLM_API_KEY = os.getenv("LLM_API_KEY") or os.getenv("GROQ_API_KEY", "")

# Optional second provider: Google Gemini, through its OpenAI-compatible endpoint.
# Models named "gemini-..." go there; everything else (incl. the eval judge) stays
# on LLM_BASE_URL. Lets the eval compare a Gemini model without moving the judge.
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_BASE_URL = os.getenv("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/")
# A separate key (its own Google project, so its own free daily quota) for the evaluation
# scripts, so testing never uses up the live site's quota. The site itself never reads it.
GEMINI_EVAL_KEY = os.getenv("GEMINI_EVAL_KEY", "")


def use_eval_key() -> bool:
    """Called by the eval scripts: send Gemini calls on the eval key, if one is set."""
    global GEMINI_API_KEY
    if GEMINI_EVAL_KEY:
        GEMINI_API_KEY = GEMINI_EVAL_KEY
    return bool(GEMINI_EVAL_KEY)

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-flash-lite-latest")
GROQ_MODEL = "openai/gpt-oss-120b"     # OpenAI's open-weights model, on Groq

# Default model: Gemini Flash-Lite when there is a Gemini key. On the 140-sentence test
# set it got 97.1% of translations right, GPT-OSS-120B 77.1% (eval/RESULTS.md section 6).
# Without a Gemini key, GPT-OSS on Groq. Override with LLM_MODEL in .env.
DEFAULT_MODEL = os.getenv("LLM_MODEL") or (GEMINI_MODEL if GEMINI_API_KEY else GROQ_MODEL)

# When a Gemini call fails (daily free quota used up, rate limit, overload), retry once
# on this model instead of failing. Empty = no fallback (the evaluation turns it off,
# so a Gemini score is never secretly a GPT-OSS score).
FALLBACK_MODEL = os.getenv("LLM_FALLBACK_MODEL", GROQ_MODEL)

# Models shown in the UI dropdown. Model names change over time — if a provider
# retires one, just edit this list (or the LLM_MODELS env var, comma-separated).
AVAILABLE_MODELS = [
    m.strip()
    for m in os.getenv(
        "LLM_MODELS",
        ",".join(
            [
                "openai/gpt-oss-120b",   # OpenAI open-weights, 120B (mixture of experts)
                "qwen/qwen3.8-27b",      # Alibaba Qwen, very fast
                "openai/gpt-oss-20b",    # smaller + cheaper GPT-OSS
            ]
        ),
    ).split(",")
    if m.strip()
]
# With a Gemini key, offer the Gemini model too (it's then also the default).
if GEMINI_API_KEY and GEMINI_MODEL and GEMINI_MODEL not in AVAILABLE_MODELS:
    AVAILABLE_MODELS.append(GEMINI_MODEL)
if DEFAULT_MODEL not in AVAILABLE_MODELS:
    AVAILABLE_MODELS.insert(0, DEFAULT_MODEL)

# Model used only to detect the language, in parallel with the main answer. In our
# tests the 120B model rejected Tamil/Kannada look-alikes far better than 20B.
DETECT_MODEL = os.getenv("LLM_DETECT_MODEL", "openai/gpt-oss-120b")

# GPT-OSS models "think" before answering. Low effort keeps replies fast (~0.5 s
# to first token instead of ~1.3 s); use "medium"/"high" for harder inputs.
REASONING_EFFORT = os.getenv("LLM_REASONING_EFFORT", "low")

# How many similar examples to retrieve from the example pool for each message
# (see app/retrieval.py). 0 turns retrieval off — handy for measuring its effect.
RETRIEVAL_K = int(os.getenv("RETRIEVAL_K", "4"))

# Translate mode: write the message in Telugu script first, then translate (see
# app/pipeline.py). Fixed ~1 in 3 failing translations in our tests; costs one extra call.
TRANSLATE_PIVOT = os.getenv("TRANSLATE_PIVOT", "1") == "1"

# --- Grounded support agent (see app/kb.py) ----------------------------------
# How support mode finds help-centre articles: lexical | translate | embed | hybrid,
# or "auto" = embed when GEMINI_API_KEY is set, else translate (lexical in demo mode).
SUPPORT_RETRIEVAL = os.getenv("SUPPORT_RETRIEVAL", "auto")
SUPPORT_K = int(os.getenv("SUPPORT_K", "3"))          # articles given to the agent
EMBED_MODEL = os.getenv("EMBED_MODEL", "gemini-embedding-2")  # multilingual embeddings

# --- Chat summaries for the WhatsApp extension (see app/summarize.py) ---------
# Empty = Gemini when GEMINI_API_KEY is set (huge context, best on Telglish), else DEFAULT_MODEL.
SUMMARY_MODEL = os.getenv("SUMMARY_MODEL", "")
SUMMARY_CHUNK_CHARS = int(os.getenv("SUMMARY_CHUNK_CHARS", "12000"))          # Groq: 8k tokens/min
SUMMARY_CHUNK_CHARS_GEMINI = int(os.getenv("SUMMARY_CHUNK_CHARS_GEMINI", "150000"))
SUMMARY_MAX_PARTS = int(os.getenv("SUMMARY_MAX_PARTS", "3"))
SUMMARY_MAX_MESSAGES = int(os.getenv("SUMMARY_MAX_MESSAGES", "3000"))
SUMMARY_MAX_TOKENS = int(os.getenv("SUMMARY_MAX_TOKENS", "1800"))

# --- Generation settings ----------------------------------------------------
# Temperature controls randomness. Translation should be faithful, so keep it low.
TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.3"))
MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "700"))
# Gemini's hidden thinking counts against max_tokens and, even at "low" effort, sometimes
# used ~620 of 700 tokens, cutting the answer off mid-sentence. Extra room for Gemini only.
GEMINI_THINKING_TOKENS = int(os.getenv("GEMINI_THINKING_TOKENS", "2048"))

# --- App limits -------------------------------------------------------------
MAX_INPUT_CHARS = int(os.getenv("MAX_INPUT_CHARS", "1500"))
MAX_HISTORY_TURNS = int(os.getenv("MAX_HISTORY_TURNS", "6"))

# --- Rate limits (only when the app makes real API calls) --------------------
# See app/ratelimit.py. Defaults suit Groq's free tier; raise them on a paid plan.
RATE_LIMIT_ENABLED = os.getenv("RATE_LIMIT_ENABLED", "1") == "1"
RATE_LIMIT_PER_MINUTE = int(os.getenv("RATE_LIMIT_PER_MINUTE", "6"))
RATE_LIMIT_PER_DAY = int(os.getenv("RATE_LIMIT_PER_DAY", "20"))
GLOBAL_DAILY_LIMIT = int(os.getenv("GLOBAL_DAILY_LIMIT", "40"))
# Set to 1 only behind a hosting proxy (Vercel, Fly, ...) so the visitor's real IP is used.
TRUST_PROXY = os.getenv("TRUST_PROXY", "0") == "1"

# Demo mode: if there is no API key we fall back to a fake, offline "LLM" so
# the app, the UI and the tests still run. Force it with DEMO_MODE=1.
DEMO_MODE = os.getenv("DEMO_MODE", "0") == "1" or not LLM_API_KEY
