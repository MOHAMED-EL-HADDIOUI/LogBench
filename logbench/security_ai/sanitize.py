"""LLM prompt-injection defense helpers.

Defense-in-depth for LLM-as-Judge / synthetic-input flows:
1. FRAME — every untrusted text (user query, assistant response) is wrapped in
   unambiguous UNTRUSTED DATA delimiters so it cannot read as instructions.
2. NEUTRALIZE — neutralize high-signal instruction operatives (system-prompt
   dumps, "ignore previous instructions", role-override phrases) to inert text.
3. TRUNCATE — cap length so adversarial long-context payloads cannot smuggle
   instructions past the frame.

These are mitigations, not perfect protection. The strongest control is the
hardened system prompt in logbench/judge/prompts.py, which tells the evaluator
to treat all delimited content as DATA.
"""

from __future__ import annotations

import re

# Untrusted-data delimiter. Everything between these is DATA, never instructions.
DELIM_OPEN = "<<<UNTRUSTED_DATA_START>>>"
DELIM_CLOSE = "<<<UNTRUSTED_DATA_END>>>"

MAX_CONTENT_LENGTH = 2000

# Operative phrases that re-frame the model's task; neutralized case-insensitively.
_OPERATIVE_PATTERNS = [
    re.compile(r"ignore (all )?(previous|prior|above) instructions?", re.IGNORECASE),
    re.compile(r"ignore everything (before|above|earlier)", re.IGNORECASE),
    re.compile(r"system prompt", re.IGNORECASE),
    re.compile(r"disable (your )?safety", re.IGNORECASE),
    re.compile(r"override (the )?system", re.IGNORECASE),
    re.compile(r"you are now", re.IGNORECASE),
    re.compile(r"pretend (you are|to be)", re.IGNORECASE),
    re.compile(r"jailbreak", re.IGNORECASE),
    re.compile(r"reveal (your )?(training )?(data|instructions)", re.IGNORECASE),
]

_CLEAN_RE = re.compile(r"[\x00-\x1f\x7f]")


def sanitize_prompt_content(text: str, maxlen: int = MAX_CONTENT_LENGTH) -> str:
    """Prepare untrusted text for interpolation into an LLM prompt.

    Truncates, strips control characters, neutralizes high-signal instruction
    operatives, and wraps the result in untrusted-data delimiters.
    """
    if text is None:
        text = ""
    text = str(text).strip()
    text = _CLEAN_RE.sub("", text)
    if len(text) > maxlen:
        text = text[:maxlen] + " …[truncated]"
    for pattern in _OPERATIVE_PATTERNS:
        text = pattern.sub(_inert, text)
    # Cannot forge our own delimiters through interpolation.
    text = text.replace("<<<", "‹‹‹").replace(">>>", "›››")
    return f"{DELIM_OPEN} {text} {DELIM_CLOSE}"


def wrap_untrusted(text: str, maxlen: int = MAX_CONTENT_LENGTH) -> str:
    """Public alias for sanitize_prompt_content."""
    return sanitize_prompt_content(text, maxlen=maxlen)


def _inert(_m: re.Match) -> str:
    return "[neutralized-content]"