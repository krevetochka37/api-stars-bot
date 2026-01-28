"""
Модуль для отправки уведомлений в основное приложение.
"""
import logging
import os
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

MANAGA_API_URL = os.getenv("MANAGA_API_URL")

async def notify_user_payment_success(
    user_id: int,
    amount: int,
    bot_id: str | None = None,
    payment_data: dict | None = None,
) -> bool:
    logger.debug(
        "notify_user_payment_success called for user %s, amount %s, bot_id %s",
        user_id,
        amount,
        bot_id,
    )
    return True


async def send_stars_payment_callback(payment_id: int) -> None:
    """
    Отправляет callback в Managa API после обработки успешного платежа через Telegram Stars.

    URL: {MANAGA_API_URL}/payments/pay/callback
    Параметры: payment_id: int
    """
    if not MANAGA_API_URL:
        logger.warning("MANAGA_API_URL не задан, пропускаем отправку callback")
        return

    url = f"{MANAGA_API_URL.rstrip('/')}/payments/pay/callback"
    payload = {"payment_id": payment_id}

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(url, json=payload)
        if response.status_code >= 400:
            logger.error(
                "Ошибка отправки callback в Managa API: %s %s, body=%s",
                response.status_code,
                response.text,
                payload,
            )
        else:
            logger.info(
                "✅ Отправлен callback в Managa API: %s, payload=%s",
                url,
                payload,
            )
    except Exception as e:
        logger.error(
            "❌ Не удалось отправить callback в Managa API: %s, payload=%s",
            e,
            payload,
            exc_info=True,
        )

