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

# Default model. Llama 3.3 70B is a strong, cheap, very fast open-weights model
# on Groq. You can override it with LLM_MODEL in your .env file.
DEFAULT_MODEL = os.getenv("LLM_MODEL", "llama-3.3-70b-versatile")

# Models shown in the UI dropdown. Model names change over time — if a provider
# retires one, just edit this list (or the LLM_MODELS env var, comma-separated).
AVAILABLE_MODELS = [
    m.strip()
    for m in os.getenv(
        "LLM_MODELS",
        ",".join(
            [
                "llama-3.3-70b-versatile",                     # Meta Llama 3.3 70B
                "meta-llama/llama-4-maverick-17b-128e-instruct",  # Meta Llama 4 Maverick (MoE)
                "meta-llama/llama-4-scout-17b-16e-instruct",   # Meta Llama 4 Scout (MoE, cheaper)
                "openai/gpt-oss-120b",                         # OpenAI open-weights model
                "llama-3.1-8b-instant",                        # tiny + very fast, lower quality
            ]
        ),
    ).split(",")
    if m.strip()
]
if DEFAULT_MODEL not in AVAILABLE_MODELS:
    AVAILABLE_MODELS.insert(0, DEFAULT_MODEL)

# --- Generation settings ----------------------------------------------------
# Temperature controls randomness. Translation should be faithful, so keep it low.
TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.3"))
MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "700"))

# --- App limits -------------------------------------------------------------
MAX_INPUT_CHARS = int(os.getenv("MAX_INPUT_CHARS", "1500"))
MAX_HISTORY_TURNS = int(os.getenv("MAX_HISTORY_TURNS", "6"))

# Demo mode: if there is no API key we fall back to a fake, offline "LLM" so
# the app, the UI and the tests still run. Force it with DEMO_MODE=1.
DEMO_MODE = os.getenv("DEMO_MODE", "0") == "1" or not LLM_API_KEY
