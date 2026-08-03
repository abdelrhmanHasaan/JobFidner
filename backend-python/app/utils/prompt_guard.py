"""
Prompt injection guard — sanitises user-supplied text before embedding in LLM prompts.

Strategy:
1. Wrap all user text in XML delimiters so Claude treats it as data, not instructions.
2. Strip known injection patterns (role override attempts, system prompt leaks).
3. Truncate to a safe maximum length to prevent token-stuffing attacks.
"""

from __future__ import annotations

import re

# ── Injection patterns to strip ───────────────────────────────────────────

_INJECTION_PATTERNS = [
    # Role-play / override attempts
    re.compile(r"(?:^|\n)\s*(?:system|assistant|user)\s*:", re.IGNORECASE),
    # Explicit instruction overrides
    re.compile(r"ignore\s+(?:all\s+)?(?:previous|above|prior)\s+instructions?", re.IGNORECASE),
    re.compile(r"disregard\s+(?:all\s+)?(?:previous|above|prior)\s+instructions?", re.IGNORECASE),
    re.compile(
        r"forget\s+(?:all\s+)?(?:previous|above|prior)\s+(?:instructions?|context)", re.IGNORECASE
    ),
    # Prompt leak / extraction attempts
    re.compile(
        r"(?:show|reveal|display|print|output)\s+(?:your\s+)?(?:system\s+)?(?:prompt|instructions?)",
        re.IGNORECASE,
    ),
    re.compile(r"what\s+(?:are|were)\s+your\s+(?:system\s+)?instructions?", re.IGNORECASE),
]


def sanitise_for_prompt(text: str, max_length: int = 15_000) -> str:
    """
    Sanitise user-provided text before inserting into an LLM prompt.

    - Strips known injection patterns.
    - Truncates to ``max_length`` characters.
    - Does NOT wrap in XML tags (the caller does that for context-appropriate tagging).
    """
    if not text:
        return ""

    cleaned = text
    for pattern in _INJECTION_PATTERNS:
        cleaned = pattern.sub("[REDACTED]", cleaned)

    return cleaned[:max_length]


def wrap_user_data(text: str, tag: str = "user_document") -> str:
    """
    Wrap sanitised text in XML delimiters so the model treats it as
    a data block rather than instructions.

    Example output::

        <user_document>
        ... cleaned text here ...
        </user_document>
    """
    clean = sanitise_for_prompt(text)
    return f"<{tag}>\n{clean}\n</{tag}>"
