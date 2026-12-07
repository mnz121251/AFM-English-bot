"""Unit tests for corrector.py -- parsing and formatting only.

No Gemini call is made here, so no API key or network is needed.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from corrector import (  # noqa: E402
    FALLBACK_SORRY,
    format_correction,
    parse_response,
)


def test_parse_valid_json():
    raw = (
        '{"is_correct": false, "corrected": "I agree with you", '
        '"why_bn": "agree-এর আগে am বসে না।", '
        '"natural": "Yeah, I\'m with you on that.", '
        '"is_joke": false, "punchline": ""}'
    )
    result = parse_response(raw)
    assert result["is_correct"] is False
    assert result["corrected"] == "I agree with you"
    assert "am বসে না" in result["why_bn"]
    assert result["natural"] == "Yeah, I'm with you on that."


def test_parse_json_with_markdown_fences():
    raw = '```json\n{"is_correct": true, "corrected": "I went home.", "why_bn": "", "natural": "I headed home.", "is_joke": false, "punchline": ""}\n```'
    result = parse_response(raw)
    assert result["is_correct"] is True
    assert result["corrected"] == "I went home."


def test_parse_bad_json_falls_back_without_crashing():
    result = parse_response("this is not json at all")
    assert result["corrected"] == "this is not json at all"
    assert result["is_correct"] is False


def test_format_wrong_sentence():
    result = {
        "is_correct": False,
        "corrected": "I agree with you",
        "why_bn": "agree-এর আগে am বসে না।",
        "natural": "Yeah, I'm with you on that.",
        "is_joke": False,
        "punchline": "",
    }
    text = format_correction("I am agree with you", result)
    assert text.startswith("✏️ Corrected: I agree with you")
    assert "কেন ভুল: agree-এর আগে am বসে না।" in text
    assert "Natural way: Yeah, I'm with you on that." in text
    assert "Punchline" not in text


def test_format_wrong_sentence_with_punchline():
    result = {
        "is_correct": False,
        "corrected": "My English is so good, even Google Translate is confused.",
        "why_bn": "",
        "natural": "My English is so good, even Google Translate gives up.",
        "is_joke": True,
        "punchline": "My English is so good, even Google Translate asks me for help.",
    }
    text = format_correction("My english is so good even google translate confused", result)
    assert "😄 Punchline:" in text


def test_format_correct_sentence():
    result = {
        "is_correct": True,
        "corrected": "I went to the market yesterday.",
        "why_bn": "",
        "natural": "I headed to the market yesterday.",
        "is_joke": False,
        "punchline": "",
    }
    text = format_correction("I went to the market yesterday.", result)
    assert text.startswith("✅ ঠিক আছে!")
    assert "Natural: I headed to the market yesterday." in text


def test_fallback_sorry_is_bengali():
    assert "দুঃখিত" in FALLBACK_SORRY
