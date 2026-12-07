# Telegram English-practice bot
FROM python:3.12-slim

WORKDIR /app

# No secrets in the image -- keys come from environment variables at runtime.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY bot.py corrector.py filters.py ./

# Writable folder for the on/off toggle (data/state.json).
RUN mkdir -p data

CMD ["python", "bot.py"]
