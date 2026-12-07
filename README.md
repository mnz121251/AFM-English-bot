# Telegram English Practice Bot 🤖

বন্ধুরা মিলে ইংরেজি প্র্যাকটিস করার bot। গ্রুপে ইংরেজিতে লিখলেই bot নিজে
থেকে ভুল ধরিয়ে দেবে, বন্ধুর মতো করে, কেউ লজ্জা পাবে না।

উদাহরণ:
> Tawsif: I am agree with you
>
> Bot: ✏️ Corrected: I agree with you
> কেন ভুল: agree-এর আগে am বসে না।
> Natural way: Yeah, I'm with you on that.

---

## Minhaz vai, তোমার কাজ শুধু ২টা, ফোনে ৫ মিনিট

### ১. Telegram-এ bot বানাও

1. Telegram খুলে `@BotFather` সার্চ করো (blue tick দেখে আসলটা খোলো), Start চাপো।
2. লিখো `/newbot`
3. নাম দাও, যেমন `English Practice Helper`
4. Username দাও, শেষে `bot` থাকতে হবে, যেমন `english_practice_helper_bot`
5. BotFather একটা লম্বা token দেবে। এটা পাসওয়ার্ডের মতো, **কাউকে দিও না,
   গ্রুপে দিও না, চ্যাটে লিখো না।** শুধু Railway-এর dashboard-এ বসাবে।
6. আবার BotFather-এ লিখো `/setprivacy`, bot-টা বেছে `Disable` চাপো।
   এটা না করলে bot গ্রুপের মেসেজ দেখতে পাবে না।
7. `/setjoingroups` লিখে `Enable` করো।

> Privacy বদলানোর পর bot-কে গ্রুপ থেকে remove করে আবার add করতে হয়।

### ২. Gemini API key নাও (ফ্রি)

1. `aistudio.google.com` খুলো, Google অ্যাকাউন্ট দিয়ে লগইন করো।
2. `Get API Key` চাপো, নতুন key বানাও, কপি করে রাখো।
3. এটাও পাসওয়ার্ডের মতো গোপন রাখবা।

---

## Bot চালু করা (Railway, ফ্রি, সবচেয়ে সহজ)

Railway Free-তে মাসে $5 usage পাওয়া যায়, ছোট বন্ধুদের গ্রুপের bot-এর
জন্য এটাই যথেষ্ট। এতে bot ২৪ ঘণ্টা চালু থাকে, তোমার PC বন্ধ থাকলেও।

1. `railway.app` খুলে GitHub দিয়ে লগইন করো।
2. New Project → Deploy from GitHub repo → এই ফোল্ডারের কোড আপলোড করো
   (অথবা Railway CLI দিয়ে deploy করো)।
3. Railway-এর Variables-এ এগুলো বসাও:
   - `TELEGRAM_BOT_TOKEN` = BotFather-এর token
   - `GEMINI_API_KEY` = AI Studio-র key
   - `BOT_MODE` = `polling`
   - `GEMINI_MODEL` = `gemini-2.5-flash` (ইচ্ছা হলে)
4. Deploy চাপো। Log-এ `Starting English-practice bot in polling mode`
   দেখলেই বুঝবা চালু হয়েছে।

### Render-এ চালাতে চাইলে (বিকল্প)

Render Free-তে webhook mode লাগে। `render.yaml` ফাইলটা দেওয়া আছে।
Dashboard-এ `BOT_MODE=webhook` আর `WEBHOOK_URL=https://তোমার-app.onrender.com`
বসাতে হবে। মনে রাখবা: Render Free ১৫ মিনিট চুপ থাকলে ঘুমিয়ে যায়,
পরের মেসেজে জাগতে প্রায় ১ মিনিট লাগে। তাই ছোট গ্রুপের জন্য Railway-ই ভালো।

---

## গ্রুপে অ্যাড করা আর টেস্ট করা

1. Telegram-এ তোমাদের প্র্যাকটিস গ্রুপ খুলো (বা পুরনো গ্রুপে bot-কে অ্যাড করো)।
2. গ্রুপে লিখো: `I am agree with you`
3. Bot রিপ্লাই দেবে: Corrected + কেন ভুল + Natural way।

কমান্ড:
- `/correct I am go to market` — যেকোনো বাক্য ঠিক করে দেবে
- `/autocorrect off` — অটো correction বন্ধ (শুধু admin)
- `/autocorrect on` — আবার চালু
- `/help` — সাহায্য

---

## Bot কী করবে, কী করবে না

করবে:
- গ্রুপে ইংরেজি বাক্য নিজে থেকে ঠিক করবে
- ভুল হলে: Corrected, কেন ভুল (সহজ বাংলায়), Natural way
- ঠিক থাকলে: ✅ ঠিক আছে! + natural alternative
- জোক / punchline হলে punchline ভার্সনও দেবে

করবে না (spam এড়াতে):
- `ok`, `hmm`, `yes` এর মতো খুব ছোট মেসেজে রিপ্লাই দেবে না
- বাংলা মেসেজ, লিংক, ছবি, স্টিকার, ভয়েসে রিপ্লাই দেবে না
- একজনকে ১৫ সেকেন্ডে ১ বারের বেশি রিপ্লাই দেবে না
- গ্রুপে ৩ সেকেন্ডে ১ বারের বেশি রিপ্লাই দেবে না

---

## নিজের PC-তে চালানো (টেস্টের জন্য)

```bash
cd telegram-english-bot
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# .env ফাইলে তোমার token আর key বসাও
python bot.py
```

টেস্ট চালানো:

```bash
python -m pytest -q
```

---

## খরচ

- Telegram Bot API: ফ্রি
- Gemini API: ফ্রি tier ছোট গ্রুপের জন্য যথেষ্ট (বেশি ব্যবহার হলে Google-এর
  পে-অ্যাজ-ইউ-গো রেট লাগতে পারে, AI Studio-তে চেক করো)
- Railway Free: মাসে $5 usage, ছোট bot-এর জন্য যথেষ্ট
- Render Free: ফ্রি, কিন্তু ঘুমিয়ে যায় (উপরে দেখো)

## ফাইলগুলো

| ফাইল | কাজ |
|---|---|
| `bot.py` | মূল bot: Telegram, কমান্ড, rate limit, on/off toggle |
| `corrector.py` | Gemini দিয়ে correction + ফরম্যাট |
| `filters.py` | কোন মেসেজে রিপ্লাই দেবে, কোনটায় দেবে না |
| `tests/` | pytest টেস্ট |
| `requirements.txt` | Python লাইব্রেরি |
| `Dockerfile`, `railway.json`, `render.yaml` | Deploy-এর ফাইল |
| `.env.example` | কী কী secret লাগবে (আসল key এখানে নেই) |

⚠️ **Token আর API key কখনো কোডে, চ্যাটে বা গ্রুপে দিও না।**
শুধু Railway / Render-এর Variables-এ বসাও।
