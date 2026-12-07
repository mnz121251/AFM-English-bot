# Telegram English Practice Bot

A friendly bot that auto-corrects English in a Telegram group, in the
same style Minhaz vai uses in his WhatsApp group: Corrected sentence,
why it was wrong (in simple Bengali), and a natural / colloquial way
to say it. Jokes also get a punchline version when useful.

## Quick start

1. Create the bot: in Telegram, `@BotFather` → `/newbot` → pick a name
   and a username ending in `bot`. Copy the token (keep it secret).
2. In `@BotFather`: `/setprivacy` → Disable, `/setjoingroups` → Enable.
   Re-add the bot to the group after changing privacy.
3. Get a free Gemini key at `aistudio.google.com` → Get API Key.
4. Deploy (recommended): Railway Free, polling mode.
   Set env vars `TELEGRAM_BOT_TOKEN`, `GEMINI_API_KEY`,
   `BOT_MODE=polling`. See `README.md` (Bengali) for the full steps.
5. Add the bot to your group and write: `I am agree with you`

## Commands

- `/correct <sentence>` — correct any sentence on demand
- `/autocorrect on | off` — group admin toggle (persisted in `data/state.json`)
- `/help`, `/start`

## Behaviour

- Auto-corrects English sentences in groups (privacy mode must be off).
- Ignores commands, the bot's own messages, stickers/photos/voice,
  Bengali-only messages, link-only messages, and messages under 3 words.
- Per-user cooldown 15s, per-group gap 3s, one reply per message.
- If Gemini fails, replies with a friendly Bengali sorry-message and
  keeps running.

## Local run

```bash
cp .env.example .env   # fill in your own keys, never commit .env
pip install -r requirements.txt
python bot.py
python -m pytest -q
```

## Config (env vars)

| Var | Required | Default |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | yes | — |
| `GEMINI_API_KEY` | yes* | — |
| `GEMINI_MODEL` | no | `gemini-2.5-flash` |
| `BOT_MODE` | no | `polling` (`polling` or `webhook`) |
| `WEBHOOK_URL` | webhook only | — |
| `PORT` | no | `8080` |
| `ALLOW_GROUP_IDS` | no | empty = all groups |
| `ADMIN_USER_IDS` | no | empty = group admins only |

\* The bot starts without a Gemini key, but corrections will then reply
with a sorry-message until the key is set.

## Files

`bot.py` (main), `corrector.py` (Gemini), `filters.py` (filtering),
`tests/`, `requirements.txt`, `Dockerfile`, `railway.json`, `render.yaml`.
