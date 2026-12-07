"""Gemini correction for the English-practice bot.

Uses the official google-genai SDK:
    from google import genai
    client = genai.Client(api_key=...)
    client.models.generate_content(model="gemini-3.5-flash-lite", contents=...)

The SDK is synchronous, so generate_content runs in a thread
(asyncio.to_thread) and never blocks the Telegram event loop.

If Gemini is missing, misconfigured, or fails, correct_text() returns
a friendly Bengali sorry-message instead of crashing -- the bot must
never die because of one bad AI call.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "gemini-3.5-flash-lite"
# Fallback tried only if the primary model keeps failing (e.g. 503 overload).
FALLBACK_MODEL = "gemini-3.5-flash"
# Transient errors worth retrying: 503 overload is temporary, Google says so.
_TRANSIENT_MARKERS = (
    "503",
    "429",
    "500",
    "502",
    "UNAVAILABLE",
    "RESOURCE_EXHAUSTED",
    "high demand",
    "overloaded",
    "temporarily",
    "try again later",
)

SYSTEM_PROMPT = """You are a friendly English teacher for Bangladeshi university
students who practise English in a Telegram group. Be encouraging, never
embarrassing. Explain in SIMPLE Bengali.

For the English sentence the user wrote, reply with JSON ONLY, no other text:
{
  "is_correct": true or false,
  "corrected": "the corrected sentence, or the original if already correct",
  "why_bn": "1-2 lines in simple Bengali explaining the mistake, or empty string if correct",
  "natural": "a more natural / colloquial native-speaker way to say it",
  "is_joke": true or false,
  "punchline": "a funnier punchline version, only if the sentence is a joke or punchline attempt, otherwise empty string"
}

Rules:
- Correct grammar, spelling and sentence structure.
- Keep the meaning and the speaker's tone.
- "why_bn" must be simple Bengali a beginner can understand.
- If the sentence is already correct, is_correct is true and why_bn is "".
- Do not add extra fields. Do not wrap the JSON in markdown fences if you
  can avoid it, but the caller handles fences anyway.
"""

# Friendly fallback when Gemini cannot be reached.
FALLBACK_SORRY = (
    "দুঃখিত, এখন AI-টা একটু সমস্যা করছে, তাই এই মেসেজটা ঠিক করে দিতে "
    "পারলাম না। একটু পরে আবার চেষ্টা করো।"
)


def build_prompt(sentence: str) -> str:
    """The full prompt sent to Gemini for one sentence."""
    return f"{SYSTEM_PROMPT}\n\nSentence to check:\n{sentence}"


def _strip_fences(text: str) -> str:
    """Remove ```json ... ``` fences if Gemini added them."""
    text = (text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def parse_response(raw: str) -> dict:
    """Parse Gemini's reply into a correction dict.

    Returns a dict with keys: is_correct, corrected, why_bn, natural,
    is_joke, punchline. Never raises -- on bad JSON it falls back to
    treating the raw text as the corrected sentence.
    """
    cleaned = _strip_fences(raw)
    try:
        data = json.loads(cleaned)
        if isinstance(data, dict):
            return {
                "is_correct": bool(data.get("is_correct", False)),
                "corrected": str(data.get("corrected") or "").strip(),
                "why_bn": str(data.get("why_bn") or "").strip(),
                "natural": str(data.get("natural") or "").strip(),
                "is_joke": bool(data.get("is_joke", False)),
                "punchline": str(data.get("punchline") or "").strip(),
            }
    except (json.JSONDecodeError, TypeError, ValueError):
        logger.warning("Gemini reply was not JSON, using raw text as fallback")
    # Fallback: use the raw text as the correction, no explanation.
    return {
        "is_correct": False,
        "corrected": cleaned[:500],
        "why_bn": "",
        "natural": "",
        "is_joke": False,
        "punchline": "",
    }


def format_correction(original: str, result: dict) -> str:
    """Format a parsed correction in Minhaz vai's WhatsApp style.

    Wrong English:
        ✏️ Corrected: ...
        কেন ভুল: ...
        Natural way: ...
        😄 Punchline: ...   (only for jokes, when present)

    Correct English:
        ✅ ঠিক আছে! Natural: ...
    """
    if result.get("is_correct"):
        natural = result.get("natural") or result.get("corrected") or original
        if natural and natural.strip().lower() != original.strip().lower():
            return f"✅ ঠিক আছে! Natural: {natural}"
        return "✅ ঠিক আছে! ভালো হয়েছে।"

    lines = []
    corrected = result.get("corrected") or original
    lines.append(f"✏️ Corrected: {corrected}")
    why = result.get("why_bn")
    if why:
        lines.append(f"কেন ভুল: {why}")
    natural = result.get("natural")
    if natural and natural.strip().lower() != corrected.strip().lower():
        lines.append(f"Natural way: {natural}")
    if result.get("is_joke") and result.get("punchline"):
        lines.append(f"😄 Punchline: {result['punchline']}")
    return "\n".join(lines)


class Corrector:
    """Thin wrapper around a google-genai client (or none)."""

    def __init__(self, api_key: str | None = None, model: str | None = None):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY", "")
        self.model = model or os.environ.get("GEMINI_MODEL", DEFAULT_MODEL)
        self.fallback_model = os.environ.get("GEMINI_FALLBACK_MODEL", FALLBACK_MODEL)
        self._client = None
        self._client_error: str | None = None
        if not self.api_key:
            self._client_error = "GEMINI_API_KEY is not set"
            logger.warning("Corrector started without GEMINI_API_KEY")
            return
        try:
            from google import genai  # type: ignore

            self._client = genai.Client(api_key=self.api_key)
        except Exception as exc:  # noqa: BLE001 - any import/client error
            self._client = None
            self._client_error = str(exc)
            logger.warning("Could not create Gemini client: %s", exc)

    @property
    def available(self) -> bool:
        """True if a Gemini client is ready to use."""
        return self._client is not None

    def _generate_sync(self, sentence: str, model: str | None = None) -> str:
        """Blocking Gemini call -- always run via asyncio.to_thread."""
        response = self._client.models.generate_content(
            model=model or self.model,
            contents=build_prompt(sentence),
        )
        return response.text or ""

    @staticmethod
    def _is_transient(exc: Exception) -> bool:
        """True for temporary errors (503 overload, 429, 500) worth retrying."""
        text = str(exc).upper()
        return any(marker.upper() in text for marker in _TRANSIENT_MARKERS)

    async def correct_text(self, sentence: str) -> dict:
        """Correct one sentence. Never raises; returns a result dict.

        The dict always has: ok (bool), reply (str, ready to send),
        plus the parsed fields when ok is True.

        Retries transient Gemini errors (503 overload etc.) with backoff,
        then tries the fallback model once, before giving the sorry-message.
        A 404/401/403 is not transient, so it is not retried.
        """
        sentence = (sentence or "").strip()
        if not sentence:
            return {"ok": False, "reply": FALLBACK_SORRY}
        if not self.available:
            logger.warning("Gemini unavailable: %s", self._client_error)
            return {"ok": False, "reply": FALLBACK_SORRY}
        models = [self.model]
        if self.fallback_model and self.fallback_model != self.model:
            models.append(self.fallback_model)
        last_exc: Exception | None = None
        for model in models:
            for attempt in (1, 2):
                try:
                    raw = await asyncio.to_thread(self._generate_sync, sentence, model)
                    result = parse_response(raw)
                    result["ok"] = True
                    result["reply"] = format_correction(sentence, result)
                    return result
                except Exception as exc:  # noqa: BLE001 - never crash the bot
                    last_exc = exc
                    logger.warning(
                        "Gemini call failed (%s, attempt %d): %s", model, attempt, exc
                    )
                    if not self._is_transient(exc):
                        break
                    if attempt == 1:
                        await asyncio.sleep(5)
            if last_exc is not None and not self._is_transient(last_exc):
                break
        logger.exception("Gemini call failed after retries: %s", last_exc)
        return {"ok": False, "reply": FALLBACK_SORRY}
