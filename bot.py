"""Telegram English-practice bot for Minhaz vai and friends.

Run:
    cp .env.example .env        # fill in the two keys, never commit .env
    pip install -r requirements.txt
    python bot.py               # polling mode (default, Railway)

Modes (BOT_MODE env):
    polling  -- default. Best on Railway Free for a small friends group.
    webhook  -- for Render Free etc. Needs WEBHOOK_URL (public https URL).

Setup the bot itself needs, once, on the phone (see README.md):
    @BotFather  /newbot  -> token
    @BotFather  /setprivacy -> Disable   (so the bot sees group messages)
    @BotFather  /setjoingroups -> Enable
Then add the bot to the Telegram group.

No secret is hard-coded here. All secrets come from environment variables.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from dataclasses import dataclass, field
from pathlib import Path

from corrector import Corrector
from filters import should_correct

# Load .env in local development, if python-dotenv is installed.
# On Railway / Render the variables come from the dashboard instead.
try:
    from dotenv import load_dotenv  # type: ignore

    load_dotenv()
except Exception:  # noqa: BLE001 - dotenv is optional on servers
    pass

from telegram import Update  # noqa: E402
from telegram.request import HTTPXRequest  # noqa: E402
from telegram.ext import (  # noqa: E402
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters as tg_filters,
)

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("english-bot")

BASE_DIR = Path(__file__).resolve().parent
STATE_FILE = BASE_DIR / "data" / "state.json"

# Anti-spam limits (from the brief).
USER_COOLDOWN_SECONDS = 15.0
GROUP_MIN_GAP_SECONDS = 3.0

START_TEXT = (
    "Hi! আমি English Practice Bot 👋\n\n"
    "আমি তোমাদের ইংরেজি ঠিক করে দেবো, বন্ধুর মতো করে, কেউ লজ্জা পাবে না।\n\n"
    "গ্রুপে ইংরেজিতে লিখলেই আমি ভুল ধরিয়ে দেবো:\n"
    "✏️ Corrected, কেন ভুল, আর Natural way।\n\n"
    "কমান্ড:\n"
    "/correct <sentence> - যেকোনো বাক্য ঠিক করে দেবো\n"
    "/help - সাহায্য\n\n"
    "Hi! I am the English Practice Bot. Write in English in the group and "
    "I will correct it gently, with the reason in Bengali."
)

HELP_TEXT = (
    "সাহায্য / Help\n\n"
    "গ্রুপে ইংরেজিতে লিখো, আমি নিজে থেকে ঠিক করে দেবো।\n"
    "Write in English in the group and I will correct it automatically.\n\n"
    "/correct <sentence> - একটা বাক্য ঠিক করে দাও\n"
    "/autocorrect on | off - গ্রুপে অটো correction চালু / বন্ধ (admin only)\n"
    "/help - এই মেসেজটা\n\n"
    "আমি খুব ছোট মেসেজ (ok, hmm), বাংলা মেসেজ, লিংক আর ছবি/স্টিকারে "
    "রিপ্লাই দিই না, যাতে গ্রুপে spam না হয়।"
)


def _parse_id_list(raw: str) -> set[int]:
    ids: set[int] = set()
    for part in (raw or "").split(","):
        part = part.strip()
        if not part:
            continue
        try:
            ids.add(int(part))
        except ValueError:
            logger.warning("Ignoring bad id in env list: %r", part)
    return ids


@dataclass
class Settings:
    """All configuration, from environment variables only."""

    telegram_token: str = field(default_factory=lambda: os.environ.get("TELEGRAM_BOT_TOKEN", ""))
    gemini_key: str = field(default_factory=lambda: os.environ.get("GEMINI_API_KEY", ""))
    gemini_model: str = field(default_factory=lambda: os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite"))
    mode: str = field(default_factory=lambda: os.environ.get("BOT_MODE", "polling").lower())
    webhook_url: str = field(default_factory=lambda: os.environ.get("WEBHOOK_URL", "").rstrip("/"))
    port: int = field(default_factory=lambda: int(os.environ.get("PORT", "8080")))
    allow_group_ids: set[int] = field(default_factory=lambda: _parse_id_list(os.environ.get("ALLOW_GROUP_IDS", "")))
    admin_user_ids: set[int] = field(default_factory=lambda: _parse_id_list(os.environ.get("ADMIN_USER_IDS", "")))

    def group_allowed(self, chat_id: int) -> bool:
        """Empty ALLOW_GROUP_IDS means all groups are allowed."""
        return not self.allow_group_ids or chat_id in self.allow_group_ids


class BotState:
    """Persistent on/off toggle per group, in data/state.json."""

    def __init__(self, path: Path = STATE_FILE):
        self.path = path
        self._lock = asyncio.Lock()
        self.autocorrect: dict[str, bool] = {}
        self._load()

    def _load(self) -> None:
        try:
            if self.path.exists():
                data = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    self.autocorrect = {
                        str(k): bool(v)
                        for k, v in data.get("autocorrect", {}).items()
                    }
        except Exception as exc:  # noqa: BLE001 - corrupt state = start fresh
            logger.warning("Could not load state file %s: %s", self.path, exc)
            self.autocorrect = {}

    async def _save(self) -> None:
        async with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            payload = {"autocorrect": self.autocorrect}
            await asyncio.to_thread(
                self.path.write_text,
                json.dumps(payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

    def is_autocorrect_on(self, chat_id: int) -> bool:
        """Default ON for every group; only an admin can turn it off."""
        return self.autocorrect.get(str(chat_id), True)

    async def set_autocorrect(self, chat_id: int, enabled: bool) -> None:
        self.autocorrect[str(chat_id)] = enabled
        await self._save()


class RateLimiter:
    """Per-user 15s cooldown + per-group 3s gap. Drops, never queues."""

    def __init__(self) -> None:
        self._last_by_user: dict[int, float] = {}
        self._last_by_group: dict[int, float] = {}

    def allowed(self, user_id: int, chat_id: int) -> bool:
        now = time.monotonic()
        last_user = self._last_by_user.get(user_id, 0.0)
        if now - last_user < USER_COOLDOWN_SECONDS:
            return False
        last_group = self._last_by_group.get(chat_id, 0.0)
        if now - last_group < GROUP_MIN_GAP_SECONDS:
            return False
        self._last_by_user[user_id] = now
        self._last_by_group[chat_id] = now
        return True

# ---------------------------------------------------------------- handlers

async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message:
        await update.message.reply_text(START_TEXT)


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message:
        await update.message.reply_text(HELP_TEXT)


async def correct_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """On-demand correction: /correct I am agree with you"""
    message = update.message
    if not message:
        return
    text = " ".join(context.args) if context.args else ""
    if not text:
        await message.reply_text(
            "এভাবে লিখো: /correct I am agree with you\n"
            "Write like this: /correct I am agree with you"
        )
        return
    corrector: Corrector = context.application.bot_data["corrector"]
    result = await corrector.correct_text(text)
    await message.reply_text(result["reply"])


async def autocorrect_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Group admin toggle: /autocorrect on | off (persisted)."""
    message = update.message
    if not message or not update.effective_chat:
        return
    chat = update.effective_chat
    if chat.type == "private":
        await message.reply_text(
            "এই কমান্ডটা শুধু গ্রুপে কাজ করে।\nThis command only works in a group."
        )
        return
    if not context.args or context.args[0].lower() not in ("on", "off"):
        state: BotState = context.application.bot_data["state"]
        status = "on ✅" if state.is_autocorrect_on(chat.id) else "off ⏸️"
        await message.reply_text(
            f"Auto-correction এখন {status}।\n"
            "বদলাতে লিখো: /autocorrect on  বা  /autocorrect off"
        )
        return

    # Only a group admin (or a configured ADMIN_USER_IDS user) may toggle.
    user = update.effective_user
    settings: Settings = context.application.bot_data["settings"]
    allowed = bool(user and user.id in settings.admin_user_ids)
    if not allowed and user:
        try:
            member = await chat.get_member(user.id)
            allowed = member.status in ("administrator", "creator")
        except Exception as exc:  # noqa: BLE001 - Telegram error = deny
            logger.warning("Could not check admin status: %s", exc)
            allowed = False
    if not allowed:
        await message.reply_text(
            "শুধু গ্রুপ admin-রা এটা বদলাতে পারবে।\nOnly a group admin can change this."
        )
        return

    enabled = context.args[0].lower() == "on"
    state = context.application.bot_data["state"]
    await state.set_autocorrect(chat.id, enabled)
    await message.reply_text(
        "Auto-correction চালু ✅" if enabled else "Auto-correction বন্ধ ⏸️"
    )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Auto-correct English sentences in groups (and in private chat)."""
    message = update.message
    if not message or not message.text:
        return
    # Never reply to the bot itself or to other bots.
    if message.from_user and message.from_user.is_bot:
        return
    if not update.effective_chat or not update.effective_user:
        return

    chat = update.effective_chat
    user = update.effective_user
    settings: Settings = context.application.bot_data["settings"]

    if chat.type in ("group", "supergroup"):
        if not settings.group_allowed(chat.id):
            return
        state: BotState = context.application.bot_data["state"]
        if not state.is_autocorrect_on(chat.id):
            return

    text = message.text.strip()
    if not should_correct(text):
        return

    limiter: RateLimiter = context.application.bot_data["limiter"]
    if not limiter.allowed(user.id, chat.id):
        return  # silently skip -- no spam, no "slow down" message

    corrector: Corrector = context.application.bot_data["corrector"]
    result = await corrector.correct_text(text)
    try:
        await message.reply_text(result["reply"])
    except Exception as exc:  # noqa: BLE001 - one failed send must not kill the bot
        logger.warning("Could not send correction reply: %s", exc)


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.exception("Update caused an error: %s", context.error)


# ---------------------------------------------------------------- startup

def build_application(settings: Settings) -> Application:
    """Build the PTB Application. Separated out so it can be imported."""
    corrector = Corrector(api_key=settings.gemini_key, model=settings.gemini_model)
    if not corrector.available:
        logger.warning(
            "Gemini is not configured -- the bot will start, but corrections "
            "will reply with a sorry-message until GEMINI_API_KEY is set."
        )
    # trust_env=False: httpx must NOT read proxy variables from the
    # environment. Some sandboxes / shared hosts set a broken NO_PROXY
    # list (e.g. bracketed IPv6 "[::1]") that makes httpx crash at
    # startup with "Invalid port". A proxy can still be set explicitly
    # with the TELEGRAM_PROXY env var if the host really needs one.
    # NOTE: PTB builds two requests (bot + get_updates), so both must
    # be supplied -- setting only .request() leaves the polling one
    # to be built with the broken env defaults.
    def _make_request() -> HTTPXRequest:
        return HTTPXRequest(
            httpx_kwargs={"trust_env": False},
            proxy=os.environ.get("TELEGRAM_PROXY") or None,
        )

    app = (
        Application.builder()
        .token(settings.telegram_token)
        .request(_make_request())
        .get_updates_request(_make_request())
        .build()
    )
    app.bot_data["settings"] = settings
    app.bot_data["corrector"] = corrector
    app.bot_data["state"] = BotState()
    app.bot_data["limiter"] = RateLimiter()

    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("correct", correct_cmd))
    app.add_handler(CommandHandler("autocorrect", autocorrect_cmd))
    # Text only: stickers, photos and voice never reach this handler.
    app.add_handler(
        MessageHandler(tg_filters.TEXT & ~tg_filters.COMMAND, handle_message)
    )
    app.add_error_handler(error_handler)
    return app


def main() -> None:
    settings = Settings()
    if not settings.telegram_token:
        raise SystemExit(
            "TELEGRAM_BOT_TOKEN is not set. Copy .env.example to .env and "
            "fill it in, or set the variable on Railway / Render. "
            "Never put the real token in the code."
        )
    if settings.mode not in ("polling", "webhook"):
        raise SystemExit(f"BOT_MODE must be 'polling' or 'webhook', got {settings.mode!r}")

    app = build_application(settings)
    logger.info(
        "Starting English-practice bot in %s mode (model %s)",
        settings.mode, settings.gemini_model,
    )
    if settings.mode == "webhook":
        if not settings.webhook_url:
            raise SystemExit(
                "WEBHOOK_URL is required in webhook mode, e.g. "
                "https://your-app.onrender.com"
            )
        app.run_webhook(
            listen="0.0.0.0",
            port=settings.port,
            url_path="webhook",
            webhook_url=f"{settings.webhook_url}/webhook",
        )
    else:
        app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
