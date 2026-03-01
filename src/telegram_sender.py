import asyncio
import logging
import os
from telegram import Bot
from telegram.error import TelegramError

logger = logging.getLogger(__name__)

MAX_LENGTH = 4096


def _split_message(text: str) -> list:
    if len(text) <= MAX_LENGTH:
        return [text]
    chunks = []
    while text:
        chunk = text[:MAX_LENGTH]
        split_at = chunk.rfind("\n", 0, MAX_LENGTH - 100)
        if split_at > 0:
            chunk = text[:split_at]
        chunks.append(chunk)
        text = text[len(chunk):].lstrip("\n")
    return chunks


async def _send_async(token: str, chat_id: str, text: str):
    bot = Bot(token=token)
    chunks = _split_message(text)
    for i, chunk in enumerate(chunks):
        try:
            await bot.send_message(chat_id=chat_id, text=chunk, parse_mode="Markdown")
            logger.info(f"Sent chunk {i + 1}/{len(chunks)} to Telegram")
        except TelegramError as e:
            logger.error(f"Telegram send error (chunk {i + 1}): {e}")
    try:
        await bot.close()
    except TelegramError:
        pass  # 429 on close is harmless — message was already sent


def send_briefing(text: str):
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")

    if not token or not chat_id:
        raise ValueError("TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID must be set in .env")

    asyncio.run(_send_async(token, chat_id, text))
    logger.info("Briefing sent to Telegram.")
