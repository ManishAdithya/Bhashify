"""
Terminal version of Bhashify — the simplest possible way to see streaming.

    python cli.py                      # interactive chat, translate mode
    python cli.py --mode support       # act as a support agent
    python cli.py "nenu repu vastanu"  # one-shot translation
"""

import argparse
import asyncio
import sys

from app import config
from app.detect import safe_detect
from app.llm import LLMError, stream_chat
from app.prompts import MODES, build_messages
from app.retrieval import similar_examples


async def answer(text: str, mode: str, model: str, history: list[dict]) -> str:
    detection = asyncio.create_task(safe_detect(text))  # runs while the answer streams
    examples = similar_examples(text, config.RETRIEVAL_K)
    messages = build_messages(mode, text, history, [(e.text, e.reference) for e in examples])
    full = ""
    try:
        async for piece in stream_chat(messages, model):
            print(piece, end="", flush=True)  # flush=True -> show each token immediately
            full += piece
    except LLMError as exc:
        print(f"\n\033[31mError: {exc}\033[0m")
    det = await detection
    print(f"\n\033[2m[{det.get('label')} · {model}]\033[0m\n")
    return full


async def main() -> None:
    p = argparse.ArgumentParser(description="Bhashify CLI")
    p.add_argument("text", nargs="*", help="text to process (omit for interactive mode)")
    p.add_argument("--mode", choices=list(MODES), default="translate")
    p.add_argument("--model", default=config.DEFAULT_MODEL)
    args = p.parse_args()

    if config.DEMO_MODE:
        print("\033[33m(demo mode: no API key found — set GROQ_API_KEY in .env)\033[0m\n")

    if args.text:
        await answer(" ".join(args.text), args.mode, args.model, [])
        return

    print(f"Bhashify · mode={args.mode} · Ctrl+C or 'exit' to quit\n")
    history: list[dict] = []
    while True:
        try:
            text = input("\033[1myou>\033[0m ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if text.lower() in {"exit", "quit"}:
            break
        if not text:
            continue
        reply = await answer(text, args.mode, args.model, history)
        history += [{"role": "user", "content": text}, {"role": "assistant", "content": reply}]
        history = history[-12:]


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        sys.exit(0)
