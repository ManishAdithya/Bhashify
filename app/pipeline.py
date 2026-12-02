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

from . import config, slang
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
    slang_terms: list[str] = field(default_factory=list)   # dictionary entries given as hints


def needs_pivot(mode: str, text: str) -> bool:
    """Only for translation, only for real API calls, and only when the message has
    English letters: a message already in Telugu script has nothing to convert."""
    return (mode == "translate" and config.TRANSLATE_PIVOT and not config.DEMO_MODE
            and script_of(text) != "telugu")


# The pivot is where shortened chat words get repaired: once a word is written in Telugu
# script it must be a real word, so the model has to decide what "ptesa" stands for.
# Examples here must never come from a test set (checked by hand against both).
PIVOT_REPAIR = """

THIS STEP PREPARES THE MESSAGE FOR TRANSLATION, SO FIRST REPAIR IT:
- Chat messages are typed fast: vowels and whole letters get dropped ("ekda" = "ekkada", \
"vstna" = "vastunna", "tsko" = "teesko"). Restore every shortened word to its FULL form by its \
SOUND, by the rest of the sentence and by the earlier messages, then write the full form.
- Verb endings decide the meaning, so keep them exactly. After a verb, a short "-ku" or "-aku" \
is "-aku" = DON'T ("cheppku" = "cheppaku", don't tell). A short "-pa", "-poya" or "-poyna" is \
"-poyanu" = it happened to me ("nidrapoya" = I fell asleep, "mrchpoya" = I forgot). Don't turn \
a negative into a positive or a past event into a request.
- A word that looks like a name ("Rita", "Sam") is often a shortened Telugu or English word: \
prefer the reading that fits the topic of the chat.
- English words typed by sound stay English words, written as they are pronounced."""


async def to_telugu_script(text: str, similar: list[tuple[str, str]], model: str | None,
                           context: list[str] | None = None, slang_hints: str = "") -> str:
    extra = PIVOT_REPAIR + slang_hints + (chat_context(context, for_pivot=True) if context else "")
    msgs = build_messages("native", text, similar=similar, extra_system=extra)
    out = "".join([p async for p in stream_chat(msgs, model)])
    return out.strip().split("\n")[0].strip()   # first line is the script, then "— English"


def chat_context(lines: list[str], for_pivot: bool = False) -> str:
    """Earlier messages of the same chat, so short replies ("sare", "adi na?"), pronouns and
    jokes can be understood. They're context only: the model translates just the message."""
    body = "\n".join(f"- {line}" for line in lines if line.strip())
    if for_pivot:
        return ("\n\nEARLIER MESSAGES IN THIS CHAT (oldest first). Use them only to work out what "
                "shortened or misspelled words stand for; write ONLY the user's message:\n" + body)
    return ("\n\nEARLIER MESSAGES IN THIS CHAT (oldest first), for context. Translate ONLY the "
            "user's message, not these. Use them to:\n"
            "- make a SHORT REPLY's meaning clear. A reader who doesn't speak Telugu can't read the "
            "earlier messages, so \"sare\", \"ha\", \"ledu\", \"vaddu\" or \"adi\" alone are useless: say what "
            "it answers. E.g. after \"A: nee umbrella teesukellana?\", the reply \"vaddu\" means "
            "\"No, don't take my umbrella.\"\n"
            "- work out who \"it\", \"he\", \"that\" or \"there\" is, and what a typo or a "
            "half-word most likely is, given the topic.\n"
            "- notice sarcasm and jokes. Praise, thanks or \"great\" right after bad news, a mistake "
            "or a failure is almost always sarcastic. A reader without the Telugu can't hear the "
            "tone, so make it plain: after \"the bus left without us\", \"nice timing ra\" is "
            "\"Wow, great timing, man (sarcastic).\" Don't mark sincere praise as sarcastic.\n"
            "Keep the message's own person (I / you / we) and tense; don't add anything "
            "that isn't implied by the conversation.\n" + body)


async def prepare(mode: str, text: str, history: list[dict] | None = None,
                  model: str | None = None, context: list[str] | None = None) -> Prepared:
    examples = similar_examples(text, config.RETRIEVAL_K)
    similar = [(e.text, e.reference) for e in examples]
    # Chat expressions from the dictionary (app/slang.py): possible meanings, not replacements.
    found = slang.find(text) if mode != "support" else []
    slang_hints = slang.hints(found)
    script, error = None, None
    if needs_pivot(mode, text):
        try:
            script = await to_telugu_script(text, similar, model, context, slang_hints)
        except LLMError as exc:
            # The pivot only improves accuracy; if it fails, translate directly instead of failing.
            error = str(exc)
    sources, method, english, extra = [], None, None, slang_hints
    if mode == "support":
        # Short follow-ups ("adi eppudu vastadi?") need the previous question to be found.
        last_user = next((t["content"] for t in reversed(history or []) if t.get("role") == "user"), "")
        query = f"{last_user} {text}" if last_user and len(text.split()) < 6 else text
        sources, method, english = await retrieve(query, model)
        extra = support_context(sources, english)
    if context:
        extra += chat_context(context)
    messages = build_messages(mode, text, history, similar, telugu_script=script, extra_system=extra)
    if context and mode == "translate" and is_short_reply(text):
        # Measured: a rule in the system prompt alone was ignored (short replies stayed at
        # "Okay" / "Yeah, man"), partly because the retrieved examples right before the
        # message are short pairs too. A note next to the message itself is hard to miss.
        messages[-1] = {"role": "user", "content": text + SHORT_REPLY_NOTE}
    return Prepared(messages, examples, script, error, sources, method, english,
                    [e.term for e in found])


# The first version (measured: short replies 12 -> 18 of 20). Kept to compare against.
SHORT_REPLY_NOTE_V1 = ("\n\n(This is a short reply to the earlier messages. Translate it so that "
                       "someone who can't read those messages knows what it answers: not just \"No\", "
                       "but e.g. \"No, don't bring the umbrella.\" Only the translation, no notes.)")

SHORT_REPLY_NOTE = ("\n\n(This is a short reply to the earlier messages. Translate it so that "
                    "someone who can't read those messages knows what it answers: not just \"No\", "
                    "but e.g. \"No, don't bring the umbrella.\" If it agrees to a request or an "
                    "instruction, say what is agreed: after \"don't call him today\", \"sare\" is "
                    "\"Okay, I won't call him today.\" If it is sarcastic, make that plain. "
                    "Only the translation, no notes.)")


def is_short_reply(text: str) -> bool:
    return len(text.split()) <= 4
