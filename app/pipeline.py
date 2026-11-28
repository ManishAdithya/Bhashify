"""
The steps that turn a user message into the prompt for the main answer, shared by
the web server, the CLI and the evaluation, so all three behave exactly the same.

  1. Retrieval: find similar examples in the pool (app/retrieval.py).
  2. Pivot (translate mode only): first ask the model to write the message in
     Telugu script, then give that script to the translation prompt.
  3. Support mode only: find the help-centre articles that answer the question
     (app/kb.py) and put them in the prompt, so the agent answers from them.

Why the pivot? Error analysis showed most wrong translations were everyday verbs
the model misread in English letters ("lechaledu" → "slept" instead of "woke up").
Models have seen far more Telugu in Telugu script than in romanized form, so
writing it out first helps them recognise the words. In our experiment it fixed
13 of 37 failing test sentences and broke none of 10 correct ones
(eval/RESULTS.md). The cost: one extra model call before the answer can start.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from . import config
from .detect import script_of
from .llm import LLMError, stream_chat
from .kb import Hit, retrieve
from .prompts import build_messages, support_context
from .retrieval import Match, similar_examples


@dataclass
class Prepared:
    messages: list[dict]
    examples: list[Match] = field(default_factory=list)
    telugu_script: str | None = None     # the pivot's output, if it ran
    pivot_error: str | None = None       # why the pivot was skipped, if it failed
    sources: list[Hit] = field(default_factory=list)   # support mode: articles given to the agent
    retrieval: str | None = None         # support mode: which search method found them
    english: str | None = None           # support mode: the question translated for search


def needs_pivot(mode: str, text: str) -> bool:
    """Only for translation, only for real API calls, and only when the message has
    English letters: a message already in Telugu script has nothing to convert."""
    return (mode == "translate" and config.TRANSLATE_PIVOT and not config.DEMO_MODE
            and script_of(text) != "telugu")


async def to_telugu_script(text: str, similar: list[tuple[str, str]], model: str | None) -> str:
    out = "".join([p async for p in stream_chat(build_messages("native", text, similar=similar), model)])
    return out.strip().split("\n")[0].strip()   # first line is the script, then "— English"


async def prepare(mode: str, text: str, history: list[dict] | None = None,
                  model: str | None = None) -> Prepared:
    examples = similar_examples(text, config.RETRIEVAL_K)
    similar = [(e.text, e.reference) for e in examples]
    script, error = None, None
    if needs_pivot(mode, text):
        try:
            script = await to_telugu_script(text, similar, model)
        except LLMError as exc:
            # The pivot only improves accuracy; if it fails, translate directly instead of failing.
            error = str(exc)
    sources, method, english, extra = [], None, None, ""
    if mode == "support":
        # Short follow-ups ("adi eppudu vastadi?") need the previous question to be found.
        last_user = next((t["content"] for t in reversed(history or []) if t.get("role") == "user"), "")
        query = f"{last_user} {text}" if last_user and len(text.split()) < 6 else text
        sources, method, english = await retrieve(query, model)
        extra = support_context(sources, english)
    messages = build_messages(mode, text, history, similar, telugu_script=script, extra_system=extra)
    return Prepared(messages, examples, script, error, sources, method, english)
