"""Reading the grounded support agent's reply: which articles it cited, and whether it declined."""

from __future__ import annotations

import re

CITATION = re.compile(r"\[(kb-\d+)\]")
NO_SOURCE = "[no-source]"


def reply_part(text: str) -> str:
    """The customer-facing reply, without the English agent notes line and the '---' divider.
    Models don't always put the notes last (Gemini often writes them first), so drop them
    wherever they are."""
    lines = [ln for ln in text.splitlines()
             if ln.strip() != "---" and not ln.lstrip().startswith("_Agent notes")]
    return "\n".join(lines).strip()


def cited_ids(text: str) -> list[str]:
    """Article ids cited in the reply, in order of first appearance."""
    return list(dict.fromkeys(CITATION.findall(reply_part(text))))


def declined(text: str) -> bool:
    """True when the agent said it has no information (the [no-source] tag). It may still
    cite the support-contact article for the "chat with us from Help" handoff."""
    return NO_SOURCE in text
