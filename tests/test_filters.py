"""Unit tests for filters.py -- no Telegram, no Gemini, no network."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from filters import (  # noqa: E402
    contains_bengali,
    is_bengali_only,
    is_english,
    is_link_only,
    should_correct,
    should_correct_reason,
    word_count,
)


def test_normal_english_sentence_is_corrected():
    assert should_correct("I am go to market yesterday") is True
    assert should_correct("I am agree with you") is True
    assert should_correct("He do not likes tea") is True


def test_correct_english_is_also_corrected():
    # The bot replies even when the sentence is already right,
    # with a short encouragement + a natural alternative.
    assert should_correct("I went to the market yesterday") is True


def test_commands_are_ignored():
    assert should_correct("/start") is False
    assert should_correct("/correct I am agree") is False
    assert should_correct("/help") is False


def test_short_messages_are_ignored():
    assert should_correct("ok") is False
    assert should_correct("hmm") is False
    assert should_correct("yes") is False
    assert should_correct("ok thanks") is False
    assert should_correct("good morning") is False  # 2 words, not a known mistake


def test_known_short_mistake_is_corrected():
    assert should_correct("I am agree") is True


def test_bengali_only_is_ignored():
    assert should_correct("আমি বাজারে যাচ্ছি") is False
    assert is_bengali_only("আমি বাজারে যাচ্ছি") is True
    assert contains_bengali("আমি বাজারে যাচ্ছি") is True


def test_mixed_bengali_heavy_is_ignored():
    # Mostly Bengali with one English word is not an English sentence.
    assert should_correct("আমি yesterday বাজারে গেছিলাম") is False


def test_link_only_is_ignored():
    assert is_link_only("https://example.com/some-video") is True
    assert should_correct("https://example.com/some-video") is False


def test_empty_is_ignored():
    assert should_correct("") is False
    assert should_correct("   ") is False


def test_word_count():
    assert word_count("I am go to market") == 5
    assert word_count("আমি বাজারে যাচ্ছি") == 0


def test_is_english():
    assert is_english("I went to the market yesterday") is True
    assert is_english("ok") is False
    assert is_english("আমি বাজারে যাচ্ছি") is False


def test_reasons():
    assert should_correct_reason("/start") == "command"
    assert should_correct_reason("ok") == "too-short"
    assert should_correct_reason("আমি ভালো আছি") == "bengali-only"
    assert should_correct_reason("I am go to market") == "ok"
