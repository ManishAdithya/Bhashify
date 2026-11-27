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

# Default model. GPT-OSS-120B is OpenAI's open-weights model; on Groq it is fast
# and handled Telglish slang best in our tests. Override with LLM_MODEL in .env.
DEFAULT_MODEL = os.getenv("LLM_MODEL", "openai/gpt-oss-120b")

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

# --- Generation settings ----------------------------------------------------
# Temperature controls randomness. Translation should be faithful, so keep it low.
TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.3"))
MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "700"))

# --- App limits -------------------------------------------------------------
MAX_INPUT_CHARS = int(os.getenv("MAX_INPUT_CHARS", "1500"))
MAX_HISTORY_TURNS = int(os.getenv("MAX_HISTORY_TURNS", "6"))

# --- Rate limits (only when the app makes real API calls) --------------------
# See app/ratelimit.py. Defaults suit Groq's free tier; raise them on a paid plan.
RATE_LIMIT_ENABLED = os.getenv("RATE_LIMIT_ENABLED", "1") == "1"
RATE_LIMIT_PER_MINUTE = int(os.getenv("RATE_LIMIT_PER_MINUTE", "6"))
RATE_LIMIT_PER_DAY = int(os.getenv("RATE_LIMIT_PER_DAY", "20"))
GLOBAL_DAILY_LIMIT = int(os.getenv("GLOBAL_DAILY_LIMIT", "40"))
# Set to 1 only behind a hosting proxy (Render, Fly, ...) so the visitor's real IP is used.
TRUST_PROXY = os.getenv("TRUST_PROXY", "0") == "1"

# Demo mode: if there is no API key we fall back to a fake, offline "LLM" so
# the app, the UI and the tests still run. Force it with DEMO_MODE=1.
DEMO_MODE = os.getenv("DEMO_MODE", "0") == "1" or not LLM_API_KEY
