#!/usr/bin/env python3
"""
FastAPI приложение для обработки webhook'ов Stars Payment Bot.
"""
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.types import Update
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import JSONResponse

PROJECT_ROOT = Path(__file__).resolve().parent
load_dotenv(dotenv_path=PROJECT_ROOT / ".env")

from stars_bot import handlers
from stars_bot.database.operations import close_pool

logger = logging.getLogger(__name__)

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] [%(name)s] [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

WEBHOOK_URL = os.getenv("STARS_WEBHOOK_URL")
STARS_BOT_TOKEN = os.getenv("STARS_BOT_TOKEN")

bot: Bot | None = None


def get_bot() -> Bot | None:
    return bot

@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        if not STARS_BOT_TOKEN:
            raise ValueError("Не найден токен бота. Установите переменную окружения STARS_BOT_TOKEN.")

        if not WEBHOOK_URL:
            raise ValueError("STARS_WEBHOOK_URL не настроен для webhook режима")

        globals()["bot"] = Bot(
            token=STARS_BOT_TOKEN,
            default=DefaultBotProperties(parse_mode="HTML"),
        )

        webhook_path = f"{WEBHOOK_URL}/stars"
        await bot.set_webhook(
            url=webhook_path,
            drop_pending_updates=True,
            allowed_updates=["message", "callback_query", "pre_checkout_query"],
        )
        logger.info("✅ Webhook установлен: %s", webhook_path)

        webhook_info = await bot.get_webhook_info()
        if webhook_info.url != webhook_path:
            logger.warning("⚠️ Webhook URL не совпадает! Ожидалось: %s, получено: %s", webhook_path, webhook_info.url)
        else:
            logger.info("✅ Webhook подтверждён: %s", webhook_info.url)

        logger.info("🚀 Бот настроен и готов к работе")
    except Exception as e:
        logger.error("Критическая ошибка при настройке бота: %s", e, exc_info=True)
        raise

    yield

    # Очистка при остановке
    if bot is not None:
        try:
            await bot.delete_webhook()
            await bot.session.close()
            logger.info("✅ Webhook удалён и сессия бота закрыта")
        except Exception as e:
            logger.error("❌ Ошибка при остановке бота: %s", e, exc_info=True)

    await close_pool()
    logger.info("Database connection pool closed")


app = FastAPI(lifespan=lifespan)


@app.post("/stars")
async def handle_webhook(update: Update):
    """
   Endpoint для обработки webhook'ов от Telegram для Stars Payment Bot.
    """
    if bot is None:
        logger.error("Бот не инициализирован")
        return JSONResponse({"ok": False, "error": "Bot is not initialized"}, status_code=200)

    try:
        await handlers.dp.feed_update(bot=bot, update=update)
        return JSONResponse({"ok": True}, status_code=200)
    except Exception as e:
        logger.error("Ошибка обработки update: %s", e, exc_info=True)
        # Всегда возвращаем 200 OK для Telegram, чтобы не было повторных запросов
        return JSONResponse({"ok": False, "error": "Internal server error"}, status_code=200)
