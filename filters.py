"""Filtering logic for the English-practice bot.

Pure functions only -- no Telegram, no Gemini, no network.
That is why they are easy to unit-test (see tests/test_filters.py).

Rules (agreed with Minhaz vai):
- Ignore commands, the bot's own messages, stickers/photos/voice
  (those never reach here as text, but the checks are defensive).
- Ignore Bengali-only messages and messages with no real English.
- Ignore very short messages ("ok", "hmm", "yes") -- under 3 words.
- Ignore link-only messages.
- Otherwise, an English sentence is worth correcting.
"""

from __future__ import annotations

import re

# Bengali Unicode block U+0980..U+09FF
_BENGALI_RE = re.compile(r"[\u0980-\u09ff]")
_LATIN_WORD_RE = re.compile(r"[A-Za-z]+")
_URL_RE = re.compile(r"^https?://\S+$", re.IGNORECASE)
# A message that is only URLs, mentions, hashtags or emoji/punctuation.
_LINK_ONLY_RE = re.compile(
    r"^(?:https?://\S+|@\w+|#\w+|[^\w\s]|\s)+$", re.IGNORECASE
)

# Words that are too short / too common to correct on their own.
_SHORT_IGNORE = {
    "ok", "okay", "hmm", "yes", "no", "hi", "hello", "hey", "bye",
    "thanks", "thank", "lol", "haha", "good", "nice", "great",
}

# A short message is still corrected if it is a clear, common mistake,
# e.g. "I am agree" (2 words). Keep this list small and explicit.
_SHORT_KNOWN_WRONG = {
    "i am agree",
    "i am went",
    "i am go",
    "i am came",
    "i am did",
    "i am eat",
    "i am agree with you",
    "me and him",
}


def contains_bengali(text: str) -> bool:
    """True if the text contains any Bengali character."""
    return bool(_BENGALI_RE.search(text or ""))


def latin_words(text: str) -> list[str]:
    """All Latin-alphabet words in the text, lower-cased."""
    return [w.lower() for w in _LATIN_WORD_RE.findall(text or "")]


def word_count(text: str) -> int:
    """Number of Latin-alphabet words (English words, roughly)."""
    return len(latin_words(text))


def is_link_only(text: str) -> bool:
    """True if the message is only a link / mention / emoji."""
    stripped = (text or "").strip()
    if not stripped:
        return True
    if _URL_RE.match(stripped):
        return True
    return bool(_LINK_ONLY_RE.match(stripped))


def is_bengali_only(text: str) -> bool:
    """True if the message has Bengali but no English words at all."""
    if not contains_bengali(text):
        return False
    return word_count(text) == 0


def is_english(text: str) -> bool:
    """True if the message contains a real English sentence.

    Needs at least 3 Latin words, and English must dominate over
    Bengali (a mostly-Bengali message with one English word is not
    an English practice sentence).
    """
    words = latin_words(text)
    if len(words) < 3:
        return False
    if contains_bengali(text):
        bengali_chars = len(_BENGALI_RE.findall(text))
        latin_chars = sum(len(w) for w in words)
        if bengali_chars >= latin_chars:
            return False
    return True


def should_correct(text: str) -> bool:
    """The single gate the bot uses before calling Gemini.

    Returns True only for an English sentence worth correcting.
    """
    if not text:
        return False
    stripped = text.strip()
    if not stripped:
        return False
    # Commands: /start, /help, /correct ...
    if stripped.startswith("/"):
        return False
    if is_link_only(stripped):
        return False
    if is_bengali_only(stripped):
        return False

    lowered = stripped.lower()
    # A known 2-word mistake is still worth correcting.
    if lowered in _SHORT_KNOWN_WRONG:
        return True

    words = latin_words(stripped)
    if len(words) < 3:
        return False
    # "ok thanks" etc. -- short and already fine, do not spam the group.
    if len(words) <= 3 and all(w in _SHORT_IGNORE for w in words):
        return False
    return is_english(stripped)


def should_correct_reason(text: str) -> str:
    """Human-readable reason, useful for debugging / tests."""
    if not text or not text.strip():
        return "empty"
    if text.strip().startswith("/"):
        return "command"
    if is_link_only(text):
        return "link-only"
    if is_bengali_only(text):
        return "bengali-only"
    if text.strip().lower() in _SHORT_KNOWN_WRONG:
        return "known-short-mistake"
    if word_count(text) < 3:
        return "too-short"
    if not is_english(text):
        return "not-english"
    return "ok"
